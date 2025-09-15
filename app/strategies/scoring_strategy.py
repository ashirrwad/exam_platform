from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from datetime import datetime
import statistics
import math

from app.models import Submission, Question, Subject

class ScoringStrategyInterface(ABC):
    """Abstract strategy for scoring algorithms"""
    
    @abstractmethod
    def calculate_score(self, submissions: List[Submission], questions: List[Question]) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    def calculate_percentile(self, score: int, all_scores: List[int]) -> float:
        pass

class StandardScoringStrategy(ScoringStrategyInterface):
    """Standard scoring: +5 correct, -1 incorrect, 0 unanswered"""
    
    def calculate_score(self, submissions: List[Submission], questions: List[Question]) -> Dict[str, Any]:
        """Calculate score using standard algorithm"""
        
        total_score = sum(submission.marks_earned for submission in submissions)
        total_questions = len(questions)
        answered_questions = len(submissions)
        correct_answers = sum(1 for sub in submissions if sub.is_correct)
        
        # Subject-wise breakdown
        subject_scores = {}
        for submission in submissions:
            subject = submission.subject
            if subject not in subject_scores:
                subject_scores[subject] = {
                    "total_questions": 0,
                    "answered": 0,
                    "correct": 0,
                    "score": 0
                }
            
            subject_scores[subject]["answered"] += 1
            subject_scores[subject]["score"] += submission.marks_earned
            if submission.is_correct:
                subject_scores[subject]["correct"] += 1
        
        # Count total questions per subject
        for question in questions:
            subject = question.subject
            if subject not in subject_scores:
                subject_scores[subject] = {
                    "total_questions": 0,
                    "answered": 0,
                    "correct": 0,
                    "score": 0
                }
            subject_scores[subject]["total_questions"] += 1
        
        # Calculate accuracy
        accuracy = (correct_answers / answered_questions * 100) if answered_questions > 0 else 0
        
        # Calculate maximum possible score
        max_possible_score = sum(q.marks_correct for q in questions)
        
        return {
            "total_score": total_score,
            "max_possible_score": max_possible_score,
            "accuracy": round(accuracy, 2),
            "total_questions": total_questions,
            "answered_questions": answered_questions,
            "correct_answers": correct_answers,
            "unanswered_questions": total_questions - answered_questions,
            "subject_scores": subject_scores,
            "score_percentage": round((total_score / max_possible_score * 100), 2) if max_possible_score > 0 else 0
        }
    
    def calculate_percentile(self, score: int, all_scores: List[int]) -> float:
        """Calculate percentile using standard method"""
        if not all_scores:
            return 0.0
        
        scores_below = sum(1 for s in all_scores if s < score)
        return round((scores_below / len(all_scores)) * 100, 2)

class WeightedScoringStrategy(ScoringStrategyInterface):
    """Weighted scoring based on question difficulty and subject importance"""
    
    def __init__(self, subject_weights: Dict[Subject, float] = None):
        self.subject_weights = subject_weights or self._default_weights()
    
    def _default_weights(self) -> Dict[Subject, float]:
        """Default subject weights for competitive exams"""
        return {
            Subject.QUANTITATIVE_APTITUDE: 1.2,
            Subject.VERBAL_ABILITY: 1.1,
            Subject.LOGICAL_REASONING: 1.1,
            Subject.DATA_INTERPRETATION: 1.2,
            Subject.MATH_ADVANCED: 1.3,
            Subject.ENGLISH_COMPREHENSION: 1.0,
            # Add more subjects with appropriate weights
        }
    
    def calculate_score(self, submissions: List[Submission], questions: List[Question]) -> Dict[str, Any]:
        """Calculate weighted score"""
        
        # Create question lookup
        question_map = {q.question_id: q for q in questions}
        
        total_weighted_score = 0
        total_questions = len(questions)
        answered_questions = len(submissions)
        correct_answers = 0
        
        subject_scores = {}
        
        for submission in submissions:
            question = question_map.get(submission.question_id)
            if not question:
                continue
            
            subject = submission.subject
            weight = self.subject_weights.get(subject, 1.0)
            
            # Apply weight to the score
            weighted_score = submission.marks_earned * weight
            total_weighted_score += weighted_score
            
            if submission.is_correct:
                correct_answers += 1
            
            # Subject-wise tracking
            if subject not in subject_scores:
                subject_scores[subject] = {
                    "total_questions": 0,
                    "answered": 0,
                    "correct": 0,
                    "raw_score": 0,
                    "weighted_score": 0,
                    "weight": weight
                }
            
            subject_scores[subject]["answered"] += 1
            subject_scores[subject]["raw_score"] += submission.marks_earned
            subject_scores[subject]["weighted_score"] += weighted_score
            if submission.is_correct:
                subject_scores[subject]["correct"] += 1
        
        # Count total questions per subject
        for question in questions:
            subject = question.subject
            if subject not in subject_scores:
                weight = self.subject_weights.get(subject, 1.0)
                subject_scores[subject] = {
                    "total_questions": 0,
                    "answered": 0,
                    "correct": 0,
                    "raw_score": 0,
                    "weighted_score": 0,
                    "weight": weight
                }
            subject_scores[subject]["total_questions"] += 1
        
        # Calculate maximum possible weighted score
        max_weighted_score = sum(
            q.marks_correct * self.subject_weights.get(q.subject, 1.0) 
            for q in questions
        )
        
        accuracy = (correct_answers / answered_questions * 100) if answered_questions > 0 else 0
        
        return {
            "total_score": round(total_weighted_score, 2),
            "max_possible_score": round(max_weighted_score, 2),
            "accuracy": round(accuracy, 2),
            "total_questions": total_questions,
            "answered_questions": answered_questions,
            "correct_answers": correct_answers,
            "unanswered_questions": total_questions - answered_questions,
            "subject_scores": subject_scores,
            "score_percentage": round((total_weighted_score / max_weighted_score * 100), 2) if max_weighted_score > 0 else 0,
            "scoring_type": "weighted"
        }
    
    def calculate_percentile(self, score: int, all_scores: List[int]) -> float:
        """Calculate percentile with weighted scoring consideration"""
        return StandardScoringStrategy().calculate_percentile(score, all_scores)

