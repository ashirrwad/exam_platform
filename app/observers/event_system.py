from abc import ABC, abstractmethod
from typing import Dict, List, Any, Callable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import asyncio
import json
from concurrent.futures import ThreadPoolExecutor

from app.core.logging import app_logger, log_business_event

class EventType(str, Enum):
    # Submission Events
    SUBMISSION_CREATED = "submission_created"
    SUBMISSION_BATCH_COMPLETED = "submission_batch_completed"
    
    # Test Events
    TEST_STARTED = "test_started"
    TEST_COMPLETED = "test_completed"
    TEST_RESULTS_CALCULATED = "test_results_calculated"
    
    # User Events
    USER_REGISTERED = "user_registered"
    USER_LOGIN = "user_login"
    USER_RESULT_GENERATED = "user_result_generated"
    
    # Prediction Events
    PREDICTION_GENERATED = "prediction_generated"
    PREDICTION_ACCURACY_UPDATED = "prediction_accuracy_updated"
    
    # System Events
    CACHE_CLEARED = "cache_cleared"
    DATABASE_ERROR = "database_error"
    RATE_LIMIT_EXCEEDED = "rate_limit_exceeded"

@dataclass
class Event:
    """Event data structure"""
    event_type: EventType
    data: Dict[str, Any]
    timestamp: datetime
    event_id: str = None
    user_id: str = None
    test_id: str = None
    
    def __post_init__(self):
        if not self.event_id:
            import uuid
            self.event_id = str(uuid.uuid4())
        if not self.timestamp:
            self.timestamp = datetime.utcnow()

class EventObserver(ABC):
    """Abstract observer for events"""
    
    @abstractmethod
    async def handle_event(self, event: Event) -> None:
        pass
    
    @abstractmethod
    def get_supported_event_types(self) -> List[EventType]:
        pass

class EventPublisher:
    """Event publisher implementing observer pattern"""
    
    def __init__(self):
        self._observers: Dict[EventType, List[EventObserver]] = {}
        self._event_history: List[Event] = []
        self._max_history_size = 1000
        self._executor = ThreadPoolExecutor(max_workers=5)
    
    def subscribe(self, observer: EventObserver) -> None:
        """Subscribe observer to events"""
        for event_type in observer.get_supported_event_types():
            if event_type not in self._observers:
                self._observers[event_type] = []
            self._observers[event_type].append(observer)
        
        app_logger.info(
            f"Observer subscribed: {observer.__class__.__name__}",
            extra={"event_types": observer.get_supported_event_types()}
        )
    
    def unsubscribe(self, observer: EventObserver) -> None:
        """Unsubscribe observer from all events"""
        for event_type in observer.get_supported_event_types():
            if event_type in self._observers:
                self._observers[event_type] = [
                    obs for obs in self._observers[event_type] if obs != observer
                ]
        
        app_logger.info(f"Observer unsubscribed: {observer.__class__.__name__}")
    
    async def publish(self, event: Event) -> None:
        """Publish event to all subscribed observers"""
        # Add to history
        self._add_to_history(event)
        
        # Log the event
        log_business_event(
            f"Event published: {event.event_type}",
            event_id=event.event_id,
            user_id=event.user_id,
            test_id=event.test_id,
            event_data=event.data
        )
        
        # Notify observers
        observers = self._observers.get(event.event_type, [])
        if observers:
            # Run observers concurrently
            tasks = [observer.handle_event(event) for observer in observers]
            try:
                await asyncio.gather(*tasks, return_exceptions=True)
            except Exception as e:
                app_logger.error(
                    f"Error in event observers: {str(e)}",
                    extra={"event_id": event.event_id, "event_type": event.event_type}
                )
    
    def _add_to_history(self, event: Event) -> None:
        """Add event to history with size management"""
        self._event_history.append(event)
        
        # Trim history if too large
        if len(self._event_history) > self._max_history_size:
            self._event_history = self._event_history[-self._max_history_size:]
    
    def get_recent_events(
        self, 
        event_type: EventType = None, 
        limit: int = 100
    ) -> List[Event]:
        """Get recent events optionally filtered by type"""
        events = self._event_history
        
        if event_type:
            events = [e for e in events if e.event_type == event_type]
        
        return events[-limit:] if limit else events
    
    def get_observer_count(self, event_type: EventType) -> int:
        """Get number of observers for an event type"""
        return len(self._observers.get(event_type, []))

