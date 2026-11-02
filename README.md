# Project 07 — Nutrition Coach

**SciEncephalon AI · Summer 2026 Intern Series**

> :warning: **This is not medical advice. This is not a diet plan.**
> This is an *educational explorer* that helps you learn how a nutrition app
> looks up food data, adds up macronutrients, and visualizes them against
> general guidance. It is **not** appropriate for people with diabetes, an
> eating-disorder history, pregnancy, kidney disease, or any other condition
> where nutrient targets are personalized by a clinician. If that's you,
> talk to a registered dietitian or your doctor.

---

## What you'll build

A meal explorer that:

1. Lets a user enter a meal as `{food name -> grams}`.
2. Looks up macros (kcal, protein, carbs, fat, fiber, sugar, sodium) from
   the **USDA FoodData Central** API — and falls back to a small shipped
   food table when there's no internet or no API key.
3. Aggregates a day from one or more meals.
4. Compares the day's macros against rough daily targets.
5. Renders a **macro radar** + per-nutrient **gauges** in PyEcharts.
6. Generates a templated "coach note" — always with the
   *not-medical-advice / not-a-diet-plan* disclaimer.

You'll learn: API integration, JSON parsing, simple unit math, building a
small Streamlit UI, and how a sensitive-topic app gets framed (see
*ethics* below).

---

## Quick start

```bash
# from the repo root
pip install -r 07_nutrition_coach/requirements.txt

# run the notebook end-to-end (offline-safe; no key needed)
jupyter notebook 07_nutrition_coach/07_nutrition_coach.ipynb

# run the Streamlit demo (defaults to offline mode)
streamlit run 07_nutrition_coach/app/streamlit_app.py

# run the offline test suite (<30s)
python -m pytest 07_nutrition_coach/tests/ -x --tb=short
```

### USDA API key (optional)

USDA FoodData Central offers a **free** key:
<https://fdc.nal.usda.gov/api-key-signup.html>. Sign up, then either:

```bash
export USDA_API_KEY=your_key_here
```

…or set it in a `.env` file that you load before launching Streamlit.

You **do not need a key** for the base notebook, the tests, or the
Streamlit demo's default "offline" mode. The key only matters when you
toggle the app into "live USDA" mode in Week 2.

---

## Repo layout

```
07_nutrition_coach/
├── 07_nutrition_coach.ipynb     # notebook — runs end-to-end on synthetic data
├── README.md                    # you are here
├── MENTOR_NOTES.md              # mentor-only (pitfalls + probing questions)
├── model_card.md
├── requirements.txt
├── src/
│   ├── pipeline.py              # parse_meal, aggregate_day, compare_to_goals, ...
│   └── api_client.py            # USDAClient with offline fallback + cache
├── app/
│   └── streamlit_app.py         # meal builder -> radar + gauges + coach note
├── tests/
│   └── test_pipeline.py         # offline, <30s
└── data/
    ├── loader.py                # synthetic foods + USDA cache helpers
    └── synthetic_foods.json     # ~30 common foods (per-100g macros)
```

---
## Ethics checklist

- [ ] Every screen has a visible **"not medical advice"** disclaimer.
- [ ] Every screen has a visible **"not a diet plan"** disclaimer.
- [ ] Daily goals are framed as **general adult averages**, *never*
      personalized prescriptions.
- [ ] The app does not display moralizing language about foods ("bad",
      "junk", "guilty"). Foods are foods; numbers are numbers.
- [ ] The app does not suggest restrictive eating, fasting, or calorie
      cuts below ~1500 kcal/day for adults.
- [ ] Mental-health-adjacent language (e.g., "you ate too much") is
      avoided. Eating-disorder resources are surfaced in `MENTOR_NOTES.md`.
- [ ] No data is sent off-device beyond the USDA FDC API call. No
      tracking. No analytics.
- [ ] The model card spells out who this app is and **isn't** for.

---

## License & credits

For SciEncephalon AI's 2026 internship cohort. USDA FoodData Central
data is in the public domain. Synthetic food values shipped under
`data/synthetic_foods.json` are illustrative averages — not for clinical
use.

**This is not medical advice. This is not a diet plan.**