class AdaptiveScoringStrategy(ScoringStrategyInterface):
    """Adaptive scoring that adjusts based on question difficulty and user performance"""
    
    def __init__(self, difficulty_bonus: Dict[str, float] = None):
        self.difficulty_bonus = difficulty_bonus or {
            "easy": 1.0,
            "medium": 1.2,
            "hard": 1.5
        }
    
    def _get_question_difficulty(self, question: Question) -> str:
        """Determine question difficulty based on marks"""
        if question.marks_correct <= 3:
            return "easy"
        elif question.marks_correct <= 5:
            return "medium"
        else:
            return "hard"
    
    def calculate_score(self, submissions: List[Submission], questions: List[Question]) -> Dict[str, Any]:
        """Calculate adaptive score with difficulty bonuses"""
        
        question_map = {q.question_id: q for q in questions}
        
        total_adaptive_score = 0
        total_questions = len(questions)
        answered_questions = len(submissions)
        correct_answers = 0
        
        subject_scores = {}
        difficulty_breakdown = {"easy": 0, "medium": 0, "hard": 0}
        
        for submission in submissions:
            question = question_map.get(submission.question_id)
            if not question:
                continue
            
            difficulty = self._get_question_difficulty(question)
            bonus_multiplier = self.difficulty_bonus[difficulty]
            
            # Apply adaptive scoring
            if submission.is_correct:
                adaptive_score = submission.marks_earned * bonus_multiplier
                correct_answers += 1
                difficulty_breakdown[difficulty] += 1
            else:
                adaptive_score = submission.marks_earned  # No bonus for incorrect answers
            
            total_adaptive_score += adaptive_score
            
            # Subject-wise tracking
            subject = submission.subject
            if subject not in subject_scores:
                subject_scores[subject] = {
                    "total_questions": 0,
                    "answered": 0,
                    "correct": 0,
                    "raw_score": 0,
                    "adaptive_score": 0,
                    "difficulty_breakdown": {"easy": 0, "medium": 0, "hard": 0}
                }
            
            subject_scores[subject]["answered"] += 1
            subject_scores[subject]["raw_score"] += submission.marks_earned
            subject_scores[subject]["adaptive_score"] += adaptive_score
            subject_scores[subject]["difficulty_breakdown"][difficulty] += 1
            if submission.is_correct:
                subject_scores[subject]["correct"] += 1
        
        # Count total questions per subject
        for question in questions:
            subject = question.subject
            if subject not in subject_scores:
                subject_scores[subject] = {
                    "total_questions": 0,
                    "answered": 0,
                    "correct": 0,
                    "raw_score": 0,
                    "adaptive_score": 0,
                    "difficulty_breakdown": {"easy": 0, "medium": 0, "hard": 0}
                }
            subject_scores[subject]["total_questions"] += 1
        
        # Calculate performance bonus based on consistency
        consistency_bonus = self._calculate_consistency_bonus(submissions, question_map)
        final_score = total_adaptive_score + consistency_bonus
        
        accuracy = (correct_answers / answered_questions * 100) if answered_questions > 0 else 0
        
        return {
            "total_score": round(final_score, 2),
            "base_adaptive_score": round(total_adaptive_score, 2),
            "consistency_bonus": round(consistency_bonus, 2),
            "accuracy": round(accuracy, 2),
            "total_questions": total_questions,
            "answered_questions": answered_questions,
            "correct_answers": correct_answers,
            "unanswered_questions": total_questions - answered_questions,
            "subject_scores": subject_scores,
            "difficulty_breakdown": difficulty_breakdown,
            "scoring_type": "adaptive"
        }
    
    def _calculate_consistency_bonus(self, submissions: List[Submission], question_map: Dict) -> float:
        """Calculate bonus for consistent performance across subjects"""
        subject_accuracies = {}
        
        for submission in submissions:
            subject = submission.subject
            if subject not in subject_accuracies:
                subject_accuracies[subject] = {"correct": 0, "total": 0}
            
            subject_accuracies[subject]["total"] += 1
            if submission.is_correct:
                subject_accuracies[subject]["correct"] += 1
        
        # Calculate accuracy per subject
        accuracies = []
        for subject_data in subject_accuracies.values():
            if subject_data["total"] > 0:
                accuracy = subject_data["correct"] / subject_data["total"]
                accuracies.append(accuracy)
        
        if len(accuracies) < 2:
            return 0.0
        
        # Bonus based on consistency (lower standard deviation = higher bonus)
        std_dev = statistics.stdev(accuracies)
        max_bonus = 10.0  # Maximum consistency bonus
        bonus = max(0, max_bonus * (1 - std_dev))
        
        return bonus
    
    def calculate_percentile(self, score: int, all_scores: List[int]) -> float:
        """Calculate percentile for adaptive scoring"""
        return StandardScoringStrategy().calculate_percentile(score, all_scores)

