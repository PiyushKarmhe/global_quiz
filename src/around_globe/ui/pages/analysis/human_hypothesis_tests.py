"""Human hypothesis testing page."""

from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from around_globe.analysis import (
    get_human_hypothesis_tests,
    load_human_responses,
)
from around_globe.config import EMPIRICAL_RESPONSES_PATH
from around_globe.ui.components.tables import display_dataframe


HYPOTHESES = {
    "H1_accuracy": (
        "H1 — Accuracy",
        "Accuracy decreases as difficulty increases.",
    ),
    "H2_response_time": (
        "H2 — Response time",
        "Harder questions require more response time.",
    ),
    "H3_question_type_accuracy": (
        "H3 — Question type",
        "Accuracy differs across question types.",
    ),
    "H4_difficulty_correctness": (
        "H4 — Difficulty/correctness",
        "Higher difficulty is associated with lower correctness.",
    ),
    "H5_response_time_correctness": (
        "H5 — Response time/correctness",
        "Response time is associated with correctness.",
    ),
}


def render() -> None:
    """Render exploratory human hypothesis tests."""

    st.title("Human Hypothesis Testing")

    st.markdown(
        """
        These tests evaluate whether the algorithmically generated
        difficulty differences are reflected in human-player
        behaviour.

        At the current stage, these are **exploratory tests**.
        Repeated observations from the same player should eventually
        be handled using appropriate mixed-effects or repeated-measures
        models.
        """
    )

    responses = load_human_responses(
        EMPIRICAL_RESPONSES_PATH
    )

    if responses.empty:
        st.info(
            "No empirical response data is available yet."
        )
        return

    results = get_human_hypothesis_tests(
        responses
    )

    if not results:
        st.warning(
            "There are not enough valid observations to perform the tests."
        )
        return

    rows = []

    for key, result in results.items():
        title, hypothesis = HYPOTHESES.get(
            key,
            (key, ""),
        )

        p_value = result.get(
            "p_value"
        )

        rows.append(
            {
                "Hypothesis": title,
                "Test": result.get(
                    "test",
                    "—",
                ),
                "Statistic": result.get(
                    "statistic",
                    np.nan,
                ),
                "p-value": p_value,
                "Result": (
                    "Evidence against H₀"
                    if p_value is not None
                    and p_value < 0.05
                    else "Insufficient evidence against H₀"
                ),
            }
        )

        with st.expander(title):
            st.markdown(hypothesis)

            if p_value is not None:
                st.write(
                    f"**p-value:** {p_value:.4g}"
                )

            st.caption(
                "Exploratory interpretation; repeated-player "
                "dependence is not yet modelled."
            )

    display_dataframe(
        pd.DataFrame(rows),
        hide_index=True,
    )