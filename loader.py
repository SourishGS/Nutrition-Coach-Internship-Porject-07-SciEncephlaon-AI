"""
Data loaders for the Nutrition Coach project.

Following the repo-wide "real-or-synthetic fallback" rule: the notebook and
Streamlit app try the live USDA FoodData Central API first; on any failure
(no key, no network, rate-limited) they fall back to the small synthetic
food corpus shipped alongside this file.

Public functions
----------------
- ``load_synthetic_foods()`` -> dict[str, dict]
    Returns a normalized food → macros table (per 100 g).
- ``load_usda_cache(path)`` -> dict
    Read the on-disk USDA cache (JSON keyed by fdc_id). Returns ``{}`` if the
    file does not exist. The cache is *written* by ``src.api_client``.

Schema (every food entry)
-------------------------
{
    "kcal": float,        # kilocalories per 100 g
    "protein_g": float,
    "carbs_g": float,
    "fat_g": float,
    "fiber_g": float,
    "sugar_g": float,
    "sodium_mg": float,
}

This module ships **no network calls** — keeping it lightweight so the tests
import it offline.

Disclaimer reminder
-------------------
The shipped values are illustrative averages. This is not medical advice and
not a diet plan. Per-person nutrient needs vary widely with age, sex,
activity, pregnancy, and medical conditions.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


# Path to the synthetic foods JSON that ships with this repo. Tests and the
# Streamlit app should both go through ``load_synthetic_foods()``; do not
# read the file directly elsewhere.
_DATA_DIR = Path(__file__).resolve().parent
SYNTHETIC_FOODS_PATH = _DATA_DIR / "synthetic_foods.json"

# Default location for the on-disk USDA response cache. ``api_client`` writes
# here so that re-runs of the notebook do not re-hit the network.
USDA_CACHE_PATH = _DATA_DIR / "usda_cache.json"

# The canonical nutrient field names used by the rest of the pipeline. Tests
# assert on this exact set — do not rename without also updating the
# pipeline and the radar chart axes.
NUTRIENT_FIELDS: tuple[str, ...] = (
    "kcal",
    "protein_g",
    "carbs_g",
    "fat_g",
    "fiber_g",
    "sugar_g",
    "sodium_mg",
)


def load_synthetic_foods() -> dict[str, dict[str, float]]:
    """Return the food → per-100-g macros table from ``synthetic_foods.json``.

    The returned dict is keyed by lower-cased food name and each value
    contains exactly the seven fields in ``NUTRIENT_FIELDS``. Casing is
    normalized so lookups can be case-insensitive without leaking that detail
    everywhere.
    """
    raw = json.loads(SYNTHETIC_FOODS_PATH.read_text())
    foods: dict[str, dict[str, float]] = {}
    for name, macros in raw["foods"].items():
        # Coerce to float and enforce the canonical field set. Missing keys
        # default to 0.0 — better to render a 0 than to crash a UI.
        foods[name.lower()] = {
            field: float(macros.get(field, 0.0)) for field in NUTRIENT_FIELDS
        }
    return foods


def load_usda_cache(path: Path | str | None = None) -> dict[str, Any]:
    """Read the on-disk USDA cache (or return ``{}`` if there is none).

    The cache stores raw ``get_food_nutrients`` responses keyed by FDC ID, so
    the second time the notebook is run for a given food it never hits the
    network. ``src.api_client.USDAClient`` writes this file.
    """
    p = Path(path) if path is not None else USDA_CACHE_PATH
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text())
    except (json.JSONDecodeError, OSError):
        # Corrupt cache shouldn't break the notebook — fall back to empty.
        return {}


def list_known_foods() -> list[str]:
    """Convenience: list of available food names from the synthetic corpus.

    Used by the Streamlit app to populate a "pick from list" dropdown so an
    intern doesn't need to memorize spellings.
    """
    return sorted(load_synthetic_foods().keys())
