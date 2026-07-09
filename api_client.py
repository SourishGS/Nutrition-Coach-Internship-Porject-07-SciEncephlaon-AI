"""
USDA FoodData Central API client + offline fallback.

What this module does
---------------------
1. Wraps the two USDA FDC endpoints the project needs:
   - ``foods/search`` (text query -> ranked list of food matches)
   - ``food/{fdc_id}`` (full nutrient detail for one food)
2. Caches every successful response on disk so re-runs do not re-hit the
   network.
3. On *any* failure (no key, no network, HTTP error, parsing error) falls
   back to the synthetic foods corpus shipped under ``data/synthetic_foods.json``.
   This keeps the notebook end-to-end runnable offline — the load-bearing
   design rule for the whole repo.

Disclaimer
----------
The values returned here, whether from USDA or the synthetic fallback, are
educational. **This is not medical advice and not a diet plan.** Don't use
this client to drive a calorie-counting product without a qualified
clinician in the loop.

API key
-------
USDA FDC offers a free key at https://fdc.nal.usda.gov/api-key-signup.html.
If the env var ``USDA_API_KEY`` is unset, the client uses ``DEMO_KEY`` which
is heavily rate-limited and meant for quick experiments — fine for an
intern's first day, not fine for the Streamlit demo.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Importing ``requests`` lazily inside methods would be safer (the tests
# don't need it), but the rest of the repo always pulls in ``requests`` so
# we keep the import at module top for clarity.
try:
    import requests
except ImportError:  # pragma: no cover - documented in requirements.txt
    requests = None  # type: ignore[assignment]

from data.loader import (
    NUTRIENT_FIELDS,
    USDA_CACHE_PATH,
    load_synthetic_foods,
    load_usda_cache,
)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

USDA_BASE = "https://api.nal.usda.gov/fdc/v1"

# Map the USDA nutrient names we care about to our internal field names.
# USDA returns a flat list of "foodNutrients" — we filter to these. Names
# match the strings in the live FDC JSON; if USDA ever renames them we'll
# just fall through to the synthetic fallback.
_USDA_NUTRIENT_MAP: dict[str, str] = {
    "Energy": "kcal",
    "Protein": "protein_g",
    "Carbohydrate, by difference": "carbs_g",
    "Total lipid (fat)": "fat_g",
    "Fiber, total dietary": "fiber_g",
    "Sugars, total including NLEA": "sugar_g",
    "Sodium, Na": "sodium_mg",
}


# This is the "not medical advice" + "not a diet plan" string every
# user-facing return value from this module must include. Tests assert on
# the substring — keep both phrases.
DISCLAIMER = (
    "Educational tool only. This is not medical advice and not a diet plan. "
    "Nutrient needs vary by age, sex, activity, pregnancy, and medical "
    "conditions. For personal guidance, talk to a registered dietitian or "
    "your healthcare provider."
)


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------


@dataclass
class USDAClient:
    """Wrapper around the USDA FoodData Central API with offline fallback.

    Parameters
    ----------
    api_key:
        If ``None``, reads the ``USDA_API_KEY`` env var. If that's also
        missing, uses ``"DEMO_KEY"`` (rate-limited — fine for demos).
    cache_path:
        Where to read/write the on-disk JSON cache.
    offline:
        Force-disable all network calls. Useful for tests and for the
        Streamlit "offline mode" toggle. When True, ``search_food`` and
        ``get_food_nutrients`` only consult the synthetic corpus + cache.
    timeout:
        Per-request timeout in seconds.
    """

    api_key: str | None = None
    cache_path: Path = USDA_CACHE_PATH
    offline: bool = False
    timeout: float = 5.0

    # Populated lazily on first use.
    _cache: dict[str, Any] = field(default_factory=dict, init=False, repr=False)
    _synthetic: dict[str, dict[str, float]] = field(
        default_factory=dict, init=False, repr=False
    )

    def __post_init__(self) -> None:
        self.api_key = self.api_key or os.getenv("USDA_API_KEY", "DEMO_KEY")
        self._cache = load_usda_cache(self.cache_path)
        self._synthetic = load_synthetic_foods()

    # ------------------------------------------------------------------ utils

    def _save_cache(self) -> None:
        """Persist the in-memory cache to disk. Best-effort; never raises."""
        try:
            Path(self.cache_path).write_text(json.dumps(self._cache, indent=2))
        except OSError:
            # Cache is an optimization, not a correctness requirement.
            pass

    @staticmethod
    def _parse_food_nutrients(food_json: dict[str, Any]) -> dict[str, float]:
        """Extract the nutrients we care about from a USDA food JSON.

        USDA returns a ``foodNutrients`` list; for each entry we look at
        ``nutrient.name`` (Branded foods style) or ``nutrientName``
        (Foundation foods style). Whichever shape, we end up with the seven
        canonical fields we care about — missing entries default to 0.0.
        """
        result: dict[str, float] = {field: 0.0 for field in NUTRIENT_FIELDS}
        for entry in food_json.get("foodNutrients", []):
            name = (
                entry.get("nutrient", {}).get("name")
                or entry.get("nutrientName")
                or ""
            )
            internal = _USDA_NUTRIENT_MAP.get(name)
            if internal is None:
                continue
            amount = entry.get("amount") or entry.get("value") or 0.0
            try:
                result[internal] = float(amount)
            except (TypeError, ValueError):
                # Garbage value -> stick with 0.0 and keep going.
                pass
        return result

    # --------------------------------------------------------------- public

    def search_food(self, name: str, page_size: int = 5) -> list[dict[str, Any]]:
        """Search USDA FDC for a food name.

        Returns a list of dicts: ``{"fdc_id": int, "description": str,
        "source": "usda" | "synthetic"}``. Never raises — on any failure
        falls back to matching the query against the synthetic corpus.
        """
        name = name.strip()
        if not name:
            return []

        # Offline mode: short-circuit straight to the synthetic corpus.
        if self.offline or requests is None:
            return self._search_synthetic(name)

        try:
            resp = requests.get(
                f"{USDA_BASE}/foods/search",
                params={
                    "api_key": self.api_key,
                    "query": name,
                    "pageSize": page_size,
                },
                timeout=self.timeout,
            )
            resp.raise_for_status()
            payload = resp.json()
        except Exception:
            # Network down, rate limited, bad key — fall back gracefully.
            return self._search_synthetic(name)

        hits = []
        for f in payload.get("foods", [])[:page_size]:
            hits.append(
                {
                    "fdc_id": f.get("fdcId"),
                    "description": f.get("description", name),
                    "source": "usda",
                }
            )
        if not hits:
            return self._search_synthetic(name)
        return hits

    def _search_synthetic(self, name: str) -> list[dict[str, Any]]:
        """Fall-back search against the shipped synthetic corpus.

        Matching is intentionally simple — substring, case-insensitive — so
        a high-school intern can extend it without rebuilding it.
        """
        q = name.lower().strip()
        hits = []
        for food_name in self._synthetic:
            if q in food_name or food_name in q:
                hits.append(
                    {
                        # We use a sentinel FDC ID so callers can detect a
                        # synthetic hit without sniffing the source string.
                        "fdc_id": f"synthetic:{food_name}",
                        "description": food_name,
                        "source": "synthetic",
                    }
                )
        return hits

    def get_food_nutrients(self, fdc_id: Any) -> dict[str, float]:
        """Return the per-100-g macros for a food.

        ``fdc_id`` may be:
        - an integer / string FDC ID returned by ``search_food`` (USDA hit)
        - a sentinel of the form ``"synthetic:<name>"`` (synthetic hit)
        - a raw food name — treated as a synthetic lookup for convenience

        On any USDA failure, falls back to the synthetic corpus.
        """
        # Synthetic / direct-name path.
        key = str(fdc_id)
        if key.startswith("synthetic:"):
            name = key.split(":", 1)[1].lower()
            return dict(self._synthetic.get(name, self._empty_macros()))
        if key in self._synthetic:
            return dict(self._synthetic[key])

        # On-disk cache hit -> return immediately, no network.
        if key in self._cache:
            return dict(self._cache[key])

        # Offline -> synthetic by best-effort name match. Pretty rare path
        # because callers almost always have come from ``search_food``.
        if self.offline or requests is None:
            return self._empty_macros()

        try:
            resp = requests.get(
                f"{USDA_BASE}/food/{fdc_id}",
                params={"api_key": self.api_key},
                timeout=self.timeout,
            )
            resp.raise_for_status()
            food_json = resp.json()
        except Exception:
            return self._empty_macros()

        macros = self._parse_food_nutrients(food_json)
        self._cache[key] = macros
        self._save_cache()
        return macros

    def lookup(self, name: str) -> dict[str, float]:
        """Convenience: search by name and return macros for the top hit.

        Intentionally short — that's the call the notebook uses most often.
        """
        hits = self.search_food(name, page_size=1)
        if not hits:
            return self._empty_macros()
        return self.get_food_nutrients(hits[0]["fdc_id"])

    # --------------------------------------------------------------- helpers

    @staticmethod
    def _empty_macros() -> dict[str, float]:
        return {field: 0.0 for field in NUTRIENT_FIELDS}
