"""
NutritionCoach pipeline — the reusable engine behind the notebook and the
Streamlit app.

What lives in this file
-----------------------
- ``parse_meal``: ``{food_name: grams}`` -> aggregated macros for that meal.
- ``aggregate_day``: list of meals -> macros for a whole day.
- ``compare_to_goals``: macros + daily goals -> per-nutrient ratios.
- ``default_goals``: rough adult averages by sex/activity. **Not personalized
  medical advice.** This function exists so a UI has something to show; a
  registered dietitian should set real targets.
- ``coach_message``: a templated, disclaimer-bounded message that reads the
  totals and writes plain-language commentary. LLM stub — wiring it to a
  real model is a documented stretch goal.
- ``generate_grocery_list``: Uses local Llama 3.2 to build a shopping list.

Cross-cutting guarantees
------------------------
- Every user-facing string returned by this module contains both phrases
  "not medical advice" AND "not a diet plan". Tests assert on those exact
  substrings — do not reword them away.
- Math is reproducible: no randomness anywhere in this file.

Seeds
-----
``np.random.seed(42)`` and ``random.seed(42)`` are set on module import so
any code that later does add randomness (e.g. a stretch-goal LLM sampler)
starts from the project-wide canonical seed.
"""

from __future__ import annotations

import random
import requests
from dataclasses import dataclass
from typing import Iterable

import numpy as np

from data.loader import NUTRIENT_FIELDS, load_synthetic_foods
from src.api_client import USDAClient


# ---------------------------------------------------------------------------
# Reproducibility
# ---------------------------------------------------------------------------

np.random.seed(42)
random.seed(42)


# ---------------------------------------------------------------------------
# Disclaimers
# ---------------------------------------------------------------------------

DISCLAIMER = (
    "Educational tool only. This is not medical advice and not a diet plan. "
    "Daily targets here are rough averages — they are not personalized and "
    "are not appropriate for people with diabetes, eating-disorder history, "
    "pregnancy, kidney disease, or other medical conditions without a "
    "clinician's guidance."
)

# Keys nutritionists most often look at on a per-meal scorecard. The radar
# chart in the notebook uses exactly these axes. Sodium is *milligrams* —
# the rest are grams or kcal.
MACRO_KEYS: tuple[str, ...] = NUTRIENT_FIELDS


# ---------------------------------------------------------------------------
# Meal -> macros
# ---------------------------------------------------------------------------


def _lookup_macros(
    food_name: str,
    client: USDAClient | None,
    synthetic_db: dict[str, dict[str, float]],
) -> dict[str, float]:
    """Resolve a food name to per-100 g macros.

    Strategy (cheapest first):
    1. Synthetic corpus hit (offline, instant, deterministic).
    2. USDA client (network) if the caller supplied one.
    3. All-zeros if nothing matches — better than crashing the UI.
    """
    key = food_name.lower().strip()
    if key in synthetic_db:
        return synthetic_db[key]
    if client is not None:
        macros = client.lookup(food_name)
        if any(v > 0 for v in macros.values()):
            return macros
    return {field: 0.0 for field in NUTRIENT_FIELDS}


def parse_meal(
    meal: dict[str, float],
    client: USDAClient | None = None,
    synthetic_db: dict[str, dict[str, float]] | None = None,
) -> dict[str, float]:
    """Aggregate a single meal into total macros."""
    if synthetic_db is None:
        synthetic_db = load_synthetic_foods()

    totals = {field: 0.0 for field in NUTRIENT_FIELDS}
    for food_name, grams in meal.items():
        if grams is None or float(grams) <= 0:
            # Skip non-positive servings rather than subtracting them.
            continue
        macros = _lookup_macros(food_name, client, synthetic_db)
        scale = float(grams) / 100.0
        for field in NUTRIENT_FIELDS:
            totals[field] += macros.get(field, 0.0) * scale

    # Round once at the boundary so downstream tables/charts read cleanly.
    return {k: round(v, 2) for k, v in totals.items()}


def aggregate_day(
    meals: Iterable[dict[str, float]],
    client: USDAClient | None = None,
    synthetic_db: dict[str, dict[str, float]] | None = None,
) -> dict[str, float]:
    """Sum macros across multiple meals into a day's totals."""
    if synthetic_db is None:
        synthetic_db = load_synthetic_foods()

    day = {field: 0.0 for field in NUTRIENT_FIELDS}
    for meal in meals:
        meal_totals = parse_meal(meal, client=client, synthetic_db=synthetic_db)
        for field in NUTRIENT_FIELDS:
            day[field] += meal_totals[field]
    return {k: round(v, 2) for k, v in day.items()}


# ---------------------------------------------------------------------------
# Goals + comparison
# ---------------------------------------------------------------------------

_BASE_GOALS_ADULT: dict[str, float] = {
    "kcal": 2000,
    "protein_g": 60,
    "carbs_g": 275,
    "fat_g": 70,
    "fiber_g": 28,
    "sugar_g": 50,    # upper-bound *added* sugar guidance
    "sodium_mg": 2300,  # upper-bound sodium guidance
}

