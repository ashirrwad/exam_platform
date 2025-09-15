from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
from datetime import datetime
import uuid
import random

from app.models import User
from app.core.config import settings

class UserFactoryInterface(ABC):
    """Abstract factory for creating users"""
    
    @abstractmethod
    def create_user(self, **kwargs) -> User:
        pass

class StandardUserFactory(UserFactoryInterface):
    """Factory for creating standard users"""
    
    def create_user(
        self,
        email: str,
        name: str,
        user_id: str = None,
        **kwargs
    ) -> User:
        """Create a standard user"""
        
        return User(
            user_id=user_id or self._generate_user_id(),
            email=email.lower().strip(),
            name=name.strip(),
            created_at=datetime.utcnow()
        )
    
    def _generate_user_id(self) -> str:
        """Generate unique user ID"""
        return f"user_{uuid.uuid4().hex[:12]}"

class TestUserFactory(UserFactoryInterface):
    """Factory for creating test users with predefined patterns"""
    
    def create_user(
        self,
        user_type: str = "regular",
        index: int = None,
        **kwargs
    ) -> User:
        """Create test user with predictable patterns"""
        
        user_patterns = {
            "regular": {
                "email_template": "testuser{}@example.com",
                "name_template": "Test User {}"
            },
            "admin": {
                "email_template": "admin{}@example.com", 
                "name_template": "Admin User {}"
            },
            "premium": {
                "email_template": "premium{}@example.com",
                "name_template": "Premium User {}"
            },
            "student": {
                "email_template": "student{}@example.com",
                "name_template": "Student {}"
            }
        }
        
        pattern = user_patterns.get(user_type, user_patterns["regular"])
        index = index or random.randint(1000, 9999)
        
        return User(
            user_id=f"test_{user_type}_{index}",
            email=pattern["email_template"].format(index),
            name=pattern["name_template"].format(index),
            created_at=datetime.utcnow()
        )

class BulkUserFactory(UserFactoryInterface):
    """Factory for creating users in bulk for testing"""
    
    def create_user(
        self,
        email: str = None,
        name: str = None,
        user_id: str = None,
        **kwargs
    ) -> User:
        """Create user with optional auto-generation"""
        
        if not email:
            email = self._generate_email()
        if not name:
            name = self._generate_name()
        if not user_id:
            user_id = self._generate_user_id()
        
        return User(
            user_id=user_id,
            email=email,
            name=name,
            created_at=datetime.utcnow()
        )
    
    def create_batch(self, count: int, **kwargs) -> list[User]:
        """Create multiple users at once"""
        users = []
        
        for i in range(count):
            user = self.create_user(
                email=f"bulkuser{i+1}@example.com",
                name=f"Bulk User {i+1}",
                user_id=f"bulk_{uuid.uuid4().hex[:8]}",
                **kwargs
            )
            users.append(user)
        
        return users
    
    def _generate_email(self) -> str:
        """Generate random email"""
        domains = ["example.com", "test.com", "demo.org"]
        username = f"user_{uuid.uuid4().hex[:8]}"
        domain = random.choice(domains)
        return f"{username}@{domain}"
    
    def _generate_name(self) -> str:
        """Generate random name"""
        first_names = ["John", "Jane", "Bob", "Alice", "Charlie", "Diana", "Eve", "Frank"]
        last_names = ["Smith", "Johnson", "Brown", "Davis", "Wilson", "Miller", "Moore", "Taylor"]
        
        return f"{random.choice(first_names)} {random.choice(last_names)}"
    
    def _generate_user_id(self) -> str:
        """Generate unique user ID"""
        return f"user_{uuid.uuid4().hex[:12]}"

class UserFactoryManager:
    """Manager for different user factories"""
    
    def __init__(self):
        self._factories = {
            "standard": StandardUserFactory(),
            "test": TestUserFactory(),
            "bulk": BulkUserFactory()
        }
    
    def get_factory(self, factory_type: str) -> UserFactoryInterface:
        """Get factory by type"""
        factory = self._factories.get(factory_type.lower())
        if not factory:
            raise ValueError(f"Unknown factory type: {factory_type}")
        return factory
    
    def create_user(self, factory_type: str = "standard", **kwargs) -> User:
        """Create user using appropriate factory"""
        factory = self.get_factory(factory_type)
        return factory.create_user(**kwargs)
    
    def create_users_batch(self, count: int, factory_type: str = "bulk", **kwargs) -> list[User]:
        """Create multiple users using bulk factory"""
        if factory_type == "bulk":
            factory = self.get_factory(factory_type)
            return factory.create_batch(count, **kwargs)
        else:
            # Fallback to individual creation
            factory = self.get_factory(factory_type)
            return [factory.create_user(**kwargs) for _ in range(count)]
    
    def register_factory(self, factory_type: str, factory: UserFactoryInterface):
        """Register new factory type"""
        self._factories[factory_type.lower()] = factory

# Global factory manager instance
user_factory_manager = UserFactoryManager()