# Model Card — Nutrition Coach (Project 07)

> **This is not medical advice. This is not a diet plan.** This card describes an educational tool only.

## Overview

A small, privacy-first nutrition analysis pipeline that:

1. Resolves food names to per-100-g macros via the USDA FoodData Central API (with an offline synthetic fallback).
2. Aggregates a meal or a day's worth of meals into seven canonical nutrient fields (`kcal`, `protein_g`, `carbs_g`, `fat_g`, `fiber_g`, `sugar_g`, `sodium_mg`).
3. Compares the day's totals against rough adult daily targets and emits a templated coach message.
4. **[New Feature]** Dynamically builds localized, strict-constraint grocery lists by running a local instances of `llama3.2:latest` through Ollama, mapping macro goals against user-defined pantry contents.

The macro aggregation core is entirely deterministic and rule-based. The newly added grocery list module uses a localized generative LLM optimized via prompt-engineering and temperature controls to operate under strict resource limitations.

## Intended use

* Teaching high-school interns API integration, JSON parsing, unit math, local generative AI optimization (Ollama/Llama 3.2 via API), simple visualization (PyEcharts radar + gauges), and ethical framing for a sensitive-topic product.
* Showing how a *typical* adult day stacks up against very rough averages, as an educational explorer.
* Suggesting highly restrictive, resource-aware shopping lists that adapt to a user's isolated kitchen stock.

## Not intended for

* Personalized medical nutrition therapy or clinical dietary prescriptions.
* **High-Risk Populations:** People with diabetes, kidney disease, active or historical eating disorders, pregnancy, lactation, or severe metabolic conditions where macronutrient and micronutrient targets must be exclusively set by a qualified clinician.
* Children, pediatric nutrition, or infant feeding.
* Prescribing weight loss or weight gain trajectories.
* Designing severe calorie-restriction protocols below healthy metabolic maintenance levels.
* Automating absolute medical safety for severe anaphylactic allergens.

## Inputs

| Input | Type | Source |
| --- | --- | --- |
| Meal | `{food_name: grams}` dict | UI / notebook |
| Multiple meals | list of meals | UI / notebook |
| Profile (optional) | `(age, sex, activity)` | UI sidebar |
| Pantry Inventory | Comma-separated text input string | UI Step 3 |
| Dietary Exclusions (Stretch) | `allergens` array, `diet_pref` string | UI Inputs |

## Outputs

| Output | Notes |
| --- | --- |
| Per-meal totals (7 nutrients) | grams + kcal + mg sodium |
| Per-day totals | sum across meals |
| Per-nutrient ratios | actual / goal; +inf when goal == 0 |
| Coach message | templated string; *always* includes the repository disclaimer |
| Local AI Grocery List & Meals | Markdown list with explicit culinary justifications; *always* includes the repository disclaimer |

## Data sources

* **Live:** USDA FoodData Central (FDC) — public, free, API-keyed. Data quality varies: Foundation foods are highest fidelity, Branded foods are self-reported by manufacturers and frequently incomplete.
* **Offline fallback:** ~30 hand-curated foods in `data/synthetic_foods.json`. Values are illustrative averages inspired by USDA Foundation foods. Not for clinical use.
* **Generative Text Engine:** Local `llama3.2:latest` weights (approx. 2.0 GB 3B parameter model) run completely offline via Ollama's local port `11434`.

## Default daily targets

The `default_goals()` function returns very rough adult averages adapted from the US Dietary Guidelines for Americans. Activity and sex apply crude multipliers. **These are not personalized.** They are wrong for many real users.

| Nutrient | Rough adult target | Notes |
| --- | --- | --- |
| Calories | 2000 kcal | x0.9–1.3 by activity, x0.9–1.1 by sex |
| Protein | 60 g | scales with activity / sex |
| Carbohydrate | 275 g | scales with activity / sex |
| Fat | 70 g | scales with activity / sex |
| Fiber | 28 g | fixed |
| Sugar (added) | 50 g | **upper bound**, not a target |
| Sodium | 2300 mg | **upper bound**, not a target |

