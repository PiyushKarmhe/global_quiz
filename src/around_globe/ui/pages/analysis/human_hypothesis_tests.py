"""
Human hypothesis-testing analysis page.
"""

from __future__ import annotations

import streamlit as st

from around_globe.ui.layout import display_page_header


def render() -> None:
    """Render human hypothesis-testing analysis."""

    display_page_header(
        "🧪 Human Hypothesis Testing",
        "Inferential validation of human difficulty.",
    )

    st.info(
        "Inferential tests will be enabled once the empirical "
        "response dataset contains sufficient observations."
    )

    st.subheader("Research hypotheses")

    hypotheses = {
        "H1 — Accuracy": (
            "Accuracy decreases as difficulty increases."
        ),
        "H2 — Response time": (
            "Harder questions require more response time."
        ),
        "H3 — Question type": (
            "At least one question type has different accuracy."
        ),
        "H4 — Difficulty and correctness": (
            "Difficulty is associated with correctness."
        ),
        "H5 — Response time and correctness": (
            "Response time is associated with correctness."
        ),
    }

    for label, statement in hypotheses.items():

        st.markdown(
            f"**{label}** — {statement}"
        )

    st.divider()

    st.subheader("Planned statistical approach")

    st.markdown(
        """
        - Binary correctness → logistic modelling
        - Response time → distribution assessment and log transformation
        - Player/session dependence → mixed-effects modelling
        - Question-level dependence where identifiable
        - Confidence intervals
        - Effect sizes
        - Multiple-comparison correction where appropriate
        - Explicit sample-size and assumption reporting
        """
    )