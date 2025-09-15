import uuid
import random
from datetime import datetime, timedelta
from typing import List

from app.models import Test, Question, Subject, ExamType, TestStatus, User

def generate_sample_questions(count: int = 200) -> List[Question]:
    """Generate sample questions for testing"""
    subjects = list(Subject)
    questions = []
    
    for i in range(count):
        subject = random.choice(subjects)
        question = Question(
            question_id=f"q_{uuid.uuid4().hex[:8]}",
            subject=subject,
            correct_answer="A",  # Simplified for demo
            options=["A", "B", "C", "D"],
            marks_correct=5,
            marks_incorrect=-1
        )
        questions.append(question)
    
    return questions

def generate_sample_test(
    name: str = "CAT 2024 Mock Test 1",
    exam_type: ExamType = ExamType.MOCK,
    question_count: int = 200
) -> Test:
    """Generate a sample test"""
    
    questions = generate_sample_questions(question_count)
    start_time = datetime.utcnow() + timedelta(hours=1)
    end_time = start_time + timedelta(hours=3)
    
    test = Test(
        test_id=f"test_{uuid.uuid4().hex[:12]}",
        name=name,
        exam_type=exam_type,
        questions=questions,
        total_questions=len(questions),
        start_time=start_time,
        end_time=end_time,
        status=TestStatus.UPCOMING
    )
    
    return test

def generate_sample_users(count: int = 10) -> List[User]:
    """Generate sample users for testing"""
    users = []
    
    for i in range(count):
        user = User(
            user_id=f"user_{uuid.uuid4().hex[:12]}",
            email=f"user{i+1}@example.com",
            name=f"Test User {i+1}"
        )
        users.append(user)
    
    return users

async def populate_sample_data(db):
    """Populate database with sample data for testing"""
    
    # Generate users
    users = generate_sample_users(2)
    user_dicts = []
    for user in users:
        user_dict = user.dict()
        user_dict["password_hash"] = "$2b$12$dummy_hash_for_testing"  # Dummy hash
        user_dicts.append(user_dict)
    
    await db.users.insert_many(user_dicts)
    
    # Generate tests
    mock_test = generate_sample_test("CAT 2024 Mock Test 1", ExamType.MOCK, 5)
    real_test = generate_sample_test("CAT 2024 Real Exam", ExamType.REAL, 5)
    real_test.status = TestStatus.COMPLETED
    
    await db.tests.insert_many([mock_test.dict(), real_test.dict()])
    
    print(f"Sample data populated: {len(users)} users, 2 tests")
    return {
        "users": len(users),
        "tests": 2,
        "mock_test_id": mock_test.test_id,
        "real_test_id": real_test.test_id
    }