_ACTIVITY_MULT: dict[str, float] = {
    "sedentary": 0.9,
    "light": 1.0,
    "moderate": 1.15,
    "active": 1.3,
}


def default_goals(
    age: int | None = None,
    sex: str = "any",
    activity: str = "moderate",
) -> dict[str, float]:
    """Return a *rough* per-day target dict in our canonical units."""
    _ = age  # accepted but unused — see warning above
    goals = dict(_BASE_GOALS_ADULT)
    mult = _ACTIVITY_MULT.get(activity, 1.0)

    sex_norm = (sex or "any").lower()
    if sex_norm == "male":
        sex_mult = 1.1
    elif sex_norm == "female":
        sex_mult = 0.9
    else:
        sex_mult = 1.0

    for k in ("kcal", "protein_g", "carbs_g", "fat_g"):
        goals[k] = round(goals[k] * mult * sex_mult, 1)

    return goals


def compare_to_goals(
    macros: dict[str, float],
    goals: dict[str, float],
) -> dict[str, float]:
    """Return per-nutrient ratio ``actual / target`` (1.0 == on target)."""
    out: dict[str, float] = {}
    for k, target in goals.items():
        actual = float(macros.get(k, 0.0))
        if target == 0:
            out[k] = float("inf") if actual > 0 else 0.0
        else:
            out[k] = round(actual / float(target), 3)
    return out


# ---------------------------------------------------------------------------
# Coach message (LLM stub)
# ---------------------------------------------------------------------------

def coach_message(macros: dict[str, float], goals: dict[str, float]) -> str:
    """Templated, disclaimer-bounded commentary on a day's macros."""
    ratios = compare_to_goals(macros, goals)
    notes: list[str] = []

    if ratios.get("protein_g", 0) < 0.6:
        notes.append("Protein is on the low side today — beans, eggs, yogurt, tofu, or chicken at the next meal would help.")
    if ratios.get("fiber_g", 0) < 0.5:
        notes.append("Fiber is under target — a piece of fruit, oats, or whole grains would round things out.")
    if ratios.get("sugar_g", 0) > 1.0:
        notes.append("Added-sugar guidance is exceeded — sodas, juices, and desserts are the usual drivers.")
    if ratios.get("sodium_mg", 0) > 1.0:
        notes.append("Sodium is over the daily ceiling — restaurant meals, cheese, and processed snacks are common sources.")
    if ratios.get("kcal", 0) < 0.5:
        notes.append("Calorie intake is well under target — make sure you're eating enough, especially if you've been active.")

    if not notes:
        notes.append("Macros look reasonably balanced for an average adult day.")

    body = " ".join(notes)
    return f"{body}\n\n{DISCLAIMER}"


# ---------------------------------------------------------------------------
# Grocery List Builder (Local LLM)
# ---------------------------------------------------------------------------

def generate_grocery_list(goals: dict[str, float], pantry_items: list[str], allergens: list[str], diet_pref: str) -> str:
    """Uses a local LLM to suggest a grocery list based on daily goals, pantry, and health constraints.
    
    Expects Ollama running locally with the llama3.2:latest model.
    """
    pantry_str = ", ".join(pantry_items) if pantry_items else "Nothing"
    macros_str = ", ".join(f"{k}: {v}" for k, v in goals.items())
    allergen_str = ", ".join(allergens) if allergens else "None"

    prompt = (
        f"You are a practical, highly realistic kitchen and nutrition assistant.\n\n"
        f"The user needs to hit these daily macro targets: {macros_str}.\n"
        f"They ONLY have these items in their pantry right now: {pantry_str}.\n\n"
        f"CRITICAL DIETARY CONSTRAINTS:\n"
        f"- Strict Allergens/Exclusions: Your recommendations MUST NOT contain or require any of these: {allergen_str}.\n"
        f"- Dietary Pattern: Every single item recommended must strictly comply with a {diet_pref} diet.\n\n"
        f"CRITICAL INSTRUCTION:\n"
        f"Suggest a short, categorized grocery list of items to buy. Every single "
        f"item on your grocery list MUST directly combine with their existing pantry staples "
        f"({pantry_str}) to create simple, complete, and edible meals that hit their macros while strictly respecting the allergy and dietary exclusions above.\n\n"
        f"Structure your response with:\n"
        f"1. **The Shopping List**: Grouped logically (Proteins, Veggies, etc.) with suggested quantities.\n"
        f"2. **Meal Ideas**: Briefly explain exactly how the items on your shopping list combine with the "
        f"existing pantry items ({pantry_str}) to make actual meals."
    )

    try:
        resp = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": "llama3.2:latest",
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.3
                }
            },
            timeout=45
        )
        resp.raise_for_status()
        llm_text = resp.json().get("response", "Could not generate list.")
    except requests.exceptions.RequestException as e:
        llm_text = f"**Error connecting to local LLM.** Ensure Ollama is running.\n\nDetails: `{e}`"

    return f"{llm_text}\n\n---\n:warning: **Disclaimer.** {DISCLAIMER}"