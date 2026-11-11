"""
Question-type analysis page.
"""

from __future__ import annotations

import streamlit as st

from around_globe.ui.layout import display_page_header


def render() -> None:
    """Render question-type performance analysis."""

    display_page_header(
        "🗂️ Question-Type Analysis",
        "Comparison of human performance across question types.",
    )

    st.info(
        "This page will compare accuracy and response time "
        "across the supported question types while accounting "
        "for repeated observations from players and sessions."
    )

    st.subheader("Planned measures")

    st.markdown(
        """
        - Accuracy by question type
        - Median response time by question type
        - Response-time distributions
        - Difficulty composition
        - Player/session dependence
        - Appropriate inferential comparisons
        """
    )