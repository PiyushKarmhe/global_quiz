"""
Analysis overview page.
"""

from __future__ import annotations

import streamlit as st

from around_globe.ui.layout import display_page_header


def render() -> None:
    """Render the analysis overview page."""

    display_page_header(
        "📊 Analysis Overview",
        "Algorithmic and empirical evaluation of the quiz system.",
    )

    st.info(
        "The analysis dashboard is being built in stages. "
        "This page will contain the main findings, effect sizes, "
        "difficulty ordering and methodological limitations."
    )

    st.subheader("Analysis structure")

    st.markdown(
        """
        **Algorithmic validation**

        - Data quality
        - Algorithmic difficulty — similarity
        - Algorithmic difficulty — ranking
        - Target calibration

        **Human empirical validation**

        - Human performance
        - Human hypothesis testing
        - Question-type analysis
        - Item analysis
        """
    )

    st.divider()

    st.subheader("Current validation status")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            "Generated Questions",
            "7,800",
        )

    with col2:
        st.metric(
            "Question Types",
            "13",
        )

    with col3:
        st.metric(
            "Difficulty Levels",
            "3",
        )

    st.caption(
        "These values refer to the validated algorithmic "
        "question-generation dataset."
    )