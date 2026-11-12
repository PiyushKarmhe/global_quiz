"""Similarity target calibration analysis."""

from __future__ import annotations

import streamlit as st

from around_globe.analysis import (
    get_calibration_overall,
    get_calibration_results,
    load_statistical_dataset,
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