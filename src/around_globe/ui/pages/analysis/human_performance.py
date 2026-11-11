"""
Human-performance analysis page.
"""

from __future__ import annotations

import streamlit as st

from around_globe.ui.layout import display_page_header


def render() -> None:
    """Render human empirical performance analysis."""

    display_page_header(
        "👥 Human Performance",
        "Descriptive analysis of player responses.",
    )

    st.info(
        "Human-performance results will be calculated from "
        "quiz_responses.csv after sufficient player data "
        "has been collected."
    )

    st.subheader("Planned measures")

    st.markdown(
        """
        - Responses collected
        - Unique players
        - Overall accuracy
        - Accuracy by difficulty
        - Weighted score
        - Response time
        - Median response time
        - Response-time distribution
        - Confidence intervals
        """
    )