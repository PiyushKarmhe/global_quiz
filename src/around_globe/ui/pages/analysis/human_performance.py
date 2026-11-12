"""Human performance analysis."""

from __future__ import annotations

import streamlit as st

from around_globe.analysis import (
    get_human_performance_by_difficulty,
    get_human_performance_by_question_type,
    load_human_responses,
)
from around_globe.config import EMPIRICAL_RESPONSES_PATH
from around_globe.ui.components.metrics import display_metric_row
from around_globe.ui.components.tables import display_dataframe


def render() -> None:
    """Render human-player performance analysis."""

    st.title("Human Performance")

    st.markdown(
        """
        This section analyses actual player responses collected
        during quiz sessions.

        Human performance is intentionally kept separate from the
        algorithmic difficulty validation.
        """
    )

    responses = load_human_responses(
        EMPIRICAL_RESPONSES_PATH
    )

    if responses.empty:
        st.info(
            """
            No empirical player-response data is available yet.

            Once players complete quiz sessions, this page will show
            accuracy, response time and performance by difficulty and
            question type.
            """
        )
        return

    display_metric_row(
        [
            (
                "Answered questions",
                len(responses),
            ),
            (
                "Players",
                responses["player_name"].nunique(),
            ),
            (
                "Sessions",
                responses["session_id"].nunique(),
            ),
            (
                "Overall accuracy",
                f"{responses['is_correct'].mean():.1%}",
            ),
        ]
    )

    st.subheader("Performance by difficulty")

    difficulty_results = (
        get_human_performance_by_difficulty(
            responses
        )
    )

    display_dataframe(
        difficulty_results,
        hide_index=True,
        column_config={
            "accuracy": st.column_config.NumberColumn(
                "Accuracy",
                format="percent",
            ),
            "accuracy_ci_lower": st.column_config.NumberColumn(
                "95% CI lower",
                format="percent",
            ),
            "accuracy_ci_upper": st.column_config.NumberColumn(
                "95% CI upper",
                format="percent",
            ),
            "mean_response_time": st.column_config.NumberColumn(
                "Mean response time",
                format="%.2f s",
            ),
            "median_response_time": st.column_config.NumberColumn(
                "Median response time",
                format="%.2f s",
            ),
        },
    )

    st.subheader("Performance by question type")

    question_type_results = (
        get_human_performance_by_question_type(
            responses
        )
    )

    display_dataframe(
        question_type_results,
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
            "median_response_time": st.column_config.NumberColumn(
                "Median response time",
                format="%.2f s",
            ),
        },
    )

    st.warning(
        """
        These results are currently descriptive. As the number of
        independent players and repeated observations grows, the
        inferential analysis should account for repeated responses
        from the same player rather than treating every response as
        fully independent.
        """
    )