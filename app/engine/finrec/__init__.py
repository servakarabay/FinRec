"""FinRec: explainable financial strategy recommender (KAP data, Türkiye)."""
from .recommendation_engine import (FinRecEngine, recommend_existing_company,
                                    recommend_new_company)

__all__ = ["FinRecEngine", "recommend_existing_company", "recommend_new_company"]
__version__ = "2.0.0"
