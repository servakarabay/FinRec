"""FinRec: explainable financial strategy recommender (KAP data, Türkiye)."""
from .advisor import FinRecAdvisor
from .recommendation_engine import (FinRecEngine, recommend_existing_company,
                                    recommend_new_company)

__all__ = ["FinRecAdvisor", "FinRecEngine", "recommend_existing_company", "recommend_new_company"]
__version__ = "4.0.0"
