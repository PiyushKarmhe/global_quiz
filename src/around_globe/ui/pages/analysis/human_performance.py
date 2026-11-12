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
from around_globe.ui.components.charts import (
    COLORS,
    DIFFICULTY_COLORS,
    display_box_plot,
    display_difficulty_bar_chart,
    display_heatmap,
    display_bar_chart,
)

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

    display_bar_chart(
        difficulty_results,
        x="difficulty",
        y="accuracy",
        color="difficulty",
        title="Human accuracy by difficulty",
        x_label="Difficulty",
        y_label="Accuracy",
        color_map=DIFFICULTY_COLORS,
        hover_data=[
            "difficulty",
            "accuracy",
        ],
    )

    display_bar_chart(
        difficulty_results,
        x="difficulty",
        y="mean_response_time",
        color="difficulty",
        title="Response-time distribution by difficulty",
        x_label="Difficulty",
        y_label="Mean Response time (seconds)",
        color_map=DIFFICULTY_COLORS,
        hover_data=[
            "difficulty",
            "mean_response_time",
        ],
    )

    # display_box_plot(
    #     difficulty_results,
    #     x="question_type",
    #     y="response_time",
    #     title="Response-time distribution by question type",
    #     x_label="Question type",
    #     y_label="Response time (seconds)",
    #     height=600,
    # )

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

    display_bar_chart(
        question_type_results,
        x="question_type",
        y="accuracy",
        color="accuracy",
        title="Human accuracy by question type",
        x_label="Question type",
        y_label="Accuracy",
        hover_data=[
            "question_type",
            "accuracy",
        ],
        height=600,
    )

    display_bar_chart(
        question_type_results,
        x="question_type",
        y="mean_response_time",
        color="question_type",
        title="Response-time distribution by Question Type",
        x_label="Question Type",
        y_label="Mean Response time (seconds)",
        height=600,
        hover_data=[
            "question_type",
            "mean_response_time",
        ],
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