"""Analysis overview page."""

from __future__ import annotations

import streamlit as st
import pandas as pd

from around_globe.analysis import (
    get_algorithmic_overview,
    get_data_quality_summary,
    load_statistical_dataset,
)
from around_globe.ui.components.metrics import display_metric_row
from around_globe.ui.components.tables import display_dataframe

from around_globe.config import (
    ENABLE_ANALYSIS,
    ENABLE_DEBUG_PANEL,
    ENABLE_LEADERBOARD,
)

from around_globe.ui.components.charts import (
    display_bar_chart,
    display_donut_chart,
    COLORS,
)

def render() -> None:
    """Render the analysis overview."""

    st.title("Analysis Overview")

    st.markdown(
        """
        This section evaluates the Around the Globe question-generation
        system and, separately, the performance of human players.

        The algorithmic analysis uses the validated statistical question
        dataset. Human-performance analysis uses the empirical
        `quiz_responses.csv` dataset collected during actual gameplay.
        """
    )

    try:
        df = load_statistical_dataset()
    except FileNotFoundError as exc:
        st.error(str(exc))
        return

    quality = get_data_quality_summary(df)
    overview = get_algorithmic_overview(df)

    st.subheader("Dataset")

    display_metric_row(
        [
            ("Generated questions", quality["rows"]),
            ("Question types", quality["question_types"]),
            ("Difficulty levels", quality["difficulty_levels"]),
            ("Target countries", quality["unique_target_countries"]),
        ]
    )

    st.subheader("Dataset composition")

    question_type_counts = (
        df.groupby("question_type")
        .size()
        .reset_index(name="questions")
        .sort_values("questions", ascending=False)
    )

    display_bar_chart(
        question_type_counts,
        x="question_type",
        y="questions",
        title="Generated questions by question type",
        x_label="Question type",
        y_label="Number of questions",
        hover_data=["questions"],
        height=500,
    )

    st.divider()

    st.subheader("Algorithmic difficulty")

    display_metric_row(
        [
            (
                "Similarity ordering",
                f"{overview['similarity_ordering_success']}/"
                f"{overview['similarity_ordering_total']}",
            ),
            (
                "Similarity tests significant",
                f"{overview['similarity_significant_fdr']}/"
                f"{overview['similarity_significant_total']}",
            ),
            (
                "Ranking ordering",
                f"{overview['ranking_ordering_success']}/"
                f"{overview['ranking_ordering_total']}",
            ),
            (
                "Ranking tests significant",
                f"{overview['ranking_significant_fdr']}/"
                f"{overview['ranking_significant_total']}",
            ),
        ]
    )

    st.subheader("Algorithmic validation at a glance")

    validation_df = pd.DataFrame(
        {
            "Validation": [
                "Similarity ordering",
                "Similarity significance",
                "Ranking ordering",
                "Ranking significance",
            ],
            "Successful": [
                overview["similarity_ordering_success"],
                overview["similarity_significant_fdr"],
                overview["ranking_ordering_success"],
                overview["ranking_significant_fdr"],
            ],
            "Total": [
                overview["similarity_ordering_total"],
                overview["similarity_significant_total"],
                overview["ranking_ordering_total"],
                overview["ranking_significant_total"],
            ],
        }
    )

    validation_df["Failed"] = (
        validation_df["Total"]
        - validation_df["Successful"]
    )

    validation_long = validation_df.melt(
        id_vars="Validation",
        value_vars=["Successful", "Failed"],
        var_name="Status",
        value_name="Count",
    )

    display_bar_chart(
        validation_long,
        x="Validation",
        y="Count",
        color="Status",
        title="Algorithmic validation results",
        x_label="Validation criterion",
        y_label="Number of question types",
        color_map={
            "Successful": COLORS["green"],
            "Failed": COLORS["vermillion"],
        },
        height=450,
    )

    st.markdown(
        """
        **Interpretation**

        The similarity-based generators establish the intended
        Easy < Medium < Hard ordering for all seven similarity-based
        question types.

        The ranking-based generators establish the intended
        Easy > Medium > Hard ordering for four of the five ranking
        question types. `life_expectancy_ranking` is the important
        exception.
        """
    )

    st.divider()

    st.subheader("Calibration")

    calibration = overview["calibration"]

    display_metric_row(
        [
            (
                "Valid similarity observations",
                calibration["valid_questions"],
            ),
            (
                "Within ±0.10 target",
                calibration["achieved_questions"],
            ),
            (
                "Achievement rate",
                (
                    f"{calibration['achievement_rate']:.1%}"
                    if calibration["valid_questions"]
                    else "—"
                ),
            ),
        ]
    )

    calibration_chart = pd.DataFrame(
        {
            "Status": [
                "Within ±0.10 target",
                "Outside ±0.10 target",
            ],
            "Questions": [
                calibration["achieved_questions"],
                (
                    calibration["valid_questions"]
                    - calibration["achieved_questions"]
                ),
            ],
        }
    )

    display_donut_chart(
        calibration_chart,
        names="Status",
        values="Questions",
        title="Similarity-target achievement",
        color_map={
            "Within ±0.10 target": COLORS["green"],
            "Outside ±0.10 target": COLORS["vermillion"],
        },
    )

    st.info(
        """
        The generator successfully creates relative difficulty
        separation, but the Medium and Hard similarity levels are
        substantially below their intended absolute targets of
        0.50 and 0.85.
        """
    )

    st.divider()

    st.subheader("Validation status")

    display_dataframe(
        pd.DataFrame(
            {
                "Validation": [
                    "Question count",
                    "Difficulty labels",
                    "Duplicate question IDs",
                    "Target-country resolution",
                ],
                "Status": [
                    "PASS"
                    if quality["rows"] == 7800
                    else "CHECK",
                    "PASS"
                    if quality["difficulty_label_match_rate"] == 1
                    else "CHECK",
                    "PASS"
                    if quality["duplicate_question_ids"] == 0
                    else "CHECK",
                    (
                        f"{quality['resolved_targets']}/"
                        f"{quality['rows']} resolved"
                    ),
                ],
            }
        ),
        hide_index=True,
    )