from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple
import statistics
import math
import numpy as np
from datetime import datetime, timedelta

from app.models import PredictionResult, Subject

class PredictionStrategyInterface(ABC):
    """Abstract strategy for prediction algorithms"""
    
    @abstractmethod
    def predict_performance(
        self, 
        mock_score: int,
        mock_subject_scores: Dict[str, int],
        reference_distribution: Dict[str, Any],
        reference_subject_distributions: Dict[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    def calculate_confidence(self, **kwargs) -> float:
        pass

class PercentileBasedPredictionStrategy(PredictionStrategyInterface):
    """Prediction based on percentile mapping from mock to real exam"""
    
    def predict_performance(
        self,
        mock_score: int,
        mock_subject_scores: Dict[str, int],
        reference_distribution: Dict[str, Any],
        reference_subject_distributions: Dict[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Predict using percentile-based mapping"""
        
        # Calculate mock test percentile
        mock_percentile = self._calculate_mock_percentile(mock_score)
        
        # Map to real exam score using percentile
        predicted_rank = self._percentile_to_rank(
            mock_percentile, 
            reference_distribution["total_participants"]
        )
        
        predicted_percentile = mock_percentile  # Direct mapping assumption
        
        # Predict subject-wise percentiles
        predicted_subject_percentiles = {}
        for subject, score in mock_subject_scores.items():
            if subject in reference_subject_distributions:
                subject_percentile = self._map_subject_score_to_percentile(
                    score, reference_subject_distributions[subject]
                )
                predicted_subject_percentiles[subject] = subject_percentile
        
        confidence = self.calculate_confidence(
            mock_score=mock_score,
            reference_distribution=reference_distribution,
            mock_subject_scores=mock_subject_scores
        )
        
        return {
            "predicted_rank": predicted_rank,
            "predicted_percentile": predicted_percentile,
            "predicted_subject_percentiles": predicted_subject_percentiles,
            "confidence_score": confidence,
            "prediction_method": "percentile_based"
        }
    
    def _calculate_mock_percentile(self, mock_score: int) -> float:
        """Calculate percentile in mock test"""
        # This would need actual mock test data
        # For now, using a simplified approach
        return min(99.99, max(0.01, (mock_score / 1000) * 100))
    
    def _percentile_to_rank(self, percentile: float, total_participants: int) -> int:
        """Convert percentile to rank"""
        rank = int(total_participants * (100 - percentile) / 100)
        return max(1, rank)
    
    def _map_subject_score_to_percentile(
        self, 
        score: int, 
        subject_distribution: Dict[str, Any]
    ) -> float:
        """Map subject score to percentile"""
        scores = subject_distribution.get("scores", [])
        if not scores:
            return 50.0
        
        scores_below = sum(1 for s in scores if s < score)
        return (scores_below / len(scores)) * 100
    
    def calculate_confidence(self, **kwargs) -> float:
        """Calculate confidence for percentile-based prediction"""
        mock_score = kwargs.get("mock_score", 0)
        reference_distribution = kwargs.get("reference_distribution", {})
        
        # Base confidence factors
        data_quality = min(1.0, reference_distribution.get("total_participants", 0) / 100000)
        score_range_factor = 0.8  # Assume good score range coverage
        
        # Score position factor
        mean_score = reference_distribution.get("mean", 500)
        std_dev = reference_distribution.get("std_dev", 100)
        
        if std_dev > 0:
            z_score = abs((mock_score - mean_score) / std_dev)
            score_confidence = max(0.3, 1.0 - (z_score / 3.0))
        else:
            score_confidence = 0.7
        
        confidence = (data_quality * 0.4 + score_range_factor * 0.3 + score_confidence * 0.3)
        return round(min(1.0, confidence), 3)

class RegressionBasedPredictionStrategy(PredictionStrategyInterface):
    """Prediction using linear regression from mock to real scores"""
    
    def __init__(self, historical_data: List[Tuple[int, int]] = None):
        """Initialize with historical mock-to-real score mappings"""
        self.historical_data = historical_data or self._generate_sample_data()
        self.slope, self.intercept = self._calculate_regression_coefficients()
    
    def _generate_sample_data(self) -> List[Tuple[int, int]]:
        """Generate sample historical data for regression"""
        # Sample data: (mock_score, real_score) pairs
        return [
            (400, 420), (450, 465), (500, 510), (550, 545), (600, 580),
            (650, 625), (700, 675), (750, 720), (800, 765), (850, 810),
            (900, 855), (950, 900), (1000, 945)
        ]
    
    def _calculate_regression_coefficients(self) -> Tuple[float, float]:
        """Calculate linear regression coefficients"""
        if len(self.historical_data) < 2:
            return 1.0, 0.0  # Default to 1:1 mapping
        
        x_vals = [point[0] for point in self.historical_data]
        y_vals = [point[1] for point in self.historical_data]
        
        n = len(self.historical_data)
        x_mean = statistics.mean(x_vals)
        y_mean = statistics.mean(y_vals)
        
        numerator = sum((x - x_mean) * (y - y_mean) for x, y in self.historical_data)
        denominator = sum((x - x_mean) ** 2 for x in x_vals)
        
        if denominator == 0:
            return 1.0, 0.0
        
        slope = numerator / denominator
        intercept = y_mean - slope * x_mean
        
        return slope, intercept
    
    def predict_performance(
        self,
        mock_score: int,
        mock_subject_scores: Dict[str, int],
        reference_distribution: Dict[str, Any],
        reference_subject_distributions: Dict[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Predict using regression mapping"""
        
        # Predict real exam score using regression
        predicted_real_score = max(0, self.slope * mock_score + self.intercept)
        
        # Convert to rank and percentile
        predicted_percentile = self._score_to_percentile(
            predicted_real_score, reference_distribution
        )
        predicted_rank = self._percentile_to_rank(
            predicted_percentile, reference_distribution["total_participants"]
        )
        
        # Predict subject-wise performance
        predicted_subject_percentiles = {}
        for subject, mock_subject_score in mock_subject_scores.items():
            if subject in reference_subject_distributions:
                # Apply same regression ratio to subject scores
                ratio = predicted_real_score / mock_score if mock_score > 0 else 1.0
                predicted_subject_score = mock_subject_score * ratio
                
                subject_percentile = self._score_to_percentile(
                    predicted_subject_score, 
                    reference_subject_distributions[subject]
                )
                predicted_subject_percentiles[subject] = subject_percentile
        
        confidence = self.calculate_confidence(
            mock_score=mock_score,
            predicted_score=predicted_real_score,
            reference_distribution=reference_distribution
        )
        
        return {
            "predicted_rank": int(predicted_rank),
            "predicted_percentile": round(predicted_percentile, 2),
            "predicted_subject_percentiles": predicted_subject_percentiles,
            "confidence_score": confidence,
            "predicted_real_score": round(predicted_real_score, 2),
            "regression_slope": round(self.slope, 3),
            "regression_intercept": round(self.intercept, 2),
            "prediction_method": "regression_based"
        }
    
    def _score_to_percentile(self, score: float, distribution: Dict[str, Any]) -> float:
        """Convert score to percentile using distribution"""
        scores = distribution.get("scores", [])
        if not scores:
            return 50.0
        
        scores_below = sum(1 for s in scores if s < score)
        return (scores_below / len(scores)) * 100
    
    def _percentile_to_rank(self, percentile: float, total_participants: int) -> int:
        """Convert percentile to rank"""
        rank = int(total_participants * (100 - percentile) / 100)
        return max(1, rank)
    
    def calculate_confidence(self, **kwargs) -> float:
        """Calculate confidence for regression-based prediction"""
        mock_score = kwargs.get("mock_score", 0)
        predicted_score = kwargs.get("predicted_score", 0)
        reference_distribution = kwargs.get("reference_distribution", {})
        
        # Model fit quality
        r_squared = self._calculate_r_squared()
        model_confidence = r_squared
        
        # Prediction range confidence
        mean_score = reference_distribution.get("mean", 500)
        std_dev = reference_distribution.get("std_dev", 100)
        
        if std_dev > 0:
            z_score = abs((predicted_score - mean_score) / std_dev)
            range_confidence = max(0.2, 1.0 - (z_score / 4.0))
        else:
            range_confidence = 0.6
        
        # Data quality
        data_quality = min(1.0, len(self.historical_data) / 50)
        
        confidence = (model_confidence * 0.4 + range_confidence * 0.3 + data_quality * 0.3)
        return round(min(1.0, confidence), 3)
    
    def _calculate_r_squared(self) -> float:
        """Calculate R-squared for the regression model"""
        if len(self.historical_data) < 3:
            return 0.5  # Default moderate confidence
        
        y_vals = [point[1] for point in self.historical_data]
        y_mean = statistics.mean(y_vals)
        
        ss_tot = sum((y - y_mean) ** 2 for y in y_vals)
        ss_res = sum((y - (self.slope * x + self.intercept)) ** 2 for x, y in self.historical_data)
        
        if ss_tot == 0:
            return 1.0
        
        return 1 - (ss_res / ss_tot)

class EnsemblePredictionStrategy(PredictionStrategyInterface):
    """Ensemble strategy combining multiple prediction methods"""
    
    def __init__(self):
        self.strategies = [
            PercentileBasedPredictionStrategy(),
            RegressionBasedPredictionStrategy()
        ]
        self.weights = [0.6, 0.4]  # Weights for each strategy
    
    def predict_performance(
        self,
        mock_score: int,
        mock_subject_scores: Dict[str, int],
        reference_distribution: Dict[str, Any],
        reference_subject_distributions: Dict[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Predict using ensemble of strategies"""
        
        predictions = []
        
        # Get predictions from all strategies
        for strategy in self.strategies:
            prediction = strategy.predict_performance(
                mock_score, mock_subject_scores,
                reference_distribution, reference_subject_distributions
            )
            predictions.append(prediction)
        
        # Combine predictions using weights
        weighted_rank = sum(
            pred["predicted_rank"] * weight 
            for pred, weight in zip(predictions, self.weights)
        )
        
        weighted_percentile = sum(
            pred["predicted_percentile"] * weight 
            for pred, weight in zip(predictions, self.weights)
        )
        
        # Combine subject percentiles
        combined_subject_percentiles = {}
        all_subjects = set()
        for pred in predictions:
            all_subjects.update(pred["predicted_subject_percentiles"].keys())
        
        for subject in all_subjects:
            subject_percentiles = [
                pred["predicted_subject_percentiles"].get(subject, 50.0) 
                for pred in predictions
            ]
            combined_subject_percentiles[subject] = sum(
                perc * weight for perc, weight in zip(subject_percentiles, self.weights)
            )
        
        # Average confidence scores
        combined_confidence = sum(
            pred["confidence_score"] * weight 
            for pred, weight in zip(predictions, self.weights)
        )
        
        return {
            "predicted_rank": int(weighted_rank),
            "predicted_percentile": round(weighted_percentile, 2),
            "predicted_subject_percentiles": {
                k: round(v, 2) for k, v in combined_subject_percentiles.items()
            },
            "confidence_score": round(combined_confidence, 3),
            "prediction_method": "ensemble",
            "individual_predictions": predictions
        }
    
    def calculate_confidence(self, **kwargs) -> float:
        """Calculate ensemble confidence"""
        # Confidence based on agreement between strategies
        individual_confidences = [
            strategy.calculate_confidence(**kwargs) 
            for strategy in self.strategies
        ]
        
        # Higher confidence when strategies agree
        confidence_variance = statistics.variance(individual_confidences) if len(individual_confidences) > 1 else 0
        agreement_factor = max(0.5, 1.0 - confidence_variance)
        
        average_confidence = statistics.mean(individual_confidences)
        
        return round(average_confidence * agreement_factor, 3)

class PredictionStrategyManager:
    """Manager for different prediction strategies"""
    
    def __init__(self):
        self._strategies = {
            "percentile_based": PercentileBasedPredictionStrategy(),
            "regression_based": RegressionBasedPredictionStrategy(),
            "ensemble": EnsemblePredictionStrategy()
        }
    
    def get_strategy(self, strategy_name: str) -> PredictionStrategyInterface:
        """Get prediction strategy by name"""
        strategy = self._strategies.get(strategy_name.lower())
        if not strategy:
            raise ValueError(f"Unknown prediction strategy: {strategy_name}")
        return strategy
    
    def predict_performance(
        self,
        strategy_name: str,
        mock_score: int,
        mock_subject_scores: Dict[str, int],
        reference_distribution: Dict[str, Any],
        reference_subject_distributions: Dict[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Predict performance using specified strategy"""
        strategy = self.get_strategy(strategy_name)
        return strategy.predict_performance(
            mock_score, mock_subject_scores,
            reference_distribution, reference_subject_distributions
        )
    
    def register_strategy(self, name: str, strategy: PredictionStrategyInterface):
        """Register new prediction strategy"""
        self._strategies[name.lower()] = strategy
    
    def get_available_strategies(self) -> List[str]:
        """Get list of available strategy names"""
        return list(self._strategies.keys())

# Global strategy manager instance
prediction_strategy_manager = PredictionStrategyManager()