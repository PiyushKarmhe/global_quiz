"""
Individual-item analysis page.
"""

from __future__ import annotations

import streamlit as st

from around_globe.ui.layout import display_page_header


def render() -> None:
    """Render individual question-item analysis."""

    display_page_header(
        "🔬 Item Analysis",
        "Analysis of individual generated questions.",
    )

    st.info(
        "Item-level analysis will be enabled when sufficient "
        "repeated responses exist for individual generated questions."
    )

    st.subheader("Planned item diagnostics")

    st.markdown(
        """
        - Item accuracy
        - Item response-time distribution
        - Difficulty by observed accuracy
        - Difficulty by response time
        - Item discrimination where sufficient repeated responses exist
        - Identification of unusually easy or difficult items
        """
    )