## Failure modes & mitigations

| Failure | What happens | Mitigation |
| --- | --- | --- |
| USDA API down / no key | Network call fails | Synthetic fallback returns same shape |
| Food not in either source | All-zero macros returned | UI surfaces a raw totals table |
| USDA rate limit (DEMO_KEY) | 429 after ~30 calls | On-disk cache implemented in `usda_cache.json` |
| Garbage user input | Skipped, no contribution | Sanitized and tested in backend suite |
| Ollama background service offline | API request timeout / connection exception | Try/catch block intercepts failure and bubbles a clear setup warning to UI |
| LLM Hallucinated Ingredients | AI suggests unowned foods or impossible recipes | System prompt hardens restrictions; API `temperature` dropped to `0.3` to suppress creativity |

## Known limitations

* **No Multi-Agent Medical Verification:** The local model does not check output items against an external biochemical database; it relies entirely on internal parameter weights bounded by system prompt instructions.
* **No Portion Sizes on Inputs:** The user must supply grams. "One slice of pizza" -> grams conversion is a stretch goal, not shipped.
* **No Micronutrients:** Vitamins and minerals (other than sodium) are not surfaced to keep visualizations clean and metrics safe from misinterpretation.
* **No Personalization:** Targets do not adjust for height, weight, medical conditions, medications, or specific athletic training loads.

## Ethical considerations & Health Boundaries

### 1. Eating Disorders & Caloric Tracking

Dietary monitoring tools can exacerbate or trigger obsessive behaviors or clinical anxiety around food intake. The app must not be used by, or marketed to, individuals with a history of eating disorders. To mitigate tracking fixation:

* The interface actively minimizes moralizing syntax (avoiding terms like "bad food", "junk food", or "cheat meals").
* The UI carries a mandatory, highly visible persistent disclaimer banner emphasizing its boundaries as an educational sandbox rather than a restrictive weight-management application.
* The app completely refrains from tracking, processing, or visualizing total body weight or body composition changes.

### 2. Clinical Medical Scenarios (Diabetes & Pregnancy)

In medical conditions like diabetes (Type 1 and Type 2) or pregnancy, blood glucose control, hormonal fluctuations, and fetal development demands introduce volatile nutritional rules. For instance, a diabetic user needs highly specific insulin-to-carbohydrate tracking, and a pregnant user requires elevated protein, micronutrient targets, and stringent food safety constraints (e.g., avoiding unpasteurized or raw foods).

* **What the app does NOT do:** The application does not calculate dynamic carbohydrate exchanges, glycemic index loads, gestational macro scaling, or food-borne pathogen risks.
* **Why this matters:** Automating advice for clinical scenarios without personalized biochemical monitoring risks dangerous metabolic events (like hypoglycemia) or critical nutritional deficiencies. The app mitigates this by completely locking baseline calculations to general population guidelines and forcing structural warnings that require clinicians for edge cases.

### 3. Allergen and Restriction Constraints

When handling filters for severe allergens, vegan/vegetarian lifestyles, or religious requirements (Halal/Kosher):

* Hardcoded rule filters are vulnerable to database matching errors or missing component lists (especially within branded foods from the USDA API).
* The app addresses this by routing dietary constraints directly into the system prompt of the local LLM at a lowered temperature setting. While highly effective at filtering out large categories (e.g., dropping dairy or non-halal options), users with life-threatening anaphylactic sensitivities must never rely on generative text outputs as an absolute safety barrier.

## Maintenance

This card is a starting point. Interns are expected to:

* Update the **Known limitations** section as they expand prompting architecture or introduce new models.
* Append validation tables if comparing local Llama outputs against a curated, clinical recipe directory.

---

**This card is part of an educational project. This is not medical advice and not a diet plan.**