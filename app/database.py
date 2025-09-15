import motor.motor_asyncio
from pymongo import IndexModel, ASCENDING, DESCENDING
import os

MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
DATABASE_NAME = "exam_platform"

client = None
database = None

async def connect_to_mongo():
    global client, database
    client = motor.motor_asyncio.AsyncIOMotorClient(MONGODB_URL)
    database = client[DATABASE_NAME]
    
    await create_indexes()
    print(f"Connected to MongoDB at {MONGODB_URL}")

async def close_mongo_connection():
    global client
    if client:
        client.close()
        print("Disconnected from MongoDB")

async def get_database():
    return database

async def create_indexes():
    """Create optimized indexes for performance"""
    
    # Submissions collection indexes
    submissions_indexes = [
        IndexModel([("test_id", ASCENDING), ("user_id", ASCENDING)]),
        IndexModel([("test_id", ASCENDING), ("question_id", ASCENDING)]),
        IndexModel([("user_id", ASCENDING), ("submitted_at", DESCENDING)]),
        IndexModel([("test_id", ASCENDING), ("user_id", ASCENDING), ("question_id", ASCENDING)], unique=True),
    ]
    await database.submissions.create_indexes(submissions_indexes)
    
    # Results collection indexes
    results_indexes = [
        IndexModel([("test_id", ASCENDING), ("overall_rank", ASCENDING)]),
        IndexModel([("test_id", ASCENDING), ("overall_score", DESCENDING)]),
        IndexModel([("test_id", ASCENDING), ("user_id", ASCENDING)], unique=True),
        IndexModel([("test_id", ASCENDING), ("overall_percentile", DESCENDING)]),
    ]
    await database.results.create_indexes(results_indexes)
    
    # Users collection indexes
    users_indexes = [
        IndexModel([("user_id", ASCENDING)], unique=True),
        IndexModel([("email", ASCENDING)], unique=True),
    ]
    await database.users.create_indexes(users_indexes)
    
    # Tests collection indexes
    tests_indexes = [
        IndexModel([("test_id", ASCENDING)], unique=True),
        IndexModel([("status", ASCENDING)]),
        IndexModel([("exam_type", ASCENDING)]),
    ]
    await database.tests.create_indexes(tests_indexes)