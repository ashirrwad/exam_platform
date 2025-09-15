from fastapi import APIRouter, Depends, HTTPException, status, Request
from slowapi import Limiter
from slowapi.util import get_remote_address
import uuid
from datetime import datetime
from typing import List, Dict, Optional
import statistics
import math

from app.models import PredictionResult, User, ExamType
from app.database import get_database
from app.routers.auth import get_current_user

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)

async def find_reference_test(db, exam_pattern: str, year: int) -> Optional[str]:
    """Find the reference real test for prediction modeling"""
    reference_test = await db.tests.find_one({
        "exam_type": ExamType.REAL,
        "name": {"$regex": f"{exam_pattern}.*{year}", "$options": "i"},
        "status": "completed",
        "results_calculated": True
    })
    
    return reference_test["test_id"] if reference_test else None

async def get_score_distribution(db, reference_test_id: str) -> Dict:
    """Get statistical distribution of scores from reference test"""
    pipeline = [
        {"$match": {"test_id": reference_test_id}},
        {"$group": {
            "_id": None,
            "scores": {"$push": "$overall_score"},
            "mean_score": {"$avg": "$overall_score"},
            "min_score": {"$min": "$overall_score"},
            "max_score": {"$max": "$overall_score"},
            "total_participants": {"$sum": 1}
        }}
    ]
    
    result = await db.results.aggregate(pipeline).to_list(length=1)
    if not result:
        return {}
    
    scores = result[0]["scores"]
    scores.sort()
    
    return {
        "scores": scores,
        "mean": result[0]["mean_score"],
        "median": statistics.median(scores),
        "std_dev": statistics.stdev(scores) if len(scores) > 1 else 0,
        "min": result[0]["min_score"],
        "max": result[0]["max_score"],
        "total_participants": result[0]["total_participants"],
        "percentiles": {
            "p10": scores[int(0.1 * len(scores))],
            "p25": scores[int(0.25 * len(scores))],
            "p50": scores[int(0.5 * len(scores))],
            "p75": scores[int(0.75 * len(scores))],
            "p90": scores[int(0.9 * len(scores))]
        }
    }

async def get_subject_wise_distribution(db, reference_test_id: str) -> Dict:
    """Get subject-wise score distribution from reference test"""
    pipeline = [
        {"$match": {"test_id": reference_test_id}},
        {"$unwind": "$subject_scores"},
        {"$group": {
            "_id": "$subject_scores.subject",
            "scores": {"$push": "$subject_scores.total_marks"},
            "mean_score": {"$avg": "$subject_scores.total_marks"}
        }}
    ]
    
    subject_distributions = await db.results.aggregate(pipeline).to_list(length=None)
    
    distributions = {}
    for dist in subject_distributions:
        subject = dist["_id"]
        scores = sorted(dist["scores"])
        distributions[subject] = {
            "scores": scores,
            "mean": dist["mean_score"],
            "median": statistics.median(scores) if scores else 0,
            "std_dev": statistics.stdev(scores) if len(scores) > 1 else 0
        }
    
    return distributions

def predict_rank_from_score(score: int, reference_distribution: Dict) -> int:
    """Predict rank based on score using reference distribution"""
    scores = reference_distribution["scores"]
    total_participants = reference_distribution["total_participants"]
    
    # Count participants with scores higher than current score
    higher_scores = sum(1 for s in scores if s > score)
    
    # Predicted rank (1-indexed)
    predicted_rank = higher_scores + 1
    
    # Apply scaling factor based on historical data and confidence
    scaling_factor = 1.0  # Can be adjusted based on historical accuracy
    
    return max(1, int(predicted_rank * scaling_factor))

def predict_percentile_from_score(score: int, reference_distribution: Dict) -> float:
    """Predict percentile based on score using reference distribution"""
    scores = reference_distribution["scores"]
    
    # Count participants with scores lower than current score
    lower_scores = sum(1 for s in scores if s < score)
    total_participants = len(scores)
    
    if total_participants == 0:
        return 0.0
    
    percentile = (lower_scores / total_participants) * 100
    return round(percentile, 2)

def calculate_confidence_score(
    mock_score: int, 
    reference_distribution: Dict, 
    mock_test_participants: int
) -> float:
    """Calculate confidence score for the prediction"""
    
    # Base confidence factors
    distribution_quality = min(1.0, reference_distribution["total_participants"] / 100000)  # Higher with more data
    score_range_coverage = 1.0  # Assume good coverage for now
    
    # Mock test quality factor
    mock_quality = min(1.0, mock_test_participants / 1000)  # Higher with more mock participants
    
    # Score position factor (higher confidence for scores in normal range)
    mean_score = reference_distribution["mean"]
    std_dev = reference_distribution["std_dev"]
    
    if std_dev > 0:
        z_score = abs((mock_score - mean_score) / std_dev)
        score_confidence = max(0.3, 1.0 - (z_score / 3.0))  # Lower confidence for extreme scores
    else:
        score_confidence = 0.8
    
    # Overall confidence calculation
    confidence = (distribution_quality * 0.4 + 
                 score_range_coverage * 0.2 + 
                 mock_quality * 0.2 + 
                 score_confidence * 0.2)
    
    return round(min(1.0, confidence), 3)

