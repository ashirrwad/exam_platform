from abc import ABC, abstractmethod
from typing import List, Dict, Any
from datetime import datetime, timedelta
import uuid
import random

from app.models import Test, Question, Subject, ExamType, TestStatus
from app.core.config import settings

class TestFactoryInterface(ABC):
    """Abstract factory for creating tests"""
    
    @abstractmethod
    def create_test(self, **kwargs) -> Test:
        pass
    
    @abstractmethod
    def create_questions(self, count: int, **kwargs) -> List[Question]:
        pass

class MockTestFactory(TestFactoryInterface):
    """Factory for creating mock tests"""
    
    def create_test(
        self,
        name: str = None,
        question_count: int = 200,
        duration_minutes: int = 180,
        start_delay_hours: int = 1,
        subjects: List[Subject] = None,
        **kwargs
    ) -> Test:
        """Create a mock test with specified parameters"""
        
        test_id = f"mock_{uuid.uuid4().hex[:12]}"
        name = name or f"Mock Test {datetime.now().strftime('%Y%m%d_%H%M')}"
        
        # Generate questions
        questions = self.create_questions(
            count=question_count,
            subjects=subjects or list(Subject)
        )
        
        # Set timing
        start_time = datetime.utcnow() + timedelta(hours=start_delay_hours)
        end_time = start_time + timedelta(minutes=duration_minutes)
        
        return Test(
            test_id=test_id,
            name=name,
            exam_type=ExamType.MOCK,
            questions=questions,
            duration_minutes=duration_minutes,
            total_questions=len(questions),
            status=TestStatus.UPCOMING,
            start_time=start_time,
            end_time=end_time
        )
    
    def create_questions(
        self,
        count: int,
        subjects: List[Subject] = None,
        difficulty_distribution: Dict[str, float] = None,
        **kwargs
    ) -> List[Question]:
        """Create questions with balanced subject distribution"""
        
        subjects = subjects or list(Subject)
        difficulty_distribution = difficulty_distribution or {
            "easy": 0.3,
            "medium": 0.5,
            "hard": 0.2
        }
        
        questions = []
        questions_per_subject = max(1, count // len(subjects))
        
        for i, subject in enumerate(subjects):
            # Calculate questions for this subject
            if i == len(subjects) - 1:  # Last subject gets remaining questions
                subject_questions = count - len(questions)
            else:
                subject_questions = min(questions_per_subject, count - len(questions))
            
            for j in range(subject_questions):
                # Determine difficulty
                rand = random.random()
                if rand < difficulty_distribution["easy"]:
                    marks_correct, marks_incorrect = 3, 0
                elif rand < difficulty_distribution["easy"] + difficulty_distribution["medium"]:
                    marks_correct, marks_incorrect = 5, -1
                else:
                    marks_correct, marks_incorrect = 7, -2
                
                question = Question(
                    question_id=f"q_{uuid.uuid4().hex[:8]}",
                    subject=subject,
                    correct_answer=random.choice(["A", "B", "C", "D"]),
                    options=["A", "B", "C", "D"],
                    marks_correct=marks_correct,
                    marks_incorrect=marks_incorrect
                )
                questions.append(question)
        
        # Shuffle questions for randomness
        random.shuffle(questions)
        return questions[:count]

class RealTestFactory(TestFactoryInterface):
    """Factory for creating real exam tests"""
    
    def create_test(
        self,
        name: str,
        exam_pattern: str = "CAT",
        year: int = None,
        question_count: int = 200,
        duration_minutes: int = 180,
        **kwargs
    ) -> Test:
        """Create a real exam test"""
        
        year = year or datetime.now().year
        test_id = f"real_{exam_pattern.lower()}_{year}_{uuid.uuid4().hex[:8]}"
        
        # Create questions based on exam pattern
        questions = self.create_questions(
            count=question_count,
            exam_pattern=exam_pattern
        )
        
        return Test(
            test_id=test_id,
            name=f"{exam_pattern} {year} - {name}",
            exam_type=ExamType.REAL,
            questions=questions,
            duration_minutes=duration_minutes,
            total_questions=len(questions),
            status=TestStatus.UPCOMING,
            start_time=datetime.utcnow(),
            end_time=datetime.utcnow() + timedelta(minutes=duration_minutes)
        )
    
    def create_questions(
        self,
        count: int,
        exam_pattern: str = "CAT",
        **kwargs
    ) -> List[Question]:
        """Create questions based on real exam patterns"""
        
        # Define subject distribution for different exams
        subject_distributions = {
            "CAT": {
                Subject.QUANTITATIVE_APTITUDE: 0.34,
                Subject.VERBAL_ABILITY: 0.33,
                Subject.DATA_INTERPRETATION: 0.33
            },
            "JEE": {
                Subject.PHYSICS: 0.33,
                Subject.CHEMISTRY: 0.33,
                Subject.MATH_ADVANCED: 0.34
            },
            "NEET": {
                Subject.PHYSICS: 0.25,
                Subject.CHEMISTRY: 0.25,
                Subject.BIOLOGY: 0.50
            }
        }
        
        distribution = subject_distributions.get(exam_pattern, {
            Subject.LOGICAL_REASONING: 0.5,
            Subject.QUANTITATIVE_APTITUDE: 0.5
        })
        
        questions = []
        
        for subject, percentage in distribution.items():
            subject_count = int(count * percentage)
            
            for _ in range(subject_count):
                question = Question(
                    question_id=f"q_{uuid.uuid4().hex[:8]}",
                    subject=subject,
                    correct_answer=random.choice(["A", "B", "C", "D"]),
                    options=["A", "B", "C", "D"],
                    marks_correct=5,
                    marks_incorrect=-1
                )
                questions.append(question)
        
        # Fill remaining questions if any
        remaining = count - len(questions)
        if remaining > 0:
            subjects = list(distribution.keys())
            for _ in range(remaining):
                question = Question(
                    question_id=f"q_{uuid.uuid4().hex[:8]}",
                    subject=random.choice(subjects),
                    correct_answer=random.choice(["A", "B", "C", "D"]),
                    options=["A", "B", "C", "D"],
                    marks_correct=5,
                    marks_incorrect=-1
                )
                questions.append(question)
        
        random.shuffle(questions)
        return questions[:count]

class AdaptiveTestFactory(TestFactoryInterface):
    """Factory for creating adaptive difficulty tests"""
    
    def create_test(
        self,
        name: str,
        target_user_level: str = "intermediate",
        question_count: int = 100,
        **kwargs
    ) -> Test:
        """Create an adaptive test based on user level"""
        
        test_id = f"adaptive_{uuid.uuid4().hex[:12]}"
        
        questions = self.create_questions(
            count=question_count,
            target_level=target_user_level
        )
        
        return Test(
            test_id=test_id,
            name=f"Adaptive {name}",
            exam_type=ExamType.MOCK,
            questions=questions,
            duration_minutes=120,  # Shorter for adaptive tests
            total_questions=len(questions),
            status=TestStatus.UPCOMING,
            start_time=datetime.utcnow() + timedelta(hours=1),
            end_time=datetime.utcnow() + timedelta(hours=3)
        )
    
    def create_questions(
        self,
        count: int,
        target_level: str = "intermediate",
        **kwargs
    ) -> List[Question]:
        """Create questions with adaptive difficulty"""
        
        # Define difficulty distributions by level
        difficulty_configs = {
            "beginner": {"easy": 0.6, "medium": 0.3, "hard": 0.1},
            "intermediate": {"easy": 0.2, "medium": 0.6, "hard": 0.2},
            "advanced": {"easy": 0.1, "medium": 0.3, "hard": 0.6}
        }
        
        config = difficulty_configs.get(target_level, difficulty_configs["intermediate"])
        
        questions = []
        subjects = list(Subject)
        
        for i in range(count):
            # Select difficulty based on distribution
            rand = random.random()
            if rand < config["easy"]:
                marks_correct, marks_incorrect = 3, 0
            elif rand < config["easy"] + config["medium"]:
                marks_correct, marks_incorrect = 5, -1
            else:
                marks_correct, marks_incorrect = 8, -2
            
            question = Question(
                question_id=f"q_{uuid.uuid4().hex[:8]}",
                subject=random.choice(subjects),
                correct_answer=random.choice(["A", "B", "C", "D"]),
                options=["A", "B", "C", "D"],
                marks_correct=marks_correct,
                marks_incorrect=marks_incorrect
            )
            questions.append(question)
        
        return questions

class TestFactoryManager:
    """Manager for different test factories"""
    
    def __init__(self):
        self._factories = {
            "mock": MockTestFactory(),
            "real": RealTestFactory(),
            "adaptive": AdaptiveTestFactory()
        }
    
    def get_factory(self, test_type: str) -> TestFactoryInterface:
        """Get factory by type"""
        factory = self._factories.get(test_type.lower())
        if not factory:
            raise ValueError(f"Unknown test type: {test_type}")
        return factory
    
    def create_test(self, test_type: str, **kwargs) -> Test:
        """Create test using appropriate factory"""
        factory = self.get_factory(test_type)
        return factory.create_test(**kwargs)
    
    def register_factory(self, test_type: str, factory: TestFactoryInterface):
        """Register new factory type"""
        self._factories[test_type.lower()] = factory

# Global factory manager instance
test_factory_manager = TestFactoryManager()