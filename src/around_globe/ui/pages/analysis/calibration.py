"""
Similarity target calibration analysis.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from around_globe.analysis import (
    get_calibration_overall,
    get_calibration_results,
    load_statistical_dataset,
)
from around_globe.ui.components.charts import (
    COLORS,
    DIFFICULTY_COLORS,
    display_bar_chart,
    display_donut_chart,
    display_line_chart,
    display_scatter_chart,
)
from around_globe.ui.components.metrics import display_metric_row
from around_globe.ui.components.tables import display_dataframe


def render() -> None:
    """Render similarity calibration analysis."""

    st.title("Target Calibration")

    st.markdown(
        """
        The generator defines the intended similarity targets as:

        - **Easy = 0.15**
        - **Medium = 0.50**
        - **Hard = 0.85**

        with a tolerance of **±0.10**.

        This analysis distinguishes absolute calibration from the
        relative difficulty ordering.
        """
    )

    try:
        df = load_statistical_dataset()
    except FileNotFoundError as exc:
        st.error(str(exc))
        return

    overall = get_calibration_overall(df)
    results = get_calibration_results(df)

    # ------------------------------------------------------------------
    # Summary metrics
    # ------------------------------------------------------------------

    display_metric_row(
        [
            (
                "Valid similarity observations",
                overall["valid_questions"],
            ),
            (
                "Within ±0.10",
                overall["achieved_questions"],
            ),
            (
                "Achievement rate",
                (
                    f"{overall['achievement_rate']:.1%}"
                    if overall["valid_questions"]
                    else "—"
                ),
            ),
        ]
    )

    # ------------------------------------------------------------------
    # Achievement donut
    # ------------------------------------------------------------------

    achievement_chart = pd.DataFrame(
        {
            "Status": [
                "Within ±0.10",
                "Outside ±0.10",
            ],
            "Questions": [
                overall["achieved_questions"],
                (
                    overall["valid_questions"]
                    - overall["achieved_questions"]
                ),
            ],
        }
    )

    display_donut_chart(
        achievement_chart,
        names="Status",
        values="Questions",
        title="Similarity-target achievement",
        color_map={
            "Within ±0.10": COLORS["green"],
            "Outside ±0.10": COLORS["vermillion"],
        },
    )

    # ------------------------------------------------------------------
    # Observed vs target
    # ------------------------------------------------------------------

    st.subheader("Observed vs intended targets")

    display_dataframe(
        results[
            [
                "question_type",
                "requested_difficulty",
                "n",
                "observed_mean",
                "target_similarity",
                "mean_error",
                "mean_absolute_error",
                "within_0_10_tolerance",
            ]
        ],
        hide_index=True,
        column_config={
            "observed_mean": st.column_config.NumberColumn(
                "Observed mean",
                format="%.3f",
            ),
            "target_similarity": st.column_config.NumberColumn(
                "Target",
                format="%.2f",
            ),
            "mean_error": st.column_config.NumberColumn(
                "Mean error",
                format="%.3f",
            ),
            "mean_absolute_error": st.column_config.NumberColumn(
                "Absolute error",
                format="%.3f",
            ),
        },
    )

    # ------------------------------------------------------------------
    # Chart 1: observed vs target
    # ------------------------------------------------------------------

    target_chart = results[
        [
            "question_type",
            "requested_difficulty",
            "observed_mean",
            "target_similarity",
        ]
    ].copy()

    target_long = target_chart.melt(
        id_vars=[
            "question_type",
            "requested_difficulty",
        ],
        value_vars=[
            "observed_mean",
            "target_similarity",
        ],
        var_name="measure",
        value_name="similarity",
    )

    target_long["measure"] = target_long[
        "measure"
    ].map(
        {
            "observed_mean": "Observed",
            "target_similarity": "Target",
        }
    )

    display_bar_chart(
        target_long,
        x="question_type",
        y="similarity",
        color="measure",
        title="Observed similarity vs intended target",
        x_label="Question type",
        y_label="Similarity",
        color_map={
            "Observed": COLORS["blue"],
            "Target": COLORS["orange"],
        },
        hover_data=[
            "question_type",
            "requested_difficulty",
            "measure",
            "similarity",
        ],
        height=620,
    )

    # ------------------------------------------------------------------
    # Chart 2: calibration error
    # ------------------------------------------------------------------

    error_chart = results[
        [
            "question_type",
            "requested_difficulty",
            "mean_error",
        ]
    ].copy()

    error_chart["direction"] = error_chart[
        "mean_error"
    ].apply(
        lambda value: (
            "Below target"
            if value < 0
            else "At/above target"
        )
    )

    display_bar_chart(
        error_chart,
        x="question_type",
        y="mean_error",
        color="direction",
        title="Calibration error",
        x_label="Question type",
        y_label="Observed − target similarity",
        color_map={
            "Below target": COLORS["vermillion"],
            "At/above target": COLORS["green"],
        },
        hover_data=[
            "question_type",
            "requested_difficulty",
            "mean_error",
        ],
        height=600,
    )

    st.caption(
        """
        Negative values indicate that observed similarity is below
        the intended target. The larger the negative value, the greater
        the under-calibration.
        """
    )

    # ------------------------------------------------------------------
    # Chart 3: target vs observed scatter
    # ------------------------------------------------------------------

    scatter_data = results[
        [
            "question_type",
            "requested_difficulty",
            "observed_mean",
            "target_similarity",
            "mean_error",
        ]
    ].copy()

    display_scatter_chart(
        scatter_data,
        x="target_similarity",
        y="observed_mean",
        color="requested_difficulty",
        symbol="requested_difficulty",
        color_map=DIFFICULTY_COLORS,
        title="Calibration: target vs observed similarity",
        x_label="Intended target similarity",
        y_label="Observed mean similarity",
        hover_data=[
            "question_type",
            "requested_difficulty",
            "target_similarity",
            "observed_mean",
            "mean_error",
        ],
        height=560,
    )

    st.caption(
        """
        Perfect calibration would place observations on the
        diagonal target = observed line. Points below the ideal
        relationship indicate under-calibration.
        """
    )

    # ------------------------------------------------------------------
    # Chart 4: difficulty-level calibration
    # ------------------------------------------------------------------

    difficulty_summary = (
        results
        .groupby("requested_difficulty")
        .agg(
            observed_mean=("observed_mean", "mean"),
            target_similarity=(
                "target_similarity",
                "mean",
            ),
        )
        .reset_index()
    )

    difficulty_long = difficulty_summary.melt(
        id_vars="requested_difficulty",
        value_vars=[
            "observed_mean",
            "target_similarity",
        ],
        var_name="measure",
        value_name="similarity",
    )

    difficulty_long["measure"] = (
        difficulty_long["measure"]
        .map(
            {
                "observed_mean": "Observed",
                "target_similarity": "Target",
            }
        )
    )

    display_line_chart(
        difficulty_long,
        x="requested_difficulty",
        y="similarity",
        color="measure",
        title="Calibration across difficulty levels",
        x_label="Difficulty",
        y_label="Similarity",
        color_map={
            "Observed": COLORS["blue"],
            "Target": COLORS["orange"],
        },
        hover_data=[
            "requested_difficulty",
            "measure",
            "similarity",
        ],
        height=500,
    )

    # ------------------------------------------------------------------
    # Interpretation
    # ------------------------------------------------------------------

    st.subheader("Interpretation")

    st.info(
        """
        The Easy means are generally close to the intended 0.15
        target and fall within the ±0.10 tolerance.

        Medium and Hard questions are substantially below their
        intended targets. Medium similarity generally remains around
        0.12–0.19, while Hard similarity is approximately
        0.23–0.38.

        Therefore the generator currently demonstrates successful
        relative difficulty ordering but poor absolute calibration
        of the Medium and Hard similarity targets.
        """
    )

    st.subheader("Important distinction")

    st.markdown(
        """
        **Relative difficulty:** successful.

        The generator consistently makes distractors progressively
        more similar as requested difficulty increases.

        **Absolute calibration:** needs improvement.

        The numerical similarity scale does not currently reach the
        intended 0.50 and 0.85 Medium/Hard targets.
        """
    )