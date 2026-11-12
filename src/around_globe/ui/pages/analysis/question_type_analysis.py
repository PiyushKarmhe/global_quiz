"""Question-type analysis."""

from __future__ import annotations

import streamlit as st

from around_globe.analysis import (
    get_human_performance_by_question_type,
    load_human_responses,
    load_statistical_dataset,
)
from around_globe.config import EMPIRICAL_RESPONSES_PATH
from around_globe.ui.components.tables import display_dataframe


def render() -> None:
    """Render question-type analysis."""

    st.title("Question-Type Analysis")

    st.markdown(
        """
        This page compares the behaviour of individual question
        generators.

        Algorithmic difficulty and human performance are shown as
        separate quantities so that a statistically strong generator
        effect is not incorrectly interpreted as equivalent to
        human difficulty.
        """
    )

    try:
        generated = load_statistical_dataset()
    except FileNotFoundError as exc:
        st.error(str(exc))
        return

    generated_summary = (
        generated
        .groupby("question_type")
        .agg(
            generated_questions=(
                "experiment_question_id",
                "count",
            ),
            mean_similarity=(
                "mean_distractor_similarity",
                "mean",
            ),
        )
        .reset_index()
    )

    st.subheader("Generated-question characteristics")

    display_dataframe(
        generated_summary,
        hide_index=True,
        column_config={
            "mean_similarity": st.column_config.NumberColumn(
                "Mean distractor similarity",
                format="%.3f",
            ),
        },
    )

    responses = load_human_responses(
        EMPIRICAL_RESPONSES_PATH
    )

    if responses.empty:
        st.info(
            """
            Human-response data is not available yet.
            Once gameplay responses accumulate, accuracy and response
            time will be added to this question-type comparison.
            """
        )
        return

    st.subheader("Human performance")

    human = get_human_performance_by_question_type(
        responses
    )

    display_dataframe(
        human,
        hide_index=True,
        column_config={
            "accuracy": st.column_config.NumberColumn(
                "Accuracy",
                format="percent",
            ),
            "mean_response_time": st.column_config.NumberColumn(
                "Mean response time",
                format="%.2f s",
            ),
        },
    )