"""
Question-type analysis.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from around_globe.analysis import (
    get_human_performance_by_question_type,
    load_human_responses,
    load_statistical_dataset,
)
from around_globe.config import EMPIRICAL_RESPONSES_PATH
from around_globe.ui.components.charts import (
    COLORS,
    display_bar_chart,
    display_scatter_chart,
)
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

    # ------------------------------------------------------------------
    # Generated-question summary
    # ------------------------------------------------------------------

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

    # ------------------------------------------------------------------
    # Chart 1: number of generated questions
    # ------------------------------------------------------------------

    display_bar_chart(
        generated_summary.sort_values(
            "generated_questions",
            ascending=False,
        ),
        x="question_type",
        y="generated_questions",
        title="Generated questions by question type",
        x_label="Question type",
        y_label="Number of questions",
        hover_data=[
            "question_type",
            "generated_questions",
            "mean_similarity",
        ],
        height=600,
    )

    # ------------------------------------------------------------------
    # Chart 2: algorithmic similarity
    # ------------------------------------------------------------------

    display_bar_chart(
        generated_summary.sort_values(
            "mean_similarity",
            ascending=False,
        ),
        x="question_type",
        y="mean_similarity",
        title="Mean distractor similarity by question type",
        x_label="Question type",
        y_label="Mean distractor similarity",
        hover_data=[
            "question_type",
            "generated_questions",
            "mean_similarity",
        ],
        height=600,
    )

    # ------------------------------------------------------------------
    # Human response data
    # ------------------------------------------------------------------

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

    # ------------------------------------------------------------------
    # Human performance
    # ------------------------------------------------------------------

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

    # ------------------------------------------------------------------
    # Chart 3: human accuracy
    # ------------------------------------------------------------------

    display_bar_chart(
        human.sort_values(
            "accuracy",
            ascending=True,
        ),
        x="question_type",
        y="accuracy",
        title="Human accuracy by question type",
        x_label="Question type",
        y_label="Accuracy",
        hover_data=[
            "question_type",
            "accuracy",
        ],
        height=600,
    )

    # ------------------------------------------------------------------
    # Chart 4: response time
    # ------------------------------------------------------------------

    display_bar_chart(
        human.sort_values(
            "mean_response_time",
            ascending=False,
        ),
        x="question_type",
        y="mean_response_time",
        title="Mean response time by question type",
        x_label="Question type",
        y_label="Mean response time (seconds)",
        hover_data=[
            "question_type",
            "mean_response_time",
        ],
        height=600,
    )

    # ------------------------------------------------------------------
    # Merge algorithmic + human results
    # ------------------------------------------------------------------

    comparison = generated_summary.merge(
        human,
        on="question_type",
        how="inner",
    )

    if comparison.empty:
        return

    st.subheader(
        "Algorithmic difficulty vs human performance"
    )

    # ------------------------------------------------------------------
    # Chart 5: algorithmic difficulty vs human accuracy
    # ------------------------------------------------------------------

    display_scatter_chart(
        comparison,
        x="mean_similarity",
        y="accuracy",
        title=(
            "Algorithmic distractor similarity vs human accuracy"
        ),
        x_label="Mean distractor similarity",
        y_label="Human accuracy",
        hover_data=[
            "question_type",
            "mean_similarity",
            "accuracy",
            "generated_questions",
        ],
        height=560,
    )

    st.caption(
        """
        This chart is exploratory. It shows the association between
        the average algorithmic similarity of a question type and
        observed human accuracy. It should not be interpreted as
        evidence of a causal relationship.
        """
    )

    # ------------------------------------------------------------------
    # Chart 6: response time vs accuracy
    # ------------------------------------------------------------------

    display_scatter_chart(
        comparison,
        x="mean_response_time",
        y="accuracy",
        title="Human accuracy vs mean response time",
        x_label="Mean response time (seconds)",
        y_label="Human accuracy",
        hover_data=[
            "question_type",
            "accuracy",
            "mean_response_time",
        ],
        height=540,
    )