@router.post("/predict-performance", response_model=PredictionResult)
@limiter.limit("5/minute")
async def predict_performance(
    request: Request,
    mock_test_id: str,
    reference_exam: str = "CAT",  # e.g., "CAT", "JEE", "NEET"
    reference_year: int = 2024,
    current_user: User = Depends(get_current_user)
):
    """
    Predict user's performance in real exam based on mock test results.
    Uses statistical modeling against historical real exam data.
    """
    db = await get_database()
    
    # Verify mock test exists and user has taken it
    mock_test = await db.tests.find_one({
        "test_id": mock_test_id,
        "exam_type": ExamType.MOCK
    })
    
    if not mock_test:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mock test not found"
        )
    
    # Get user's mock test result
    user_mock_result = await db.results.find_one({
        "test_id": mock_test_id,
        "user_id": current_user.user_id
    })
    
    if not user_mock_result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User hasn't completed this mock test or results not calculated"
        )
    
    # Find reference real test for comparison
    reference_test_id = await find_reference_test(db, reference_exam, reference_year)
    
    if not reference_test_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No reference {reference_exam} {reference_year} test data found"
        )
    
    # Get reference test score distribution
    reference_distribution = await get_score_distribution(db, reference_test_id)
    subject_distributions = await get_subject_wise_distribution(db, reference_test_id)
    
    if not reference_distribution:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to load reference test distribution"
        )
    
    # Get mock test participation count for confidence calculation
    mock_participants = await db.results.count_documents({"test_id": mock_test_id})
    
    # Predict overall performance
    mock_score = user_mock_result["overall_score"]
    predicted_rank = predict_rank_from_score(mock_score, reference_distribution)
    predicted_percentile = predict_percentile_from_score(mock_score, reference_distribution)
    
    # Predict subject-wise percentiles
    predicted_subject_percentiles = {}
    for subject_score in user_mock_result["subject_scores"]:
        subject = subject_score["subject"]
        subject_marks = subject_score["total_marks"]
        
        if subject in subject_distributions:
            subject_dist = subject_distributions[subject]
            subject_percentile = predict_percentile_from_score(
                subject_marks, 
                {"scores": subject_dist["scores"]}
            )
            predicted_subject_percentiles[subject] = subject_percentile
    
    # Calculate confidence score
    confidence = calculate_confidence_score(
        mock_score, 
        reference_distribution, 
        mock_participants
    )
    
    # Create prediction result
    prediction = PredictionResult(
        user_id=current_user.user_id,
        mock_test_id=mock_test_id,
        mock_score=mock_score,
        predicted_rank=predicted_rank,
        predicted_percentile=predicted_percentile,
        predicted_subject_percentiles=predicted_subject_percentiles,
        confidence_score=confidence
    )
    
    # Store prediction for future analysis
    await db.predictions.insert_one(prediction.dict())
    
    return prediction

@router.get("/prediction-history")
@limiter.limit("10/minute")
async def get_prediction_history(
    request: Request,
    current_user: User = Depends(get_current_user),
    limit: int = 10
):
    """Get user's prediction history"""
    db = await get_database()
    
    predictions = await db.predictions.find(
        {"user_id": current_user.user_id}
    ).sort("created_at", -1).limit(limit).to_list(length=None)
    
    return {
        "user_id": current_user.user_id,
        "predictions": predictions,
        "total_predictions": len(predictions)
    }

@router.get("/prediction-analytics/{mock_test_id}")
@limiter.limit("5/minute")
async def get_prediction_analytics(
    request: Request,
    mock_test_id: str,
    current_user: User = Depends(get_current_user)
):
    """Get analytics about prediction accuracy for a mock test"""
    db = await get_database()
    
    # Get all predictions for this mock test
    predictions = await db.predictions.find(
        {"mock_test_id": mock_test_id}
    ).to_list(length=None)
    
    if not predictions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No predictions found for this mock test"
        )
    
    # Calculate statistics
    confidence_scores = [p["confidence_score"] for p in predictions]
    predicted_ranks = [p["predicted_rank"] for p in predictions]
    mock_scores = [p["mock_score"] for p in predictions]
    
    analytics = {
        "mock_test_id": mock_test_id,
        "total_predictions": len(predictions),
        "average_confidence": statistics.mean(confidence_scores),
        "confidence_distribution": {
            "high": len([c for c in confidence_scores if c >= 0.8]),
            "medium": len([c for c in confidence_scores if 0.6 <= c < 0.8]),
            "low": len([c for c in confidence_scores if c < 0.6])
        },
        "rank_distribution": {
            "top_1_percent": len([r for r in predicted_ranks if r <= max(1, len(predictions) * 0.01)]),
            "top_5_percent": len([r for r in predicted_ranks if r <= max(1, len(predictions) * 0.05)]),
            "top_10_percent": len([r for r in predicted_ranks if r <= max(1, len(predictions) * 0.10)])
        },
        "score_statistics": {
            "mean_mock_score": statistics.mean(mock_scores),
            "median_mock_score": statistics.median(mock_scores),
            "std_dev_mock_score": statistics.stdev(mock_scores) if len(mock_scores) > 1 else 0
        }
    }
    
    return analytics