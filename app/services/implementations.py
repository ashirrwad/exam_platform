from typing import List, Dict, Any, Optional
from datetime import datetime
import uuid
import json
import redis.asyncio as redis
from passlib.context import CryptContext

from app.services.interfaces import (
    IUserService, ITestService, ISubmissionService,
    IResultService, IPredictionService, ICacheService,
    INotificationService, IScoringService
)
from app.models import User, Test, Submission, Result, PredictionResult
from app.repositories.user_repository import UserRepository
from app.repositories.submission_repository import SubmissionRepository
from app.factories.user_factory import user_factory_manager
from app.factories.test_factory import test_factory_manager
from app.strategies.scoring_strategy import scoring_strategy_manager
from app.strategies.prediction_strategy import prediction_strategy_manager
from app.observers.event_system import (
    publish_submission_created, publish_test_results_calculated,
    publish_user_result_generated, publish_prediction_generated
)
from app.core.config import settings
from app.core.exceptions import (
    ValidationException, ResourceNotFoundException,
    DuplicateResourceException, BusinessLogicException
)
from app.core.logging import app_logger, PerformanceLogger

class UserService(IUserService):
    """User service implementation"""
    
    def __init__(self, user_repository: UserRepository):
        self.user_repository = user_repository
        self.pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    
    async def create_user(self, email: str, name: str, password: str) -> User:
        """Create a new user"""
        with PerformanceLogger("user_creation", email=email):
            # Validate input
            if not email or not name or not password:
                raise ValidationException("Email, name, and password are required")
            
            if len(password) < 8:
                raise ValidationException("Password must be at least 8 characters long")
            
            # Create user using factory
            user = user_factory_manager.create_user(
                factory_type="standard",
                email=email,
                name=name
            )
            
            # Hash password
            password_hash = self.pwd_context.hash(password)
            
            # Save to repository
            await self.user_repository.create_user(user, password_hash)
            
            app_logger.info(f"User created: {user.user_id}", extra={"user_id": user.user_id})
            return user
    
    async def authenticate_user(self, email: str, password: str) -> Optional[User]:
        """Authenticate user credentials"""
        with PerformanceLogger("user_authentication", email=email):
            if not email or not password:
                return None
            
            # Get password hash
            password_hash = await self.user_repository.get_password_hash(email)
            if not password_hash:
                return None
            
            # Verify password
            if not self.pwd_context.verify(password, password_hash):
                return None
            
            # Get user
            user = await self.user_repository.find_by_email(email)
            if user:
                # Update last login
                await self.user_repository.update_last_login(user.user_id)
                app_logger.info(f"User authenticated: {user.user_id}", extra={"user_id": user.user_id})
            
            return user
    
    async def get_user_by_id(self, user_id: str) -> Optional[User]:
        """Get user by ID"""
        return await self.user_repository.find_by_user_id(user_id)
    
    async def get_user_statistics(self, user_id: str) -> Dict[str, Any]:
        """Get user statistics"""
        return await self.user_repository.get_user_statistics(user_id)

class SubmissionService(ISubmissionService):
    """Submission service implementation"""
    
    def __init__(self, submission_repository: SubmissionRepository):
        self.submission_repository = submission_repository
    
    async def submit_answer(
        self,
        test_id: str,
        user_id: str,
        question_id: str,
        selected_answer: str
    ) -> str:
        """Submit an answer"""
        with PerformanceLogger("answer_submission", user_id=user_id, test_id=test_id):
            # Create submission
            submission = Submission(
                submission_id=str(uuid.uuid4()),
                test_id=test_id,
                user_id=user_id,
                question_id=question_id,
                selected_answer=selected_answer,
                is_correct=True,  # Will be calculated by business logic
                marks_earned=5,   # Will be calculated by business logic
                subject="math_basic"  # Will be determined by question
            )
            
            # Save submission
            submission_id = await self.submission_repository.create_submission(submission)
            
            # Publish event
            await publish_submission_created(user_id, test_id, {
                "submission_id": submission_id,
                "question_id": question_id,
                "selected_answer": selected_answer,
                "subject": submission.subject.value,
                "is_correct": submission.is_correct
            })
            
            return submission_id
    
    async def get_user_submissions(self, test_id: str, user_id: str) -> List[Submission]:
        """Get user submissions for a test"""
        return await self.submission_repository.find_user_submissions(test_id, user_id)
    
    async def get_user_progress(self, test_id: str, user_id: str) -> Dict[str, Any]:
        """Get user progress for a test"""
        with PerformanceLogger("user_progress_calculation", user_id=user_id, test_id=test_id):
            score_summary = await self.submission_repository.get_user_score_summary(test_id, user_id)
            subject_performance = await self.submission_repository.get_subject_wise_performance(test_id, user_id)
            
            return {
                "score_summary": score_summary,
                "subject_performance": subject_performance
            }

