from typing import Optional, List, Dict, Any
from datetime import datetime
import json

from app.repositories.base import CachedRepository
from app.models import User
from app.core.exceptions import ResourceNotFoundException, DuplicateResourceException

class UserRepository(CachedRepository[User]):
    """Repository for User entities with caching"""
    
    def _to_entity(self, document: Dict[str, Any]) -> User:
        """Convert MongoDB document to User entity"""
        if not document:
            return None
        
        # Remove MongoDB-specific fields and convert to User model
        document.pop('_id', None)
        document.pop('password_hash', None)  # Don't expose password hash in entity
        return User(**document)
    
    def _to_document(self, entity: User) -> Dict[str, Any]:
        """Convert User entity to MongoDB document"""
        return entity.dict()
    
    async def find_by_user_id(self, user_id: str) -> Optional[User]:
        """Find user by user_id with caching"""
        # Try cache first
        cached = await self._get_from_cache(f"user_id:{user_id}")
        if cached:
            return User.parse_raw(cached)
        
        user = await self.find_one({"user_id": user_id})
        if user:
            # Cache for future requests
            await self._set_cache(f"user_id:{user_id}", user.json())
        
        return user
    
    async def find_by_email(self, email: str) -> Optional[User]:
        """Find user by email with caching"""
        # Try cache first
        cached = await self._get_from_cache(f"email:{email}")
        if cached:
            return User.parse_raw(cached)
        
        user = await self.find_one({"email": email})
        if user:
            # Cache for future requests
            await self._set_cache(f"email:{email}", user.json())
        
        return user
    
    async def create_user(self, user: User, password_hash: str) -> str:
        """Create user with password hash"""
        # Check if user already exists
        existing_user = await self.find_by_email(user.email)
        if existing_user:
            raise DuplicateResourceException(
                f"User with email {user.email} already exists"
            )
        
        # Create document with password hash
        document = user.dict()
        document["password_hash"] = password_hash
        
        try:
            result = await self.collection.insert_one(document)
            
            # Cache the user
            await self._set_cache(f"user_id:{user.user_id}", user.json())
            await self._set_cache(f"email:{user.email}", user.json())
            
            return str(result.inserted_id)
        except Exception as e:
            raise DuplicateResourceException(f"Failed to create user: {str(e)}")
    
    async def get_password_hash(self, email: str) -> Optional[str]:
        """Get password hash for authentication"""
        document = await self.collection.find_one({"email": email})
        return document.get("password_hash") if document else None
    
    async def update_last_login(self, user_id: str) -> bool:
        """Update user's last login timestamp"""
        result = await self.update_one(
            {"user_id": user_id},
            {"last_login": datetime.utcnow()}
        )
        
        if result:
            # Invalidate cache
            await self._delete_from_cache(f"user_id:{user_id}")
        
        return result
    
    async def get_user_statistics(self, user_id: str) -> Dict[str, Any]:
        """Get user statistics (tests taken, submissions, etc.)"""
        pipeline = [
            {
                "$lookup": {
                    "from": "submissions",
                    "localField": "user_id",
                    "foreignField": "user_id",
                    "as": "submissions"
                }
            },
            {
                "$lookup": {
                    "from": "results",
                    "localField": "user_id", 
                    "foreignField": "user_id",
                    "as": "results"
                }
            },
            {
                "$match": {"user_id": user_id}
            },
            {
                "$project": {
                    "user_id": 1,
                    "name": 1,
                    "email": 1,
                    "total_submissions": {"$size": "$submissions"},
                    "total_tests": {"$size": "$results"},
                    "created_at": 1,
                    "last_login": 1
                }
            }
        ]
        
        result = await self.aggregate(pipeline)
        return result[0] if result else None