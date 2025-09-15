from fastapi import APIRouter, Depends, HTTPException, status, Request
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
import uuid
from datetime import datetime

from app.models import (
    SubmissionCreate, Submission, SubmissionResponse, 
    User, Test, TestStatus
)
from app.database import get_database
from app.routers.auth import get_current_user
from app.utils.serializers import prepare_api_response

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)

@router.post("/submit-answer", response_model=SubmissionResponse)
@limiter.limit("10/minute")  # Rate limiting: 10 submissions per minute per IP
async def submit_answer(
    request: Request,
    test_id: str,
    submission_data: SubmissionCreate,
    current_user: User = Depends(get_current_user)
):
    """
    Submit an answer for a specific question in a test.
    Handles correctness calculation and prevents duplicate submissions.
    """
    db = await get_database()
    
    # Verify test exists and is active
    test = await db.tests.find_one({"test_id": test_id})
    if not test:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test not found"
        )
    
    if test["status"] != TestStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Test is not currently active"
        )
    
    # Check if test has ended
    if datetime.utcnow() > test["end_time"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Test has already ended"
        )
    
    # Find the specific question
    question = None
    for q in test["questions"]:
        if q["question_id"] == submission_data.question_id:
            question = q
            break
    
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found in this test"
        )
    
    # Check for duplicate submission (prevent multiple answers for same question)
    existing_submission = await db.submissions.find_one({
        "test_id": test_id,
        "user_id": current_user.user_id,
        "question_id": submission_data.question_id
    })
    
    if existing_submission:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Answer already submitted for this question"
        )
    
    # Calculate correctness and marks
    is_correct = submission_data.selected_answer == question["correct_answer"]
    marks_earned = question["marks_correct"] if is_correct else question["marks_incorrect"]
    
    # Create submission document
    submission_id = str(uuid.uuid4())
    submission = Submission(
        submission_id=submission_id,
        test_id=test_id,
        user_id=current_user.user_id,
        question_id=submission_data.question_id,
        selected_answer=submission_data.selected_answer,
        is_correct=is_correct,
        marks_earned=marks_earned,
        subject=question["subject"]
    )
    
    # Insert into database with optimized indexing
    await db.submissions.insert_one(submission.dict())
    
    return SubmissionResponse(
        success=True,
        message="Answer submitted successfully",
        submission_id=submission_id
    )

@router.get("/user-submissions/{test_id}")
@limiter.limit("30/minute")
async def get_user_submissions(
    request: Request,
    test_id: str,
    current_user: User = Depends(get_current_user)
):
    """Get all submissions by the current user for a specific test"""
    db = await get_database()
    
    # Use index: test_id + user_id
    submissions = await db.submissions.find({
        "test_id": test_id,
        "user_id": current_user.user_id
    }).sort("submitted_at", 1).to_list(length=None)
    
    # Clean submissions for JSON serialization
    cleaned_submissions = prepare_api_response(submissions)
    
    return {
        "test_id": test_id,
        "user_id": current_user.user_id,
        "submissions": cleaned_submissions,
        "total_submissions": len(cleaned_submissions)
    }

@router.get("/test-progress/{test_id}")
@limiter.limit("20/minute")
async def get_test_progress(
    request: Request,
    test_id: str,
    current_user: User = Depends(get_current_user)
):
    """Get user's progress for a specific test with subject-wise breakdown"""
    db = await get_database()
    
    # Get test details
    test = await db.tests.find_one({"test_id": test_id})
    if not test:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test not found"
        )
    
    # Ensure test has total_questions field
    if "total_questions" not in test:
        test["total_questions"] = len(test.get("questions", []))
    
    # Aggregate user's submissions with subject-wise scoring
    pipeline = [
        {
            "$match": {
                "test_id": test_id,
                "user_id": current_user.user_id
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
    
    subject_progress = await db.submissions.aggregate(pipeline).to_list(length=None)
    
    # Calculate overall progress
    total_submissions = await db.submissions.count_documents({
        "test_id": test_id,
        "user_id": current_user.user_id
    })
    
    # Get overall score using aggregation
    score_result = await db.submissions.aggregate([
        {"$match": {"test_id": test_id, "user_id": current_user.user_id}},
        {"$group": {"_id": None, "total": {"$sum": "$marks_earned"}}}
    ]).to_list(length=1)
    
    overall_score = score_result[0]["total"] if score_result else 0
    
    # Clean subject progress for JSON serialization
    cleaned_subject_progress = prepare_api_response(subject_progress)
    
    return {
        "test_id": test_id,
        "total_questions": test["total_questions"],
        "answered_questions": total_submissions,
        "remaining_questions": test["total_questions"] - total_submissions,
        "current_score": overall_score,
        "subject_progress": cleaned_subject_progress,
        "completion_percentage": (total_submissions / test["total_questions"]) * 100 if test["total_questions"] > 0 else 0
    }