class ScoringService(IScoringService):
    """Scoring service implementation"""
    
    async def calculate_score(
        self,
        submissions: List[Submission],
        questions: List[Dict[str, Any]],
        strategy: str = "standard"
    ) -> Dict[str, Any]:
        """Calculate score using specified strategy"""
        with PerformanceLogger("score_calculation", strategy=strategy, submission_count=len(submissions)):
            return scoring_strategy_manager.calculate_score(strategy, submissions, questions)
    
    async def calculate_percentile(
        self,
        score: int,
        all_scores: List[int],
        strategy: str = "standard"
    ) -> float:
        """Calculate percentile using specified strategy"""
        scoring_strategy = scoring_strategy_manager.get_strategy(strategy)
        return scoring_strategy.calculate_percentile(score, all_scores)

class ResultService(IResultService):
    """Result service implementation"""
    
    def __init__(self, scoring_service: IScoringService):
        self.scoring_service = scoring_service
    
    async def calculate_test_results(self, test_id: str) -> Dict[str, Any]:
        """Calculate results for all test participants"""
        with PerformanceLogger("test_results_calculation", test_id=test_id):
            # This is a simplified implementation
            # In reality, this would involve complex aggregations
            
            results_data = {
                "test_id": test_id,
                "participant_count": 1000,  # Mock data
                "average_score": 650,
                "calculation_completed_at": datetime.utcnow()
            }
            
            # Publish event
            await publish_test_results_calculated(test_id, results_data)
            
            return results_data
    
    async def get_user_result(self, test_id: str, user_id: str) -> Optional[Result]:
        """Get individual user result"""
        # Mock implementation
        return None
    
    async def get_leaderboard(self, test_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Get test leaderboard"""
        # Mock implementation
        return []

class PredictionService(IPredictionService):
    """Prediction service implementation"""
    
    async def generate_prediction(
        self,
        user_id: str,
        mock_test_id: str,
        reference_exam: str,
        reference_year: int
    ) -> PredictionResult:
        """Generate performance prediction"""
        with PerformanceLogger("prediction_generation", user_id=user_id, mock_test_id=mock_test_id):
            # Mock prediction data
            mock_score = 750
            mock_subject_scores = {"math": 250, "verbal": 250, "reasoning": 250}
            reference_distribution = {"total_participants": 100000, "mean": 650, "std_dev": 120}
            reference_subject_distributions = {}
            
            # Use prediction strategy
            prediction_result = prediction_strategy_manager.predict_performance(
                "ensemble",
                mock_score,
                mock_subject_scores,
                reference_distribution,
                reference_subject_distributions
            )
            
            # Create result object
            prediction = PredictionResult(
                user_id=user_id,
                mock_test_id=mock_test_id,
                mock_score=mock_score,
                predicted_rank=prediction_result["predicted_rank"],
                predicted_percentile=prediction_result["predicted_percentile"],
                predicted_subject_percentiles=prediction_result["predicted_subject_percentiles"],
                confidence_score=prediction_result["confidence_score"]
            )
            
            # Publish event
            await publish_prediction_generated(user_id, {
                "mock_test_id": mock_test_id,
                "predicted_rank": prediction.predicted_rank,
                "predicted_percentile": prediction.predicted_percentile,
                "confidence_score": prediction.confidence_score
            })
            
            return prediction
    
    async def get_prediction_history(self, user_id: str, limit: int = 10) -> List[PredictionResult]:
        """Get user's prediction history"""
        # Mock implementation
        return []

class CacheService(ICacheService):
    """Redis cache service implementation"""
    
    def __init__(self):
        self.redis_client = None
        self._initialize_redis()
    
    def _initialize_redis(self):
        """Initialize Redis connection"""
        try:
            self.redis_client = redis.from_url(settings.redis_url, decode_responses=True)
            app_logger.info("Redis cache service initialized")
        except Exception as e:
            app_logger.error(f"Failed to initialize Redis: {str(e)}")
    
    async def get(self, key: str) -> Optional[str]:
        """Get value from cache"""
        if not self.redis_client:
            return None
        
        try:
            return await self.redis_client.get(key)
        except Exception as e:
            app_logger.error(f"Cache get error: {str(e)}")
            return None
    
    async def set(self, key: str, value: str, ttl: Optional[int] = None) -> None:
        """Set value in cache"""
        if not self.redis_client:
            return
        
        try:
            if ttl:
                await self.redis_client.setex(key, ttl, value)
            else:
                await self.redis_client.set(key, value)
        except Exception as e:
            app_logger.error(f"Cache set error: {str(e)}")
    
    async def delete(self, key: str) -> None:
        """Delete value from cache"""
        if not self.redis_client:
            return
        
        try:
            await self.redis_client.delete(key)
        except Exception as e:
            app_logger.error(f"Cache delete error: {str(e)}")
    
    async def exists(self, key: str) -> bool:
        """Check if key exists in cache"""
        if not self.redis_client:
            return False
        
        try:
            return await self.redis_client.exists(key) > 0
        except Exception as e:
            app_logger.error(f"Cache exists error: {str(e)}")
            return False
    
    async def health_check(self) -> bool:
        """Check cache service health"""
        if not self.redis_client:
            return False
        
        try:
            await self.redis_client.ping()
            return True
        except Exception:
            return False

class NotificationService(INotificationService):
    """Mock notification service implementation"""
    
    async def send_email(
        self,
        to_email: str,
        subject: str,
        body: str,
        template: Optional[str] = None
    ) -> bool:
        """Send email notification (mock implementation)"""
        app_logger.info(
            f"Email sent to {to_email}: {subject}",
            extra={"to_email": to_email, "subject": subject, "template": template}
        )
        return True
    
    async def send_sms(self, phone: str, message: str) -> bool:
        """Send SMS notification (mock implementation)"""
        app_logger.info(
            f"SMS sent to {phone}: {message}",
            extra={"phone": phone, "message": message}
        )
        return True
    
    async def send_push_notification(self, user_id: str, title: str, message: str) -> bool:
        """Send push notification (mock implementation)"""
        app_logger.info(
            f"Push notification sent to {user_id}: {title}",
            extra={"user_id": user_id, "title": title, "message": message}
        )
        return True
    
    async def health_check(self) -> bool:
        """Check notification service health"""
        return True

class TestService(ITestService):
    """Test service implementation"""
    
    async def create_test(self, test_data: Dict[str, Any]) -> Test:
        """Create a new test"""
        test_type = test_data.get("type", "mock")
        return test_factory_manager.create_test(test_type, **test_data)
    
    async def get_test_by_id(self, test_id: str) -> Optional[Test]:
        """Get test by ID"""
        # Mock implementation
        return None
    
    async def start_test(self, test_id: str) -> bool:
        """Start a test"""
        app_logger.info(f"Test started: {test_id}", extra={"test_id": test_id})
        return True
    
    async def end_test(self, test_id: str) -> bool:
        """End a test"""
        app_logger.info(f"Test ended: {test_id}", extra={"test_id": test_id})
        return True