from typing import Optional, List, Dict, Any
from datetime import datetime

from app.repositories.base import BaseRepository
from app.models import Submission, Subject
from app.core.exceptions import DuplicateResourceException

class SubmissionRepository(BaseRepository[Submission]):
    """Repository for Submission entities with optimized queries"""
    
    def _to_entity(self, document: Dict[str, Any]) -> Submission:
        """Convert MongoDB document to Submission entity"""
        if not document:
            return None
        
        document.pop('_id', None)
        return Submission(**document)
    
    def _to_document(self, entity: Submission) -> Dict[str, Any]:
        """Convert Submission entity to MongoDB document"""
        return entity.dict()
    
    async def create_submission(self, submission: Submission) -> str:
        """Create submission with duplicate check"""
        # Check for duplicate submission
        existing = await self.exists({
            "test_id": submission.test_id,
            "user_id": submission.user_id,
            "question_id": submission.question_id
        })
        
        if existing:
            raise DuplicateResourceException(
                "Answer already submitted for this question"
            )
        
        return await self.create(submission)
    
    async def find_user_submissions(
        self, 
        test_id: str, 
        user_id: str,
        limit: Optional[int] = None
    ) -> List[Submission]:
        """Find all submissions by user for a test"""
        return await self.find_many(
            filter_dict={"test_id": test_id, "user_id": user_id},
            sort_by=[("submitted_at", 1)],
            limit=limit
        )
    
    async def get_user_score_summary(self, test_id: str, user_id: str) -> Dict[str, Any]:
        """Get user's score summary for a test"""
        pipeline = [
            {
                "$match": {
                    "test_id": test_id,
                    "user_id": user_id
                }
            },
            {
                "$group": {
                    "_id": None,
                    "total_questions": {"$sum": 1},
                    "correct_answers": {"$sum": {"$cond": ["$is_correct", 1, 0]}},
                    "total_score": {"$sum": "$marks_earned"},
                    "subjects": {"$addToSet": "$subject"}
                }
            }
        ]
        
        result = await self.aggregate(pipeline)
        return result[0] if result else {
            "total_questions": 0,
            "correct_answers": 0,
            "total_score": 0,
            "subjects": []
        }
    
    async def get_subject_wise_performance(
        self, 
        test_id: str, 
        user_id: str
    ) -> List[Dict[str, Any]]:
        """Get subject-wise performance breakdown"""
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
                    "total_marks": {"$sum": "$marks_earned"},
                    "avg_time_per_question": {"$avg": "$time_taken_seconds"}
                }
            },
            {
                "$project": {
                    "subject": "$_id",
                    "total_questions": 1,
                    "correct_answers": 1,
                    "total_marks": 1,
                    "accuracy": {
                        "$cond": [
                            {"$gt": ["$total_questions", 0]},
                            {"$multiply": [{"$divide": ["$correct_answers", "$total_questions"]}, 100]},
                            0
                        ]
                    },
                    "avg_time_per_question": 1,
                    "_id": 0
                }
            },
            {"$sort": {"subject": 1}}
        ]
        
        return await self.aggregate(pipeline)
    
    async def get_test_submission_stats(self, test_id: str) -> Dict[str, Any]:
        """Get overall submission statistics for a test"""
        pipeline = [
            {"$match": {"test_id": test_id}},
            {
                "$group": {
                    "_id": None,
                    "total_submissions": {"$sum": 1},
                    "unique_users": {"$addToSet": "$user_id"},
                    "total_score": {"$sum": "$marks_earned"},
                    "correct_submissions": {"$sum": {"$cond": ["$is_correct", 1, 0]}},
                    "subjects_attempted": {"$addToSet": "$subject"}
                }
            },
            {
                "$project": {
                    "total_submissions": 1,
                    "unique_users_count": {"$size": "$unique_users"},
                    "average_score": {"$divide": ["$total_score", "$total_submissions"]},
                    "overall_accuracy": {
                        "$multiply": [
                            {"$divide": ["$correct_submissions", "$total_submissions"]}, 
                            100
                        ]
                    },
                    "subjects_count": {"$size": "$subjects_attempted"},
                    "_id": 0
                }
            }
        ]
        
        result = await self.aggregate(pipeline)
        return result[0] if result else {}
    
    async def get_user_rankings_data(self, test_id: str) -> List[Dict[str, Any]]:
        """Get data for user rankings calculation"""
        pipeline = [
            {"$match": {"test_id": test_id}},
            {
                "$group": {
                    "_id": "$user_id",
                    "total_score": {"$sum": "$marks_earned"},
                    "total_questions": {"$sum": 1},
                    "correct_answers": {"$sum": {"$cond": ["$is_correct", 1, 0]}}
                }
            },
            {
                "$project": {
                    "user_id": "$_id",
                    "total_score": 1,
                    "total_questions": 1,
                    "correct_answers": 1,
                    "accuracy": {
                        "$multiply": [
                            {"$divide": ["$correct_answers", "$total_questions"]}, 
                            100
                        ]
                    },
                    "_id": 0
                }
            },
            {"$sort": {"total_score": -1}}
        ]
        
        return await self.aggregate(pipeline)
    
    async def bulk_insert_submissions(self, submissions: List[Submission]) -> List[str]:
        """Bulk insert submissions for performance"""
        return await self.create_many(submissions)