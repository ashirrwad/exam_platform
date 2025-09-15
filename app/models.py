from pydantic import BaseModel, Field
from typing import Optional, List, Dict
from datetime import datetime
from enum import Enum

class ExamType(str, Enum):
    REAL = "real"
    MOCK = "mock"

class TestStatus(str, Enum):
    UPCOMING = "upcoming"
    ACTIVE = "active"
    COMPLETED = "completed"

class Subject(str, Enum):
    MATH_BASIC = "math_basic"
    MATH_ADVANCED = "math_advanced" 
    ENGLISH_GRAMMAR = "english_grammar"
    ENGLISH_COMPREHENSION = "english_comprehension"
    LOGICAL_REASONING = "logical_reasoning"
    DATA_INTERPRETATION = "data_interpretation"
    QUANTITATIVE_APTITUDE = "quantitative_aptitude"
    VERBAL_ABILITY = "verbal_ability"
    GENERAL_KNOWLEDGE = "general_knowledge"
    CURRENT_AFFAIRS = "current_affairs"
    COMPUTER_SCIENCE = "computer_science"
    PHYSICS = "physics"
    CHEMISTRY = "chemistry"
    BIOLOGY = "biology"
    HISTORY = "history"
    GEOGRAPHY = "geography"
    ECONOMICS = "economics"
    POLITICAL_SCIENCE = "political_science"
    PSYCHOLOGY = "psychology"

# User Models
class User(BaseModel):
    user_id: str = Field(..., description="Unique user identifier")
    email: str
    name: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

class UserCreate(BaseModel):
    email: str
    name: str
    password: str

class UserLogin(BaseModel):
    email: str
    password: str

# Test Models
class Question(BaseModel):
    question_id: str
    subject: Subject
    correct_answer: str
    options: List[str]
    marks_correct: int = 5
    marks_incorrect: int = -1

class Test(BaseModel):
    test_id: str = Field(..., description="Unique test identifier")
    name: str
    exam_type: ExamType
    questions: List[Question]
    duration_minutes: int = 180
    total_questions: int
    status: TestStatus = TestStatus.UPCOMING
    start_time: datetime
    end_time: datetime
    created_at: datetime = Field(default_factory=datetime.utcnow)

# Submission Models
class SubmissionCreate(BaseModel):
    question_id: str
    selected_answer: str

class Submission(BaseModel):
    submission_id: str = Field(..., description="Unique submission identifier")
    test_id: str
    user_id: str
    question_id: str
    selected_answer: str
    is_correct: bool
    marks_earned: int
    subject: Subject
    submitted_at: datetime = Field(default_factory=datetime.utcnow)

# Result Models
class SubjectScore(BaseModel):
    subject: Subject
    total_questions: int
    correct_answers: int
    total_marks: int
    accuracy: float

class Result(BaseModel):
    result_id: str = Field(..., description="Unique result identifier")
    test_id: str
    user_id: str
    overall_score: int
    total_possible_score: int
    accuracy: float
    overall_rank: int
    overall_percentile: float
    subject_scores: List[SubjectScore]
    subject_percentiles: Dict[str, float]
    calculated_at: datetime = Field(default_factory=datetime.utcnow)

# Prediction Models
class PredictionResult(BaseModel):
    user_id: str
    mock_test_id: str
    mock_score: int
    predicted_rank: int
    predicted_percentile: float
    predicted_subject_percentiles: Dict[str, float]
    confidence_score: float
    created_at: datetime = Field(default_factory=datetime.utcnow)

# Response Models
class SubmissionResponse(BaseModel):
    success: bool
    message: str
    submission_id: Optional[str] = None

class ResultResponse(BaseModel):
    test_id: str
    user_results: List[Result]
    total_participants: int

class LeaderboardEntry(BaseModel):
    user_id: str
    name: str
    overall_score: int
    overall_rank: int
    overall_percentile: float

class LeaderboardResponse(BaseModel):
    test_id: str
    entries: List[LeaderboardEntry]
    total_participants: int
    generated_at: datetime = Field(default_factory=datetime.utcnow)