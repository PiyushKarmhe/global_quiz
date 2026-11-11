"""
Algorithmic similarity-based difficulty analysis page.
"""

from __future__ import annotations

import streamlit as st

from around_globe.ui.layout import display_page_header


def render() -> None:
    """Render similarity-based algorithmic validation."""

    display_page_header(
        "🧩 Algorithmic Difficulty — Similarity",
        "Statistical validation of similarity-based difficulty.",
    )

    st.info(
        "This page will reproduce the validated similarity-analysis "
        "results from the statistical validation dataset."
    )

    st.subheader("Statistical analysis")

    st.markdown(
        """
        - Descriptive statistics
        - Distribution visualisations
        - Brown–Forsythe / Levene variance testing
        - Welch ANOVA
        - Kruskal–Wallis test
        - Benjamini–Hochberg FDR correction
        - Holm-adjusted pairwise comparisons
        - Omega-squared effect sizes
        - Difficulty ordering
        """
    )