class TimeBonusScoringStrategy(ScoringStrategyInterface):
    """Scoring strategy that gives bonus for quick correct answers"""
    
    def __init__(self, time_bonus_enabled: bool = True, max_time_bonus: float = 2.0):
        self.time_bonus_enabled = time_bonus_enabled
        self.max_time_bonus = max_time_bonus
    
    def calculate_score(self, submissions: List[Submission], questions: List[Question]) -> Dict[str, Any]:
        """Calculate score with time bonus for quick correct answers"""
        
        # First get standard scoring as base
        standard_strategy = StandardScoringStrategy()
        base_result = standard_strategy.calculate_score(submissions, questions)
        
        if not self.time_bonus_enabled:
            return base_result
        
        # Calculate time bonuses
        total_time_bonus = 0
        
        for submission in submissions:
            if submission.is_correct and hasattr(submission, 'time_taken_seconds'):
                time_bonus = self._calculate_time_bonus(submission.time_taken_seconds)
                total_time_bonus += time_bonus
        
        # Add time bonus to total score
        final_score = base_result["total_score"] + total_time_bonus
        
        return {
            **base_result,
            "total_score": round(final_score, 2),
            "base_score": base_result["total_score"],
            "time_bonus": round(total_time_bonus, 2),
            "scoring_type": "time_bonus"
        }
    
    def _calculate_time_bonus(self, time_taken_seconds: int) -> float:
        """Calculate time bonus based on speed"""
        # Assume average time per question is 90 seconds
        avg_time = 90
        
        if time_taken_seconds >= avg_time:
            return 0.0
        
        # Linear bonus: faster = higher bonus
        time_ratio = time_taken_seconds / avg_time
        bonus = self.max_time_bonus * (1 - time_ratio)
        
        return max(0, bonus)
    
    def calculate_percentile(self, score: int, all_scores: List[int]) -> float:
        """Calculate percentile for time bonus scoring"""
        return StandardScoringStrategy().calculate_percentile(score, all_scores)

class ScoringStrategyManager:
    """Manager for different scoring strategies"""
    
    def __init__(self):
        self._strategies = {
            "standard": StandardScoringStrategy(),
            "weighted": WeightedScoringStrategy(),
            "adaptive": AdaptiveScoringStrategy(),
            "time_bonus": TimeBonusScoringStrategy()
        }
    
    def get_strategy(self, strategy_name: str) -> ScoringStrategyInterface:
        """Get scoring strategy by name"""
        strategy = self._strategies.get(strategy_name.lower())
        if not strategy:
            raise ValueError(f"Unknown scoring strategy: {strategy_name}")
        return strategy
    
    def calculate_score(
        self, 
        strategy_name: str, 
        submissions: List[Submission], 
        questions: List[Question]
    ) -> Dict[str, Any]:
        """Calculate score using specified strategy"""
        strategy = self.get_strategy(strategy_name)
        return strategy.calculate_score(submissions, questions)
    
    def register_strategy(self, name: str, strategy: ScoringStrategyInterface):
        """Register new scoring strategy"""
        self._strategies[name.lower()] = strategy
    
    def get_available_strategies(self) -> List[str]:
        """Get list of available strategy names"""
        return list(self._strategies.keys())

# Global strategy manager instance
scoring_strategy_manager = ScoringStrategyManager()