# Result Notification Observers
class EmailNotificationObserver(EventObserver):
    """Observer for sending email notifications"""
    
    def __init__(self, email_service=None):
        self.email_service = email_service
    
    async def handle_event(self, event: Event) -> None:
        """Handle events that require email notifications"""
        try:
            if event.event_type == EventType.TEST_RESULTS_CALCULATED:
                await self._send_results_notification(event)
            elif event.event_type == EventType.USER_RESULT_GENERATED:
                await self._send_user_result_notification(event)
            elif event.event_type == EventType.PREDICTION_GENERATED:
                await self._send_prediction_notification(event)
        except Exception as e:
            app_logger.error(
                f"Email notification failed: {str(e)}",
                extra={"event_id": event.event_id}
            )
    
    async def _send_results_notification(self, event: Event) -> None:
        """Send notification when test results are calculated"""
        test_id = event.test_id
        participant_count = event.data.get("participant_count", 0)
        
        # In a real implementation, this would send emails to administrators
        app_logger.info(
            f"Results notification: Test {test_id} completed with {participant_count} participants",
            extra={"test_id": test_id, "participant_count": participant_count}
        )
    
    async def _send_user_result_notification(self, event: Event) -> None:
        """Send notification when individual user result is ready"""
        user_id = event.user_id
        test_id = event.test_id
        score = event.data.get("score", 0)
        rank = event.data.get("rank", 0)
        
        # In a real implementation, this would send email to the user
        app_logger.info(
            f"User result notification: User {user_id} scored {score} (rank {rank}) in test {test_id}",
            extra={"user_id": user_id, "test_id": test_id, "score": score, "rank": rank}
        )
    
    async def _send_prediction_notification(self, event: Event) -> None:
        """Send notification when prediction is generated"""
        user_id = event.user_id
        mock_test_id = event.data.get("mock_test_id")
        predicted_rank = event.data.get("predicted_rank")
        confidence = event.data.get("confidence_score")
        
        app_logger.info(
            f"Prediction notification: User {user_id} predicted rank {predicted_rank} (confidence: {confidence})",
            extra={"user_id": user_id, "mock_test_id": mock_test_id}
        )
    
    def get_supported_event_types(self) -> List[EventType]:
        return [
            EventType.TEST_RESULTS_CALCULATED,
            EventType.USER_RESULT_GENERATED,
            EventType.PREDICTION_GENERATED
        ]

class CacheInvalidationObserver(EventObserver):
    """Observer for cache invalidation on data changes"""
    
    def __init__(self, cache_client=None):
        self.cache_client = cache_client
    
    async def handle_event(self, event: Event) -> None:
        """Handle events that require cache invalidation"""
        try:
            if event.event_type == EventType.TEST_RESULTS_CALCULATED:
                await self._invalidate_test_caches(event)
            elif event.event_type == EventType.SUBMISSION_CREATED:
                await self._invalidate_user_caches(event)
            elif event.event_type == EventType.USER_RESULT_GENERATED:
                await self._invalidate_result_caches(event)
        except Exception as e:
            app_logger.error(
                f"Cache invalidation failed: {str(e)}",
                extra={"event_id": event.event_id}
            )
    
    async def _invalidate_test_caches(self, event: Event) -> None:
        """Invalidate test-related caches"""
        test_id = event.test_id
        
        if not self.cache_client:
            return
        
        # Cache keys to invalidate
        cache_keys = [
            f"leaderboard:{test_id}",
            f"test_stats:{test_id}",
            f"results:{test_id}:*"
        ]
        
        for key in cache_keys:
            try:
                if "*" in key:
                    # Pattern-based deletion
                    keys = await self.cache_client.keys(key)
                    if keys:
                        await self.cache_client.delete(*keys)
                else:
                    await self.cache_client.delete(key)
            except Exception:
                pass
        
        app_logger.info(
            f"Invalidated test caches for test {test_id}",
            extra={"test_id": test_id, "cache_keys": cache_keys}
        )
    
    async def _invalidate_user_caches(self, event: Event) -> None:
        """Invalidate user-related caches"""
        user_id = event.user_id
        test_id = event.test_id
        
        if not self.cache_client:
            return
        
        cache_keys = [
            f"user_progress:{user_id}:{test_id}",
            f"user_submissions:{user_id}:{test_id}"
        ]
        
        for key in cache_keys:
            try:
                await self.cache_client.delete(key)
            except Exception:
                pass
        
        app_logger.info(
            f"Invalidated user caches for user {user_id}",
            extra={"user_id": user_id, "test_id": test_id}
        )
    
    async def _invalidate_result_caches(self, event: Event) -> None:
        """Invalidate result-related caches"""
        user_id = event.user_id
        test_id = event.test_id
        
        if not self.cache_client:
            return
        
        cache_keys = [
            f"user_result:{user_id}:{test_id}",
            f"user_rank:{user_id}:{test_id}"
        ]
        
        for key in cache_keys:
            try:
                await self.cache_client.delete(key)
            except Exception:
                pass
        
        app_logger.info(
            f"Invalidated result caches for user {user_id}",
            extra={"user_id": user_id, "test_id": test_id}
        )
    
    def get_supported_event_types(self) -> List[EventType]:
        return [
            EventType.TEST_RESULTS_CALCULATED,
            EventType.SUBMISSION_CREATED,
            EventType.USER_RESULT_GENERATED
        ]

