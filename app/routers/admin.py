from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any, List
import uuid

from app.models import User, Test, TestStatus
from app.routers.auth import get_current_user
from app.factories.test_factory import test_factory_manager
from app.factories.user_factory import user_factory_manager
from app.utils.sample_data import populate_sample_data
from app.utils.serializers import prepare_api_response
from app.database import get_database

router = APIRouter()

@router.post("/create-sample-data")
async def create_sample_data(current_user: User = Depends(get_current_user)):
    """Create sample data for testing (tests, users, etc.)"""
    db = await get_database()
    
    try:
        result = await populate_sample_data(db)
        return {
            "message": "Sample data created successfully",
            "data": result
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create sample data: {str(e)}"
        )

@router.post("/create-test")
async def create_test(
    test_data: Dict[str, Any],
    current_user: User = Depends(get_current_user)
):
    """Create a new test manually"""
    db = await get_database()
    
    try:
        # Create test using factory
        test = test_factory_manager.create_test(**test_data)
        
        # Save to database
        await db.tests.insert_one(test.dict())
        
        return {
            "message": "Test created successfully",
            "test_id": test.test_id,
            "test": test.dict()
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create test: {str(e)}"
        )

@router.post("/start-test/{test_id}")
async def start_test(
    test_id: str,
    current_user: User = Depends(get_current_user)
):
    """Start a test (change status to ACTIVE)"""
    db = await get_database()
    
    result = await db.tests.update_one(
        {"test_id": test_id},
        {"$set": {"status": TestStatus.ACTIVE}}
    )
    
    if result.modified_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test not found"
        )
    
    return {"message": f"Test {test_id} started successfully"}

@router.get("/tests")
async def list_tests(current_user: User = Depends(get_current_user)):
    """List all tests"""
    db = await get_database()
    
    tests = await db.tests.find({}).to_list(length=None)
    
    # Use utility function to handle ObjectId serialization
    cleaned_tests = prepare_api_response(tests)
    
    return {
        "tests": cleaned_tests,
        "count": len(cleaned_tests)
    }

@router.get("/test/{test_id}")
async def get_test_details(
    test_id: str,
    current_user: User = Depends(get_current_user)
):
    """Get detailed test information"""
    db = await get_database()
    
    test = await db.tests.find_one({"test_id": test_id})
    
    if not test:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test not found"
        )
    
    # Use utility function to handle ObjectId serialization
    cleaned_test = prepare_api_response(test)
    
    return cleaned_test