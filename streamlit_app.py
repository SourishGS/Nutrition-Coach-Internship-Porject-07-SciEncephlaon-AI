"""
Streamlit demo for the Nutrition Coach.

Run from the repo root:

    streamlit run 07_nutrition_coach/app/streamlit_app.py

UI shape
--------
- Sidebar: not-a-diet-plan banner, mode toggle (live USDA vs offline),
  custom target goal overrides, model card / README links, 
  and the persistent disclaimer.
- Main: multi-row meal builder (food name + grams), optional profile
  (age / sex / activity) or manual macro adjustment override.
- Output: macro radar (actual vs goal), per-nutrient gauges, raw totals
  table, and a templated coach message — always with the disclaimer.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Make ``src`` and ``data`` importable when the app is launched from anywhere.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from data.loader import list_known_foods  # noqa: E402
from src.api_client import USDAClient  # noqa: E402
from src.pipeline import (  # noqa: E402
    DISCLAIMER,
    aggregate_day,
    coach_message,
    compare_to_goals,
    default_goals,
    generate_grocery_list,
)

# Premium Theme Palette definitions
NUTRIENT_COLORS = {
    "kcal": "#2E7D32",       # Forest Green
    "protein_g": "#4CAF50",   # Medium Green
    "carbs_g": "#81C784",     # Light Sage Green
    "fat_g": "#A5D6A7",       # Pale Mint Green
    "fiber_g": "#C8E6C9",     # Soft Mint
    "sugar_g": "#E8F5E9",     # Very Pale Green
    "sodium_mg": "#A5D6A7",   # Pale Mint Green
}

NUTRIENT_LABELS = {
    "kcal": "Calories (kcal)",
    "protein_g": "Protein (g)",
    "carbs_g": "Carbs (g)",
    "fat_g": "Fat (g)",
    "fiber_g": "Fiber (g)",
    "sugar_g": "Sugar (g)",
    "sodium_mg": "Sodium (mg)",
}


def _meal_editor() -> dict[str, float]:
    """Render the dynamic meal builder list allowing additions and selection deletions."""
    known = list_known_foods()
    
    default_rows = [
        {"food": "oatmeal", "grams": 80},
        {"food": "banana", "grams": 120},
        {"food": "peanut butter", "grams": 15},
        {"food": "chicken breast", "grams": 150},
        {"food": "brown rice", "grams": 150},
        {"food": "broccoli", "grams": 80},
    ]
    
    edited = st.data_editor(
        default_rows,
        num_rows="dynamic",  # Unlocks left-side checkboxes to batch delete rows cleanly
        column_config={
            "food": st.column_config.SelectboxColumn(
                "Food", options=known, required=True, width="medium"
            ),
            "grams": st.column_config.NumberColumn(
                "Grams", min_value=0, step=10, required=True, width="small"
            ),
        },
        use_container_width=True,
        key="meal_editor",
    )
    
    meal: dict[str, float] = {}
    edited_df = pd.DataFrame(edited) if isinstance(edited, list) else edited
    
    for _, row in edited_df.iterrows():
        food = (row.get("food") or "").strip().lower()
        grams = row.get("grams")
        if not food or grams is None:
            continue
        meal[food] = meal.get(food, 0.0) + float(grams)
    return meal


def _render_radar(actual: dict[str, float], goals: dict[str, float]) -> None:
    """Macro radar (actual vs goal) styled in Green and White."""
    from pyecharts import options as opts
    from pyecharts.charts import Radar
    import streamlit.components.v1 as components

    indicators = [
        opts.RadarIndicatorItem(
            name=NUTRIENT_LABELS[k], max_=max(goals[k] * 1.5, 1.0)
        )
        for k in goals
    ]
    actual_series = [round(actual.get(k, 0.0), 2) for k in goals]
    goal_series = [round(goals[k], 2) for k in goals]

    radar = (
        Radar(init_opts=opts.InitOpts(width="650px", height="500px", bg_color="transparent"))
        .add_schema(
            schema=indicators,
            textstyle_opts=opts.TextStyleOpts(color="#0D3311", font_family="Helvetica Neue, Arial"),
            splitline_opt=opts.SplitLineOpts(is_show=True, linestyle_opts=opts.LineStyleOpts(color="rgba(46, 125, 50, 0.15)")),
            splitarea_opt=opts.SplitAreaOpts(is_show=True, areastyle_opts=opts.AreaStyleOpts(color=["rgba(255,255,255,0.15)", "rgba(255,255,255,0.05)"]))
        )
        .add(
            "Today",
            [actual_series],
            color="#2E7D32",
            areastyle_opts=opts.AreaStyleOpts(opacity=0.35, color="#4CAF50"),
        )
        .add(
            "Daily goal",
            [goal_series],
            color="rgba(46, 125, 50, 0.4)",
            areastyle_opts=opts.AreaStyleOpts(opacity=0.05, color="#A5D6A7"),
        )
        .set_global_opts(
            title_opts=opts.TitleOpts(title="Macros — actual vs daily goal", title_textstyle_opts=opts.TextStyleOpts(color="#0D3311", font_family="Helvetica Neue, Arial")),
            legend_opts=opts.LegendOpts(pos_bottom="0%", textstyle_opts=opts.TextStyleOpts(color="#0D3311")),
        )
    )
    components.html(radar.render_embed(), height=540, scrolling=False)


def _render_gauges(ratios: dict[str, float]) -> None:
    """One gauge per nutrient showing percent of daily target, themed in premium minimalist glass tracks."""
    from pyecharts import options as opts
    from pyecharts.charts import Gauge
    import streamlit.components.v1 as components

    cols = st.columns(3)
    for i, (k, r) in enumerate(ratios.items()):
        if r == float("inf"):
            display_pct = 200
        else:
            display_pct = round(min(r * 100, 200), 1)
            
        # Determine performance color indicator line
        progress_color = "#2E7D32" if 90 <= display_pct <= 110 else "#4CAF50" if display_pct < 90 else "#81C784"

        gauge = (
            Gauge(init_opts=opts.InitOpts(width="320px", height="260px", bg_color="transparent"))
            .add(
                NUTRIENT_LABELS[k],
                [(NUTRIENT_LABELS[k], display_pct)],
                max_=200,
                start_angle=210,
                end_angle=-30,
                # Clean, thin luxury track layout with active color filling up
                axisline_opts=opts.AxisLineOpts(
                    linestyle_opts=opts.LineStyleOpts(
                        color=[
                            (display_pct / 200.0 if display_pct <= 200 else 1.0, progress_color),
                            (1.0, "rgba(255, 255, 255, 0.35)"), 
                        ],
                        width=8,
                    )
                ),
                pointer={"width": 3, "length": "75.5%", "itemStyle": {"color": "#0D3311"}},
                title_label_opts=opts.GaugeTitleOpts(offset_center=["0%", "30%"], color="#0D3311"),
                detail_label_opts=opts.GaugeDetailOpts(
                    offset_center=["0%", "65%"], 
                    color="#061F08", 
                    formatter="{value}%",
                    font_size=20,
                    font_weight="bold"
                )
            )
            .set_global_opts(
                title_opts=opts.TitleOpts(
                    title=NUTRIENT_LABELS[k], 
                    title_textstyle_opts=opts.TextStyleOpts(color="#0D3311", font_size=15, font_family="Helvetica Neue, Arial")
                )
            )
        )
        with cols[i % 3]:
            components.html(gauge.render_embed(), height=290, scrolling=False)


def main() -> None:
    st.set_page_config(
        page_title="Nutrition Coach",
        page_icon=":green_salad:",
        layout="wide",
    )

    # Premium High-End Glassmorphism & Motion Theme (With Fixed Structural Scope Isolation)
    st.markdown(
        """
        <style>
        @keyframes auroraMove {
            0% { background-position: 0% 50%; }
            50% { background-position: 100% 50%; }
            100% { background-position: 0% 50%; }
        }

        .stApp {
            background: linear-gradient(135deg, #C8E6C9, #A5D6A7, #81C784, #A5D6A7) !important;
            background-size: 300% 300% !important;
            animation: auroraMove 16s ease infinite !important;
            background-attachment: fixed !important;
        }

        /* Pure Glassmorphic Containers: inputs, cards, containers */
        div[data-testid="stForm"], 
        div.stTextArea textarea, 
        div.stSelectbox div[data-baseweb="select"],
        div.stNumberInput input {
            background: rgba(255, 255, 255, 0.42) !important;
            backdrop-filter: blur(24px) saturate(200%) !important;
            -webkit-backdrop-filter: blur(24px) saturate(200%) !important;
            border: 1.5px solid rgba(255, 255, 255, 0.7) !important;
            border-radius: 16px !important;
            box-shadow: 0 10px 40px rgba(13, 51, 17, 0.06) !important;
            color: #0D3311 !important;
            transition: transform 0.4s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.4s ease !important;
        }
        
        /* Remove text shadows and add premium light aura glow on component focus */
        div.stTextArea textarea:focus, div.stNumberInput input:focus {
            transform: translateY(-2px) !important;
            box-shadow: 0 0 20px rgba(255, 255, 255, 0.75) !important;
            border-color: rgba(255, 255, 255, 0.95) !important;
        }

        /* Force Data Editor structure to be fully floating glass */
        div[data-testid="stDataEditor"], div[data-testid="stDataEditor"] > div {
            background: rgba(255, 255, 255, 0.42) !important;
            backdrop-filter: blur(24px) saturate(200%) !important;
            -webkit-backdrop-filter: blur(24px) saturate(200%) !important;
            border: 1.5px solid rgba(255, 255, 255, 0.7) !important;
            border-radius: 16px !important;
            box-shadow: 0 10px 40px rgba(13, 51, 17, 0.06) !important;
        }
        
        /* Strip default heavy inner block grids/headers of data editor table */
        div[data-testid="stDataEditor"] [role="grid"],
        div[data-testid="stDataEditor"] [role="columnheader"],
        div[data-testid="stDataEditor"] [role="gridcell"] {
            background-color: transparent !important;
            background: transparent !important;
            border-color: rgba(46, 125, 50, 0.12) !important;
            color: #061F08 !important;
        }

        /* Interactive micro-lifts on parent wrappers */
        div[data-testid="stForm"]:hover, div[data-testid="stDataEditor"]:hover {
            transform: translateY(-2px) !important;
            box-shadow: 0 15px 45px rgba(13, 51, 17, 0.12) !important;
        }

        /* Glassmorphic Sidebar wrapper panel */
        [data-testid="stSidebar"] {
            background: rgba(255, 255, 255, 0.22) !important;
            backdrop-filter: blur(30px) saturate(170%) !important;
            -webkit-backdrop-filter: blur(30px) saturate(170%) !important;
            border-right: 1.5px solid rgba(255, 255, 255, 0.45) !important;
        }

        /* Floating Interactive Primary Buttons */
        div.stButton > button:first-child {
            background: linear-gradient(135deg, rgba(76, 175, 80, 0.85) 0%, rgba(46, 125, 50, 0.9) 100%) !important;
            backdrop-filter: blur(8px) !important;
            -webkit-backdrop-filter: blur(8px) !important;
            color: white !important;
            border-radius: 10px !important;
            border: 1.5px solid rgba(255, 255, 255, 0.45) !important;
            box-shadow: 0 6px 20px rgba(46, 125, 50, 0.35) !important;
            font-weight: 700 !important;
            letter-spacing: 0.5px !important;
            transition: all 0.4s cubic-bezier(0.16, 1, 0.3, 1) !important;
        }
        div.stButton > button:first-child:hover {
            background: linear-gradient(135deg, rgba(102, 187, 106, 0.95) 0%, rgba(27, 94, 32, 0.95) 100%) !important;
            box-shadow: 0 12px 32px rgba(27, 94, 32, 0.55) !important;
            transform: translateY(-3px);
        }

        /* Floating Interactive Secondary Lens Buttons */
        div.stButton > button[kind="secondary"] {
            background: rgba(255, 255, 255, 0.45) !important;
            backdrop-filter: blur(8px) !important;
            -webkit-backdrop-filter: blur(8px) !important;
            color: #0D3311 !important;
            border: 2px solid rgba(255, 255, 255, 0.8) !important;
            border-radius: 10px !important;
            font-weight: 700 !important;
            transition: all 0.4s cubic-bezier(0.16, 1, 0.3, 1) !important;
            box-shadow: 0 4px 15px rgba(0, 0, 0, 0.03) !important;
        }
        div.stButton > button[kind="secondary"]:hover {
            background: rgba(255, 255, 255, 0.75) !important;
            border: 2px solid #2E7D32 !important;
            transform: translateY(-2px);
            box-shadow: 0 8px 20px rgba(46, 125, 50, 0.12) !important;
        }

        /* Premium Floating Notification Cards */
        div[data-testid="stNotification"] {
            background: rgba(255, 255, 255, 0.55) !important;
            backdrop-filter: blur(16px) !important;
            -webkit-backdrop-filter: blur(16px) !important;
            border: 1.5px solid rgba(255, 255, 255, 0.7) !important;
            border-left: 10px solid #1B5E20 !important;
            border-radius: 12px !important;
        }

        /* Typography Structural Color Balancing (EXCLUDING STREAMLIT INTERNAL ICON HOOKS) */
        h1, h2, h3 {
            color: #061F08 !important; 
            font-weight: 800 !important;
            font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif !important;
        }
        
        /* Targeted content block label controls to avoid breaking structural icons */
        .stMarkdown p, .stMarkdown span, label, div[data-testid="stWidgetLabel"] p {
            color: #0D3311 !important; 
            font-weight: 700 !important;
            font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif !important;
        }

        /* FIXED: Protects internal icon font classes from being overwritten by general rules */
        span[class*="Icon"], button[data-testid="stSidebarCollapseButton"] span {
            font-family: inherit !important;
            color: inherit !important;
        }
        
        input, textarea {
            color: #061F08 !important;
            font-weight: 600 !important;
        }
        </style>
        """,
        unsafe_allow_html=True
    )

    with st.sidebar:
        st.markdown("### Nutrition Coach")
        st.markdown("**SciEncephalon AI · Intern Project 07**")
        st.markdown("---")
        st.warning(
            "**This is not medical advice. This is not a diet plan.** "
            "Educational explorer only. Daily targets are general adult "
            "averages and are not appropriate for users with diabetes, "
            "eating-disorder history, pregnancy, kidney disease, or other "
            "medical conditions."
        )
        st.markdown("---")

        st.markdown("**Mode**")
        offline = st.toggle(
            "Offline (synthetic foods only)",
            value=True,
            help="Off = query USDA live. On = use synthetic foods."
        )

        st.markdown("---")
        
        # FEATURE UPDATE: Split Architecture for Dynamic vs Manual Goal Assignment
        st.markdown("**Target Intake Rules**")
        override_goals = st.toggle(
            "Enable Custom Goals Overrides",
            value=False,
            help="Toggle on to override default profile formulas with specific targets."
        )
        
        if override_goals:
            st.markdown("#### Custom Target Overrides")
            custom_kcal = st.number_input("Calories (kcal)", 100, 10000, value=2000, step=50)
            custom_protein = st.number_input("Protein (g)", 0, 500, value=140, step=5)
            custom_carbs = st.number_input("Carbs (g)", 0, 1000, value=225, step=5)
            custom_fat = st.number_input("Fat (g)", 0, 400, value=65, step=5)
            custom_fiber = st.number_input("Fiber (g)", 0, 150, value=30, step=1)
            custom_sugar = st.number_input("Sugar Max (g)", 0, 500, value=50, step=5)
            custom_sodium = st.number_input("Sodium Max (mg)", 0, 15000, value=2300, step=100)
            
            # Map into structure consumed by pipeline logic
            goals = {
                "kcal": float(custom_kcal),
                "protein_g": float(custom_protein),
                "carbs_g": float(custom_carbs),
                "fat_g": float(custom_fat),
                "fiber_g": float(custom_fiber),
                "sugar_g": float(custom_sugar),
                "sodium_mg": float(custom_sodium),
            }
        else:
            st.markdown("**Profile (optional)**")
            age = st.number_input("Age", 10, 90, value=30, step=1)
            sex = st.selectbox("Sex (for rough targets)", ["any", "male", "female"])
            activity = st.selectbox(
                "Activity level", ["sedentary", "light", "moderate", "active"], index=2
            )
            # Run background demographic calculation formulas
            goals = default_goals(age=age, sex=sex, activity=activity)

        st.markdown("---")
        st.markdown("**Resources**")
        st.markdown(
            "- [Model card](../model_card.md)\n"
            "- [README](../README.md)\n"
            "- [USDA FoodData Central](https://fdc.nal.usda.gov/)"
        )

    st.title("Nutrition Coach")
    st.caption("Build a meal, compare the macros against rough daily targets, and see a templated coach note. This is not medical advice and not a diet plan.")

    st.subheader("Step 1 — Build a meal")
    meal = _meal_editor()

    st.subheader("Step 2 — Add another meal (optional)")
    extra_text = st.text_area(
        "Free-form extras (one per line, format: `food: grams`)",
        value="apple: 150\nalmonds: 20",
    )
    extras: dict[str, float] = {}
    for line in extra_text.splitlines():
        if ":" not in line:
            continue
        name, _, grams_s = line.partition(":")
        try:
            extras[name.strip().lower()] = float(grams_s.strip())
        except ValueError:
            continue

    if st.button("Analyze day", type="primary"):
        client = USDAClient(offline=offline)
        day_totals = aggregate_day([meal, extras], client=client)
        ratios = compare_to_goals(day_totals, goals)

        st.markdown("### Day totals")
        df = pd.DataFrame(
            {
                "nutrient": [NUTRIENT_LABELS[k] for k in day_totals],
                "today": [day_totals[k] for k in day_totals],
                "goal": [goals[k] for k in day_totals],
                "ratio (today / goal)": [
                    "+inf" if r == float("inf") else round(r, 2)
                    for r in (ratios[k] for k in day_totals)
                ],
            }
        )
        st.dataframe(df, use_container_width=True, hide_index=True)

        st.markdown("### Macro radar")
        _render_radar(day_totals, goals)

        st.markdown("### Per-nutrient gauges (% of daily target)")
        _render_gauges(ratios)

        st.markdown("### Coach note")
        st.info(coach_message(day_totals, goals))

        st.markdown("---")
        st.markdown(f":warning: **Disclaimer.** {DISCLAIMER}")

    # Step 3 — Grocery List Builder with Interactive Edge-Case Constraint Handling
    st.markdown("---")
    st.subheader("Step 3 — Grocery List Builder")
    st.caption("Tell the local AI what you already have and any allergies, and it will build a filtered shopping list.")
    
    pantry_input = st.text_area(
        "Pantry Inventory (comma-separated)", 
        value="olive oil, white rice, salt, black pepper",
        key="pantry_input_field"
    )

    col1, col2 = st.columns(2)
    with col1:
        user_allergens = st.multiselect(
            "Allergies / Exclusions", 
            ["Dairy", "Nuts", "Gluten", "Shellfish", "Soy", "Eggs"]
        )
    with col2:
        user_diet = st.selectbox(
            "Dietary Patterns", 
            ["Standard", "Vegetarian", "Vegan", "Halal", "Kosher"]
        )

    if st.button("Generate Shopping List", type="secondary"):
        pantry_items = [item.strip() for item in pantry_input.split(",") if item.strip()]
        
        with st.spinner("Consulting local Llama 3.2 with strict constraints..."):
            shopping_list = generate_grocery_list(
                goals=goals, 
                pantry_items=pantry_items, 
                allergens=user_allergens, 
                diet_pref=user_diet
            )
            st.success("List generated successfully with your restrictions applied!")
            st.markdown(shopping_list)


if __name__ == "__main__":
    main()