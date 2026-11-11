"""
Analysis dashboard routing.
"""

from __future__ import annotations

import streamlit as st

from around_globe.ui.pages.analysis import (
    algorithmic_ranking,
    algorithmic_similarity,
    calibration,
    data_quality,
    human_hypothesis_tests,
    human_performance,
    item_analysis,
    overview,
    question_type_analysis,
)


ANALYSIS_PAGES = {
    "Overview": overview.render,
    "Data Quality": data_quality.render,
    "Algorithmic Difficulty — Similarity": (
        algorithmic_similarity.render
    ),
    "Algorithmic Difficulty — Ranking": (
        algorithmic_ranking.render
    ),
    "Target Calibration": calibration.render,
    "Human Performance": human_performance.render,
    "Human Hypothesis Testing": (
        human_hypothesis_tests.render
    ),
    "Question-Type Analysis": (
        question_type_analysis.render
    ),
    "Item Analysis": item_analysis.render,
}


def render() -> None:
    """
    Render the Analysis dashboard and its sub-navigation.
    """

    st.markdown(
        "# 📊 Analysis"
    )

    st.markdown(
        "Algorithmic and empirical evaluation of "
        "the Around the Globe Quiz."
    )

    st.divider()

    selected_page = st.radio(
        "Analysis section",
        options=list(
            ANALYSIS_PAGES.keys()
        ),
        horizontal=True,
        label_visibility="collapsed",
    )

    st.divider()

    ANALYSIS_PAGES[
        selected_page
    ]()

    st.divider()

    if st.button(
        "← Back to Home",
        width="stretch",
    ):

        st.session_state.current_page = (
            "home"
        )

        st.session_state.show_analysis = (
            False
        )

        st.rerun()