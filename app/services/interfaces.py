from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from datetime import datetime

from app.models import User, Test, Submission, Result, PredictionResult

class IUserService(ABC):
    """Interface for user service operations"""
    
    @abstractmethod
    async def create_user(self, email: str, name: str, password: str) -> User:
        pass
    
    @abstractmethod
    async def authenticate_user(self, email: str, password: str) -> Optional[User]:
        pass
    
    @abstractmethod
    async def get_user_by_id(self, user_id: str) -> Optional[User]:
        pass
    
    @abstractmethod
    async def get_user_statistics(self, user_id: str) -> Dict[str, Any]:
        pass

class ITestService(ABC):
    """Interface for test service operations"""
    
    @abstractmethod
    async def create_test(self, test_data: Dict[str, Any]) -> Test:
        pass
    
    @abstractmethod
    async def get_test_by_id(self, test_id: str) -> Optional[Test]:
        pass
    
    @abstractmethod
    async def start_test(self, test_id: str) -> bool:
        pass
    
    @abstractmethod
    async def end_test(self, test_id: str) -> bool:
        pass

class ISubmissionService(ABC):
    """Interface for submission service operations"""
    
    @abstractmethod
    async def submit_answer(
        self,
        test_id: str,
        user_id: str,
        question_id: str,
        selected_answer: str
    ) -> str:
        pass
    
    @abstractmethod
    async def get_user_submissions(
        self,
        test_id: str,
        user_id: str
    ) -> List[Submission]:
        pass
    
    @abstractmethod
    async def get_user_progress(
        self,
        test_id: str,
        user_id: str
    ) -> Dict[str, Any]:
        pass

class IResultService(ABC):
    """Interface for result service operations"""
    
    @abstractmethod
    async def calculate_test_results(self, test_id: str) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    async def get_user_result(self, test_id: str, user_id: str) -> Optional[Result]:
        pass
    
    @abstractmethod
    async def get_leaderboard(
        self,
        test_id: str,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        pass

class IPredictionService(ABC):
    """Interface for prediction service operations"""
    
    @abstractmethod
    async def generate_prediction(
        self,
        user_id: str,
        mock_test_id: str,
        reference_exam: str,
        reference_year: int
    ) -> PredictionResult:
        pass
    
    @abstractmethod
    async def get_prediction_history(
        self,
        user_id: str,
        limit: int = 10
    ) -> List[PredictionResult]:
        pass

class ICacheService(ABC):
    """Interface for cache service operations"""
    
    @abstractmethod
    async def get(self, key: str) -> Optional[str]:
        pass
    
    @abstractmethod
    async def set(self, key: str, value: str, ttl: Optional[int] = None) -> None:
        pass
    
    @abstractmethod
    async def delete(self, key: str) -> None:
        pass
    
    @abstractmethod
    async def exists(self, key: str) -> bool:
        pass

class INotificationService(ABC):
    """Interface for notification service operations"""
    
    @abstractmethod
    async def send_email(
        self,
        to_email: str,
        subject: str,
        body: str,
        template: Optional[str] = None
    ) -> bool:
        pass
    
    @abstractmethod
    async def send_sms(self, phone: str, message: str) -> bool:
        pass
    
    @abstractmethod
    async def send_push_notification(
        self,
        user_id: str,
        title: str,
        message: str
    ) -> bool:
        pass

class IScoringService(ABC):
    """Interface for scoring service operations"""
    
    @abstractmethod
    async def calculate_score(
        self,
        submissions: List[Submission],
        questions: List[Dict[str, Any]],
        strategy: str = "standard"
    ) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    async def calculate_percentile(
        self,
        score: int,
        all_scores: List[int],
        strategy: str = "standard"
    ) -> float:
        pass