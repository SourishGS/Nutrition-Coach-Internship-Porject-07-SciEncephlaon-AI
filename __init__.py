"""Nutrition Coach — reusable pipeline package.

Exposes the meal/day aggregation pipeline, the goals helper, and the USDA
FoodData Central client (with offline fallback). All user-facing strings
include both "not medical advice" and "not a diet plan".
"""
from .api_client import USDAClient
from .pipeline import (
    DISCLAIMER,
    MACRO_KEYS,
    aggregate_day,
    coach_message,
    compare_to_goals,
    default_goals,
    parse_meal,
)

__all__ = [
    "DISCLAIMER",
    "MACRO_KEYS",
    "USDAClient",
    "aggregate_day",
    "coach_message",
    "compare_to_goals",
    "default_goals",
    "parse_meal",
]
