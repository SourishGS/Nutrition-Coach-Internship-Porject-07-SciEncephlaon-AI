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

## Five-week arc (June 1 -> July 3, 2026)

You meet your mentor **Tuesday + Thursday at 2:30pm EST**.

### Week 1 (Jun 1 – Jun 5) — Baseline on synthetic

- Read the notebook top to bottom. Run every cell.
- Read `src/pipeline.py` and `src/api_client.py`. Trace a meal through
  `parse_meal` -> `aggregate_day` -> `compare_to_goals` -> `coach_message`.
- Run the test suite. Make sure it passes (<30s).
- Launch the Streamlit app in offline mode. Try three different meals.
- **Thursday demo:** notebook run-all output + Streamlit screenshot.

### Week 2 (Jun 8 – Jun 12) — Live USDA queries

- Sign up for a free USDA API key. Export it as `USDA_API_KEY`.
- Toggle the Streamlit app to **live** mode. Search for foods that
  *aren't* in the synthetic table (e.g., "burrito", "pad thai") and see
  what USDA returns.
- Inspect `data/usda_cache.json` after a few queries — that file is your
  on-disk cache. The point: never query USDA twice for the same food.
- Compare USDA's numbers for "banana" against the synthetic value. Are
  they the same? Why or why not?
- **Thursday demo:** Streamlit live + a 1-page write-up: 3 foods, USDA vs
  synthetic, what surprised you.

### Week 3 (Jun 15 – Jun 19) — Pick one stretch goal

Choose **one** of:

- **Natural-language meal parsing.** Let the user type *"two slices of
  pizza and a banana"*. Map "two slices" -> grams using a small lookup
  (e.g. pizza_slice ~= 110 g, banana ~= 120 g).
- **Photo -> labels.** Use a pretrained CLIP model (or Claude/GPT vision)
  to label a meal photo, then feed labels into your pipeline.
- **Grocery list builder.** Given a target day's macros and a small
  pantry, suggest a shopping list.

Document trade-offs. Ship something you can demo on Thursday.

### Week 4 (Jun 22 – Jun 26) — Edge cases + model card

- Fill in `model_card.md`. Be honest about limitations.
- Add edge-case handling: allergens, vegetarian/vegan filters, religious
  dietary restrictions, missing data, USDA rate-limiting.
- Think hard about diabetes / pregnancy / eating disorders — what does
  your app *not* do, and why does that matter? Write it down.
- **Thursday demo:** model card + edge-case walkthrough.

### Week 5 (Jun 29 – Jul 3) — Polish + record demo

- Lock down the notebook. Re-run from scratch.
- Polish the Streamlit UI (labels, colors, accessibility, mobile layout).
- Record a 5-minute demo video.
- **Thursday demo:** full dry run of the final presentation.

### Week 6 (Jul 6 – Jul 10) — Presentations

Live 10-minute presentation to the cohort: 5-minute video + 5-minute Q&A.

---

## Stretch goals (pick from these for Weeks 3 & 4)

1. **Photo -> labels.** CLIP / vision model -> food names -> pipeline.
2. **Natural-language meal parsing.** *"two slices of pizza"* -> grams.
3. **Grocery list builder.** Daily macros + pantry -> shopping list.
4. **Weekly trends.** Multi-day storage + line chart (PyEcharts only).
5. **Allergen filters.** Tag foods, let users filter.
6. **Personalization caveats.** Surface "this target isn't right if you
   have diabetes / are pregnant / etc." everywhere the goal appears.

Out of scope for this project: eating-disorder recovery support, medical
nutrition therapy, weight-loss prescription, calorie restriction below
healthy minimums.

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
