"""
Data-quality analysis page.
"""

from __future__ import annotations

import streamlit as st

from around_globe.ui.layout import display_page_header


def render() -> None:
    """Render the data-quality analysis page."""

    display_page_header(
        "🔎 Data Quality",
        "Validation of the generated question dataset.",
    )

    st.info(
        "This page will display sample counts, missingness, "
        "duplicate-question diagnostics, question balance, "
        "target-country coverage and diagnostic consistency."
    )

    st.subheader("Planned diagnostics")

    st.markdown(
        """
        - Total generated questions
        - Counts by question type
        - Counts by difficulty
        - Question-type × difficulty balance
        - Missing-value diagnostics
        - Duplicate MCQ configurations
        - Target-country coverage
        - Target-country repetition
        - Diagnostic consistency
        """
    )