class AnalyticsObserver(EventObserver):
    """Observer for collecting analytics data"""
    
    def __init__(self, analytics_service=None):
        self.analytics_service = analytics_service
        self.metrics = {
            "submissions_count": 0,
            "test_completions": 0,
            "predictions_generated": 0,
            "user_registrations": 0
        }
    
    async def handle_event(self, event: Event) -> None:
        """Handle events for analytics collection"""
        try:
            if event.event_type == EventType.SUBMISSION_CREATED:
                self.metrics["submissions_count"] += 1
                await self._track_submission_metrics(event)
            
            elif event.event_type == EventType.TEST_COMPLETED:
                self.metrics["test_completions"] += 1
                await self._track_test_completion(event)
            
            elif event.event_type == EventType.PREDICTION_GENERATED:
                self.metrics["predictions_generated"] += 1
                await self._track_prediction_metrics(event)
            
            elif event.event_type == EventType.USER_REGISTERED:
                self.metrics["user_registrations"] += 1
                await self._track_user_registration(event)
                
        except Exception as e:
            app_logger.error(
                f"Analytics tracking failed: {str(e)}",
                extra={"event_id": event.event_id}
            )
    
    async def _track_submission_metrics(self, event: Event) -> None:
        """Track submission-related metrics"""
        subject = event.data.get("subject")
        is_correct = event.data.get("is_correct", False)
        
        app_logger.info(
            f"Submission tracked: Subject {subject}, Correct: {is_correct}",
            extra={
                "metric_type": "submission",
                "subject": subject,
                "is_correct": is_correct,
                "user_id": event.user_id,
                "test_id": event.test_id
            }
        )
    
    async def _track_test_completion(self, event: Event) -> None:
        """Track test completion metrics"""
        completion_time = event.data.get("completion_time_minutes")
        total_score = event.data.get("total_score")
        
        app_logger.info(
            f"Test completion tracked: Score {total_score}, Time {completion_time}min",
            extra={
                "metric_type": "test_completion",
                "completion_time": completion_time,
                "total_score": total_score,
                "user_id": event.user_id,
                "test_id": event.test_id
            }
        )
    
    async def _track_prediction_metrics(self, event: Event) -> None:
        """Track prediction-related metrics"""
        predicted_rank = event.data.get("predicted_rank")
        confidence = event.data.get("confidence_score")
        
        app_logger.info(
            f"Prediction tracked: Rank {predicted_rank}, Confidence {confidence}",
            extra={
                "metric_type": "prediction",
                "predicted_rank": predicted_rank,
                "confidence": confidence,
                "user_id": event.user_id
            }
        )
    
    async def _track_user_registration(self, event: Event) -> None:
        """Track user registration metrics"""
        app_logger.info(
            f"User registration tracked",
            extra={
                "metric_type": "user_registration",
                "user_id": event.user_id
            }
        )
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """Get current metrics summary"""
        return self.metrics.copy()
    
    def get_supported_event_types(self) -> List[EventType]:
        return [
            EventType.SUBMISSION_CREATED,
            EventType.TEST_COMPLETED,
            EventType.PREDICTION_GENERATED,
            EventType.USER_REGISTERED
        ]

# Global event publisher instance
event_publisher = EventPublisher()

# Utility functions for easy event publishing
async def publish_submission_created(user_id: str, test_id: str, submission_data: Dict[str, Any]):
    """Utility function to publish submission created event"""
    event = Event(
        event_type=EventType.SUBMISSION_CREATED,
        user_id=user_id,
        test_id=test_id,
        data=submission_data
    )
    await event_publisher.publish(event)

async def publish_test_results_calculated(test_id: str, results_data: Dict[str, Any]):
    """Utility function to publish test results calculated event"""
    event = Event(
        event_type=EventType.TEST_RESULTS_CALCULATED,
        test_id=test_id,
        data=results_data
    )
    await event_publisher.publish(event)

async def publish_user_result_generated(user_id: str, test_id: str, result_data: Dict[str, Any]):
    """Utility function to publish user result generated event"""
    event = Event(
        event_type=EventType.USER_RESULT_GENERATED,
        user_id=user_id,
        test_id=test_id,
        data=result_data
    )
    await event_publisher.publish(event)

async def publish_prediction_generated(user_id: str, prediction_data: Dict[str, Any]):
    """Utility function to publish prediction generated event"""
    event = Event(
        event_type=EventType.PREDICTION_GENERATED,
        user_id=user_id,
        data=prediction_data
    )
    await event_publisher.publish(event)