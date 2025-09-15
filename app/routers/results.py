from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, Request
from slowapi import Limiter
from slowapi.util import get_remote_address
import uuid
from datetime import datetime
from typing import List, Dict
import asyncio

from app.models import (
    Result, SubjectScore, LeaderboardResponse, LeaderboardEntry,
    User, TestStatus, Subject
)
from app.database import get_database
from app.routers.auth import get_current_user
from app.utils.serializers import prepare_api_response

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)

async def calculate_percentile(score: int, all_scores: List[int]) -> float:
    """Calculate percentile for a given score"""
    if not all_scores:
        return 0.0
    
    scores_below = sum(1 for s in all_scores if s < score)
    return (scores_below / len(all_scores)) * 100

async def calculate_subject_wise_results(db, test_id: str, user_id: str) -> List[SubjectScore]:
    """Calculate subject-wise performance for a user"""
    pipeline = [
        {
            "$match": {
                "test_id": test_id,
                "user_id": user_id
            }
        },
        {
            "$group": {
                "_id": "$subject",
                "total_questions": {"$sum": 1},
                "correct_answers": {"$sum": {"$cond": ["$is_correct", 1, 0]}},
                "total_marks": {"$sum": "$marks_earned"}
            }
        }
    ]
    
    subject_data = await db.submissions.aggregate(pipeline).to_list(length=None)
    
    subject_scores = []
    for data in subject_data:
        accuracy = (data["correct_answers"] / data["total_questions"]) * 100 if data["total_questions"] > 0 else 0
        subject_scores.append(SubjectScore(
            subject=Subject(data["_id"]),
            total_questions=data["total_questions"],
            correct_answers=data["correct_answers"],
            total_marks=data["total_marks"],
            accuracy=accuracy
        ))
    
    return subject_scores

async def calculate_all_user_results(db, test_id: str) -> List[Dict]:
    """Calculate results for all users who took the test"""
    
    # Get all user scores using aggregation for performance
    pipeline = [
        {
            "$match": {"test_id": test_id}
        },
        {
            "$group": {
                "_id": "$user_id",
                "total_score": {"$sum": "$marks_earned"},
                "total_questions": {"$sum": 1},
                "correct_answers": {"$sum": {"$cond": ["$is_correct", 1, 0]}}
            }
        },
        {
            "$sort": {"total_score": -1}
        }
    ]
    
    user_scores = await db.submissions.aggregate(pipeline).to_list(length=None)
    
    if not user_scores:
        return []
    
    # Extract scores for percentile calculation
    all_scores = [user["total_score"] for user in user_scores]
    
    results = []
    for rank, user_data in enumerate(user_scores, 1):
        user_id = user_data["_id"]
        score = user_data["total_score"]
        
        # Calculate overall percentile
        percentile = await calculate_percentile(score, all_scores)
        
        # Calculate subject-wise scores
        subject_scores = await calculate_subject_wise_results(db, test_id, user_id)
        
        # Calculate subject-wise percentiles
        subject_percentiles = {}
        for subject_score in subject_scores:
            # Get all scores for this subject
            subject_pipeline = [
                {"$match": {"test_id": test_id, "subject": subject_score.subject}},
                {"$group": {"_id": "$user_id", "subject_score": {"$sum": "$marks_earned"}}},
                {"$sort": {"subject_score": -1}}
            ]
            
            subject_all_scores = await db.submissions.aggregate(subject_pipeline).to_list(length=None)
            subject_score_list = [s["subject_score"] for s in subject_all_scores]
            subject_percentiles[subject_score.subject] = await calculate_percentile(
                subject_score.total_marks, subject_score_list
            )
        
        accuracy = (user_data["correct_answers"] / user_data["total_questions"]) * 100
        
        # Get test total possible score
        test = await db.tests.find_one({"test_id": test_id})
        total_possible_score = sum(q["marks_correct"] for q in test["questions"])
        
        result = {
            "result_id": str(uuid.uuid4()),
            "test_id": test_id,
            "user_id": user_id,
            "overall_score": score,
            "total_possible_score": total_possible_score,
            "accuracy": accuracy,
            "overall_rank": rank,
            "overall_percentile": percentile,
            "subject_scores": [score.dict() for score in subject_scores],
            "subject_percentiles": subject_percentiles,
            "calculated_at": datetime.utcnow()
        }
        
        results.append(result)
    
    return results

