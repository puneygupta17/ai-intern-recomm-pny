"""recsys: the recommendation service module of the Internship Recommendation System.

Pure Python: no database, web or file-system access (except loading the embedding model and
optional caches). Used by the backend and by the offline evaluation, so both run the same code.
"""

from .config import COMPONENTS, RecommenderConfig
from .features import InternshipFeatures, StudentFeatures, TextBuilder, Vocabulary
from .hybrid import (
    NO_ELIGIBLE_INTERNSHIPS,
    PROFILE_INCOMPLETE,
    HybridRecommender,
    RecommendationResult,
    ScoredInternship,
)

__all__ = [
    "COMPONENTS", "RecommenderConfig", "InternshipFeatures", "StudentFeatures", "TextBuilder",
    "Vocabulary", "HybridRecommender", "RecommendationResult", "ScoredInternship",
    "PROFILE_INCOMPLETE", "NO_ELIGIBLE_INTERNSHIPS",
]
