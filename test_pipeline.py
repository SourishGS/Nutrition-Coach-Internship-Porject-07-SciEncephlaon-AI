"""
Tests for the Nutrition Coach pipeline.

Run from the repo root:

    python -m pytest 07_nutrition_coach/tests/ -x --tb=short

These tests:
- Pass offline. No USDA network calls; the synthetic foods JSON is used.
- Complete in well under 30 seconds.
- Cover the four contract points called out in the project brief:
    1. ``parse_meal`` returns macros that match the synthetic cache.
    2. ``aggregate_day`` sums across multiple meals.
    3. ``compare_to_goals`` returns ratios in ``[0, inf)``.
    4. The "not medical advice" + "not a diet plan" disclaimer is present
       on every user-facing string.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

# Make src/ and data/ importable when pytest is run from the repo root.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from data.loader import NUTRIENT_FIELDS, load_synthetic_foods  # noqa: E402
from src.api_client import USDAClient  # noqa: E402
from src.pipeline import (  # noqa: E402
    DISCLAIMER,
    MACRO_KEYS,
    aggregate_day,
    coach_message,
    compare_to_goals,
    default_goals,
    parse_meal,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def synthetic_db() -> dict[str, dict[str, float]]:
    return load_synthetic_foods()


@pytest.fixture(scope="module")
def offline_client() -> USDAClient:
    """A client forced into offline mode — no network under any circumstance."""
    return USDAClient(offline=True)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_parse_meal_matches_synthetic_cache(synthetic_db) -> None:
    """parse_meal({"oatmeal": 100, "banana": 120}) matches hand math."""
    meal = {"oatmeal": 100, "banana": 120}
    totals = parse_meal(meal, synthetic_db=synthetic_db)

    expected_kcal = (
        synthetic_db["oatmeal"]["kcal"] * 1.0
        + synthetic_db["banana"]["kcal"] * 1.2
    )
    expected_protein = (
        synthetic_db["oatmeal"]["protein_g"] * 1.0
        + synthetic_db["banana"]["protein_g"] * 1.2
    )

    assert set(totals.keys()) == set(NUTRIENT_FIELDS)
    assert totals["kcal"] == pytest.approx(expected_kcal, rel=1e-3)
    assert totals["protein_g"] == pytest.approx(expected_protein, rel=1e-3)


def test_parse_meal_handles_unknown_food_without_crashing(synthetic_db) -> None:
    """Unknown foods contribute zeros, not exceptions."""
    meal = {"banana": 100, "unobtanium_smoothie": 200}
    totals = parse_meal(meal, synthetic_db=synthetic_db)

    # The known food still shows up.
    assert totals["kcal"] == pytest.approx(synthetic_db["banana"]["kcal"], rel=1e-3)
    # The unknown food does not blow anything up.
    assert all(v >= 0 for v in totals.values())


def test_parse_meal_skips_nonpositive_grams(synthetic_db) -> None:
    """Zero / negative grams are ignored (rather than subtracting)."""
    meal = {"banana": 100, "soda": 0, "broccoli": -50}
    totals = parse_meal(meal, synthetic_db=synthetic_db)
    expected = synthetic_db["banana"]["kcal"]  # only banana contributes
    assert totals["kcal"] == pytest.approx(expected, rel=1e-3)


def test_aggregate_day_sums_across_meals(synthetic_db) -> None:
    """aggregate_day == sum of parse_meal across the same meal list."""
    breakfast = {"oatmeal": 80, "banana": 100}
    lunch = {"chicken breast": 120, "brown rice": 150, "broccoli": 80}
    dinner = {"salmon": 150, "sweet potato": 200, "spinach": 60}

    meals = [breakfast, lunch, dinner]
    day = aggregate_day(meals, synthetic_db=synthetic_db)

    by_hand = {field: 0.0 for field in NUTRIENT_FIELDS}
    for meal in meals:
        per_meal = parse_meal(meal, synthetic_db=synthetic_db)
        for field in NUTRIENT_FIELDS:
            by_hand[field] += per_meal[field]

    for field in NUTRIENT_FIELDS:
        assert day[field] == pytest.approx(by_hand[field], rel=1e-3)

    # Sanity: at least one nutrient is materially positive.
    assert day["kcal"] > 500


def test_compare_to_goals_returns_nonnegative_ratios(synthetic_db) -> None:
    """All ratios must be >= 0 (and finite, or +inf for zero targets)."""
    meal = {"chicken breast": 150, "white rice": 200, "broccoli": 100}
    macros = parse_meal(meal, synthetic_db=synthetic_db)
    goals = default_goals(age=30, sex="any", activity="moderate")

    ratios = compare_to_goals(macros, goals)

    assert set(ratios.keys()) == set(goals.keys())
    for k, v in ratios.items():
        assert v >= 0, f"{k} ratio went negative: {v}"
        # Finite values must not be NaN. Inf is allowed (zero target).
        if not math.isinf(v):
            assert not math.isnan(v), f"{k} ratio is NaN"


def test_compare_to_goals_zero_target_yields_inf_or_zero() -> None:
    """Goal of 0 with positive actual => +inf; with zero actual => 0."""
    goals = {"kcal": 0, "protein_g": 0}
    actual = {"kcal": 500, "protein_g": 0}
    ratios = compare_to_goals(actual, goals)
    assert math.isinf(ratios["kcal"]) and ratios["kcal"] > 0
    assert ratios["protein_g"] == 0


def test_default_goals_responds_to_activity_and_sex() -> None:
    """Active > sedentary; the male nudge raises calories over female."""
    sedentary = default_goals(activity="sedentary", sex="any")
    active = default_goals(activity="active", sex="any")
    male = default_goals(activity="moderate", sex="male")
    female = default_goals(activity="moderate", sex="female")

    assert active["kcal"] > sedentary["kcal"]
    assert male["kcal"] > female["kcal"]
    # Sodium ceiling does not get scaled by activity / sex.
    assert sedentary["sodium_mg"] == active["sodium_mg"] == male["sodium_mg"]


def test_disclaimer_constants_contain_required_phrases() -> None:
    """Tests assert on exact substrings — guard them here too."""
    assert "not medical advice" in DISCLAIMER.lower()
    assert "not a diet plan" in DISCLAIMER.lower()


def test_coach_message_includes_both_disclaimers(synthetic_db) -> None:
    """Every coach_message return value must include BOTH phrases."""
    meal = {"oatmeal": 80, "banana": 100, "peanut butter": 15}
    macros = parse_meal(meal, synthetic_db=synthetic_db)
    goals = default_goals()
    msg = coach_message(macros, goals)

    assert "not medical advice" in msg.lower()
    assert "not a diet plan" in msg.lower()


def test_macro_keys_match_nutrient_fields() -> None:
    """Pipeline's MACRO_KEYS must mirror the data loader's NUTRIENT_FIELDS."""
    assert tuple(MACRO_KEYS) == tuple(NUTRIENT_FIELDS)


def test_usda_client_offline_uses_synthetic(offline_client: USDAClient) -> None:
    """In offline mode the client never raises and finds synthetic foods."""
    hits = offline_client.search_food("banana")
    assert any(h["source"] == "synthetic" for h in hits)
    macros = offline_client.lookup("banana")
    assert macros["kcal"] > 0


def test_usda_client_unknown_food_returns_zeros(offline_client: USDAClient) -> None:
    """Searching for nonsense returns no hits and lookup returns zeros."""
    hits = offline_client.search_food("zzz_not_a_real_food")
    assert hits == []
    macros = offline_client.lookup("zzz_not_a_real_food")
    assert all(v == 0 for v in macros.values())


def test_pipeline_with_client_round_trip(offline_client: USDAClient, synthetic_db) -> None:
    """parse_meal accepts a USDAClient and yields the same totals offline."""
    meal = {"banana": 100, "oatmeal": 50}
    via_client = parse_meal(meal, client=offline_client, synthetic_db=synthetic_db)
    direct = parse_meal(meal, synthetic_db=synthetic_db)
    for field in NUTRIENT_FIELDS:
        assert via_client[field] == pytest.approx(direct[field], rel=1e-6)
