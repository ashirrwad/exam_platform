import logging
import sys
from datetime import datetime
from typing import Dict, Any
import json

from app.core.config import settings

class JSONFormatter(logging.Formatter):
    """JSON formatter for structured logging"""
    
    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        
        # Add extra fields if present
        if hasattr(record, "user_id"):
            log_data["user_id"] = record.user_id
        if hasattr(record, "test_id"):
            log_data["test_id"] = record.test_id
        if hasattr(record, "request_id"):
            log_data["request_id"] = record.request_id
        if hasattr(record, "duration_ms"):
            log_data["duration_ms"] = record.duration_ms
        
        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        
        return json.dumps(log_data)

def setup_logging():
    """Configure application logging"""
    
    # Create logger
    logger = logging.getLogger("exam_platform")
    logger.setLevel(getattr(logging, settings.log_level.upper()))
    
    # Remove existing handlers
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
    
    # Create console handler
    console_handler = logging.StreamHandler(sys.stdout)
    
    if settings.environment == "production":
        # Use JSON formatter for production
        formatter = JSONFormatter()
    else:
        # Use simple formatter for development
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
    
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # Prevent duplicate logs
    logger.propagate = False
    
    return logger

# Create application logger
app_logger = setup_logging()

class PerformanceLogger:
    """Context manager for performance logging"""
    
    def __init__(self, operation: str, **kwargs):
        self.operation = operation
        self.kwargs = kwargs
        self.start_time = None
    
    def __enter__(self):
        self.start_time = datetime.utcnow()
        app_logger.info(f"Starting {self.operation}", extra=self.kwargs)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.start_time:
            duration = (datetime.utcnow() - self.start_time).total_seconds() * 1000
            
            extra_data = {
                **self.kwargs,
                "duration_ms": round(duration, 2)
            }
            
            if exc_type:
                app_logger.error(
                    f"Failed {self.operation}",
                    extra=extra_data,
                    exc_info=True
                )
            else:
                app_logger.info(f"Completed {self.operation}", extra=extra_data)

def log_user_action(action: str, user_id: str, **kwargs):
    """Log user actions for audit trail"""
    app_logger.info(
        f"User action: {action}",
        extra={
            "user_id": user_id,
            "action": action,
            **kwargs
        }
    )

def log_business_event(event: str, **kwargs):
    """Log important business events"""
    app_logger.info(
        f"Business event: {event}",
        extra={
            "event_type": "business",
            "event": event,
            **kwargs
        }
    )

def log_security_event(event: str, **kwargs):
    """Log security-related events"""
    app_logger.warning(
        f"Security event: {event}",
        extra={
            "event_type": "security",
            "event": event,
            **kwargs
        }
    )