@router.post("/calculate-results/{test_id}")
@limiter.limit("2/minute")  # Strict rate limiting for expensive operation
async def calculate_test_results(
    request: Request,
    test_id: str,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user)
):
    """
    Calculate final results for a completed test.
    This is an expensive operation and should be run only when test ends.
    """
    db = await get_database()
    
    # Verify test exists and is completed
    test = await db.tests.find_one({"test_id": test_id})
    if not test:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test not found"
        )
    
    if test["status"] != TestStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Test must be completed before calculating results"
        )
    
    # Check if results already calculated
    existing_results = await db.results.find_one({"test_id": test_id})
    if existing_results:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Results already calculated for this test"
        )
    
    # Add background task for result calculation
    background_tasks.add_task(process_test_results, test_id)
    
    return {
        "message": "Result calculation started",
        "test_id": test_id,
        "status": "processing"
    }

async def process_test_results(test_id: str):
    """Background task to process and store test results"""
    db = await get_database()
    
    try:
        # Calculate all results
        all_results = await calculate_all_user_results(db, test_id)
        
        if all_results:
            # Bulk insert results for performance
            await db.results.insert_many(all_results)
            
            # Update test status
            await db.tests.update_one(
                {"test_id": test_id},
                {"$set": {"results_calculated": True, "results_calculated_at": datetime.utcnow()}}
            )
        
        print(f"Results calculated for test {test_id}: {len(all_results)} participants")
        
    except Exception as e:
        print(f"Error calculating results for test {test_id}: {str(e)}")

@router.get("/results/{test_id}")
@limiter.limit("10/minute")
async def get_test_results(
    request: Request,
    test_id: str,
    limit: int = 100,
    offset: int = 0,
    current_user: User = Depends(get_current_user)
):
    """Get paginated results for a test"""
    db = await get_database()
    
    # Use index: test_id + overall_rank
    results = await db.results.find(
        {"test_id": test_id}
    ).sort("overall_rank", 1).skip(offset).limit(limit).to_list(length=None)
    
    total_participants = await db.results.count_documents({"test_id": test_id})
    
    # Clean results for JSON serialization
    cleaned_results = prepare_api_response(results)
    
    return {
        "test_id": test_id,
        "results": cleaned_results,
        "total_participants": total_participants,
        "page": {
            "offset": offset,
            "limit": limit,
            "has_more": offset + limit < total_participants
        }
    }

@router.get("/leaderboard/{test_id}", response_model=LeaderboardResponse)
@limiter.limit("20/minute")
async def get_leaderboard(
    request: Request,
    test_id: str,
    limit: int = 50,
    current_user: User = Depends(get_current_user)
):
    """Get top performers leaderboard for a test"""
    db = await get_database()
    
    # Get top results with user information
    pipeline = [
        {"$match": {"test_id": test_id}},
        {"$sort": {"overall_rank": 1}},
        {"$limit": limit},
        {
            "$lookup": {
                "from": "users",
                "localField": "user_id",
                "foreignField": "user_id",
                "as": "user_info"
            }
        },
        {"$unwind": "$user_info"},
        {
            "$project": {
                "user_id": 1,
                "name": "$user_info.name",
                "overall_score": 1,
                "overall_rank": 1,
                "overall_percentile": 1
            }
        }
    ]
    
    leaderboard_data = await db.results.aggregate(pipeline).to_list(length=None)
    
    entries = [
        LeaderboardEntry(
            user_id=entry["user_id"],
            name=entry["name"],
            overall_score=entry["overall_score"],
            overall_rank=entry["overall_rank"],
            overall_percentile=entry["overall_percentile"]
        )
        for entry in leaderboard_data
    ]
    
    total_participants = await db.results.count_documents({"test_id": test_id})
    
    return LeaderboardResponse(
        test_id=test_id,
        entries=entries,
        total_participants=total_participants
    )

@router.get("/user-result/{test_id}")
@limiter.limit("30/minute")
async def get_user_result(
    request: Request,
    test_id: str,
    current_user: User = Depends(get_current_user)
):
    """Get individual user's result for a test"""
    db = await get_database()
    
    # Use index: test_id + user_id
    result = await db.results.find_one({
        "test_id": test_id,
        "user_id": current_user.user_id
    })
    
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Result not found for this user and test"
        )
    
    # Clean result for JSON serialization
    cleaned_result = prepare_api_response(result)
    
    return cleaned_result