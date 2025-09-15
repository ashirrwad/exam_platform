from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any, TypeVar, Generic
from motor.motor_asyncio import AsyncIOMotorCollection
from pymongo import ASCENDING, DESCENDING
from bson import ObjectId

from app.core.exceptions import DatabaseException, ResourceNotFoundException
from app.core.logging import PerformanceLogger

T = TypeVar('T')

class BaseRepository(ABC, Generic[T]):
    """Abstract base repository with common CRUD operations"""
    
    def __init__(self, collection: AsyncIOMotorCollection):
        self.collection = collection
    
    @abstractmethod
    def _to_entity(self, document: Dict[str, Any]) -> T:
        """Convert MongoDB document to domain entity"""
        pass
    
    @abstractmethod
    def _to_document(self, entity: T) -> Dict[str, Any]:
        """Convert domain entity to MongoDB document"""
        pass
    
    async def create(self, entity: T) -> str:
        """Create a new entity"""
        try:
            with PerformanceLogger("repository_create", collection=self.collection.name):
                document = self._to_document(entity)
                result = await self.collection.insert_one(document)
                return str(result.inserted_id)
        except Exception as e:
            raise DatabaseException(f"Failed to create entity: {str(e)}")
    
    async def create_many(self, entities: List[T]) -> List[str]:
        """Create multiple entities"""
        try:
            with PerformanceLogger("repository_create_many", collection=self.collection.name, count=len(entities)):
                documents = [self._to_document(entity) for entity in entities]
                result = await self.collection.insert_many(documents)
                return [str(id) for id in result.inserted_ids]
        except Exception as e:
            raise DatabaseException(f"Failed to create entities: {str(e)}")
    
    async def find_by_id(self, entity_id: str) -> Optional[T]:
        """Find entity by ID"""
        try:
            with PerformanceLogger("repository_find_by_id", collection=self.collection.name):
                document = await self.collection.find_one({"_id": ObjectId(entity_id)})
                return self._to_entity(document) if document else None
        except Exception as e:
            raise DatabaseException(f"Failed to find entity by ID: {str(e)}")
    
    async def find_one(self, filter_dict: Dict[str, Any]) -> Optional[T]:
        """Find single entity by filter"""
        try:
            with PerformanceLogger("repository_find_one", collection=self.collection.name):
                document = await self.collection.find_one(filter_dict)
                return self._to_entity(document) if document else None
        except Exception as e:
            raise DatabaseException(f"Failed to find entity: {str(e)}")
    
    async def find_many(
        self, 
        filter_dict: Dict[str, Any] = None,
        sort_by: Optional[List[tuple]] = None,
        limit: Optional[int] = None,
        skip: Optional[int] = None
    ) -> List[T]:
        """Find multiple entities with optional sorting and pagination"""
        try:
            with PerformanceLogger("repository_find_many", collection=self.collection.name):
                cursor = self.collection.find(filter_dict or {})
                
                if sort_by:
                    cursor = cursor.sort(sort_by)
                if skip:
                    cursor = cursor.skip(skip)
                if limit:
                    cursor = cursor.limit(limit)
                
                documents = await cursor.to_list(length=None)
                return [self._to_entity(doc) for doc in documents]
        except Exception as e:
            raise DatabaseException(f"Failed to find entities: {str(e)}")
    
    async def update_one(self, filter_dict: Dict[str, Any], update_dict: Dict[str, Any]) -> bool:
        """Update single entity"""
        try:
            with PerformanceLogger("repository_update_one", collection=self.collection.name):
                result = await self.collection.update_one(filter_dict, {"$set": update_dict})
                return result.modified_count > 0
        except Exception as e:
            raise DatabaseException(f"Failed to update entity: {str(e)}")
    
    async def update_many(self, filter_dict: Dict[str, Any], update_dict: Dict[str, Any]) -> int:
        """Update multiple entities"""
        try:
            with PerformanceLogger("repository_update_many", collection=self.collection.name):
                result = await self.collection.update_many(filter_dict, {"$set": update_dict})
                return result.modified_count
        except Exception as e:
            raise DatabaseException(f"Failed to update entities: {str(e)}")
    
    async def delete_one(self, filter_dict: Dict[str, Any]) -> bool:
        """Delete single entity"""
        try:
            with PerformanceLogger("repository_delete_one", collection=self.collection.name):
                result = await self.collection.delete_one(filter_dict)
                return result.deleted_count > 0
        except Exception as e:
            raise DatabaseException(f"Failed to delete entity: {str(e)}")
    
    async def count(self, filter_dict: Dict[str, Any] = None) -> int:
        """Count entities matching filter"""
        try:
            with PerformanceLogger("repository_count", collection=self.collection.name):
                return await self.collection.count_documents(filter_dict or {})
        except Exception as e:
            raise DatabaseException(f"Failed to count entities: {str(e)}")
    
    async def aggregate(self, pipeline: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Execute aggregation pipeline"""
        try:
            with PerformanceLogger("repository_aggregate", collection=self.collection.name):
                cursor = self.collection.aggregate(pipeline)
                return await cursor.to_list(length=None)
        except Exception as e:
            raise DatabaseException(f"Failed to execute aggregation: {str(e)}")
    
    async def exists(self, filter_dict: Dict[str, Any]) -> bool:
        """Check if entity exists"""
        try:
            with PerformanceLogger("repository_exists", collection=self.collection.name):
                count = await self.collection.count_documents(filter_dict, limit=1)
                return count > 0
        except Exception as e:
            raise DatabaseException(f"Failed to check entity existence: {str(e)}")

class CachedRepository(BaseRepository[T]):
    """Repository with caching capabilities"""
    
    def __init__(self, collection: AsyncIOMotorCollection, cache_client=None):
        super().__init__(collection)
        self.cache_client = cache_client
        self.cache_ttl = 300  # 5 minutes default
    
    def _cache_key(self, key: str) -> str:
        """Generate cache key"""
        return f"{self.collection.name}:{key}"
    
    async def _get_from_cache(self, key: str) -> Optional[str]:
        """Get value from cache"""
        if not self.cache_client:
            return None
        try:
            return await self.cache_client.get(self._cache_key(key))
        except Exception:
            return None
    
    async def _set_cache(self, key: str, value: str, ttl: Optional[int] = None) -> None:
        """Set value in cache"""
        if not self.cache_client:
            return
        try:
            await self.cache_client.setex(
                self._cache_key(key), 
                ttl or self.cache_ttl, 
                value
            )
        except Exception:
            pass
    
    async def _delete_from_cache(self, key: str) -> None:
        """Delete value from cache"""
        if not self.cache_client:
            return
        try:
            await self.cache_client.delete(self._cache_key(key))
        except Exception:
            pass