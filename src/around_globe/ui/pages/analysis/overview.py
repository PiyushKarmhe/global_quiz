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

    st.subheader(
        "Explore"
    )

    nav_col1, nav_col2 = st.columns(2)

    with nav_col1:

        if ENABLE_LEADERBOARD:

            if st.button(
                "🏆 Leaderboard",
                width="stretch",
            ):

                st.session_state.current_page = (
                    "leaderboard"
                )

                st.session_state.show_leaderboard = (
                    True
                )

                st.rerun()

    with nav_col2:

        if ENABLE_ANALYSIS:

            if st.button(
                "📊 Analysis",
                width="stretch",
            ):

                st.session_state.current_page = (
                    "analysis"
                )

                st.session_state.show_analysis = (
                    True
                )

                st.rerun()
