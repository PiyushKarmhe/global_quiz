"""
Algorithmic ranking-based difficulty analysis page.
"""

from __future__ import annotations

import streamlit as st

from around_globe.ui.layout import display_page_header


def render() -> None:
    """Render ranking-based algorithmic validation."""

    display_page_header(
        "📈 Algorithmic Difficulty — Ranking",
        "Statistical validation of ranking-question difficulty.",
    )

    st.info(
        "This page will display the validated ranking-difficulty "
        "analysis based on nearest-distractor log-distance."
    )

    st.subheader("Statistical analysis")

    st.markdown(
        """
        - Nearest-distractor log-distance
        - Descriptive statistics
        - Distribution checks
        - Omnibus tests
        - FDR correction
        - Pairwise post-hoc comparisons
        - Effect sizes
        - Difficulty ordering
        """
    )