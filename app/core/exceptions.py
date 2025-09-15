from fastapi import HTTPException, status
from typing import Optional, Dict, Any

class BaseExamPlatformException(Exception):
    """Base exception for exam platform"""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        self.message = message
        self.details = details or {}
        super().__init__(self.message)

class DatabaseException(BaseExamPlatformException):
    """Database operation failures"""
    pass

class ValidationException(BaseExamPlatformException):
    """Data validation failures"""
    pass

class AuthenticationException(BaseExamPlatformException):
    """Authentication failures"""
    pass

class AuthorizationException(BaseExamPlatformException):
    """Authorization failures"""
    pass

class BusinessLogicException(BaseExamPlatformException):
    """Business rule violations"""
    pass

class RateLimitException(BaseExamPlatformException):
    """Rate limiting violations"""
    pass

class ResourceNotFoundException(BaseExamPlatformException):
    """Resource not found"""
    pass

class DuplicateResourceException(BaseExamPlatformException):
    """Duplicate resource creation"""
    pass

class TestStateException(BaseExamPlatformException):
    """Invalid test state for operation"""
    pass

class SubmissionException(BaseExamPlatformException):
    """Submission-related errors"""
    pass

class ResultCalculationException(BaseExamPlatformException):
    """Result calculation errors"""
    pass

class PredictionException(BaseExamPlatformException):
    """Prediction generation errors"""
    pass

# HTTP Exception mappings
def map_to_http_exception(exc: BaseExamPlatformException) -> HTTPException:
    """Map domain exceptions to HTTP exceptions"""
    
    exception_mapping = {
        ResourceNotFoundException: status.HTTP_404_NOT_FOUND,
        DuplicateResourceException: status.HTTP_409_CONFLICT,
        ValidationException: status.HTTP_422_UNPROCESSABLE_ENTITY,
        AuthenticationException: status.HTTP_401_UNAUTHORIZED,
        AuthorizationException: status.HTTP_403_FORBIDDEN,
        BusinessLogicException: status.HTTP_400_BAD_REQUEST,
        RateLimitException: status.HTTP_429_TOO_MANY_REQUESTS,
        TestStateException: status.HTTP_400_BAD_REQUEST,
        SubmissionException: status.HTTP_400_BAD_REQUEST,
        ResultCalculationException: status.HTTP_500_INTERNAL_SERVER_ERROR,
        PredictionException: status.HTTP_500_INTERNAL_SERVER_ERROR,
        DatabaseException: status.HTTP_500_INTERNAL_SERVER_ERROR,
    }
    
    status_code = exception_mapping.get(type(exc), status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    return HTTPException(
        status_code=status_code,
        detail={
            "message": exc.message,
            "details": exc.details,
            "error_type": type(exc).__name__
        }
    )