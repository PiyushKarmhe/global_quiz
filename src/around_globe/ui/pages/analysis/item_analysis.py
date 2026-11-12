"""Question-level item analysis."""

from __future__ import annotations

import streamlit as st

from around_globe.analysis import (
    get_item_analysis,
    load_human_responses,
)
from around_globe.config import EMPIRICAL_RESPONSES_PATH
from around_globe.ui.components.tables import display_dataframe
from around_globe.ui.components.charts import (
    display_bar_chart,
    display_scatter_chart,
)

def render() -> None:
    """Render empirical item analysis."""

    st.title("Item Analysis")

    st.markdown(
        """
        Item analysis examines individual quiz questions using
        observed player responses.

        Because the empirical dataset currently records one row per
        answered question, item-level reliability becomes more useful
        as individual questions receive multiple attempts from
        different players.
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

    items = get_item_analysis(
        responses
    )

    if items.empty:
        st.warning(
            "The empirical dataset does not contain the fields "
            "required for item analysis."
        )
        return

    st.metric(
        "Unique questions attempted",
        items["question_id"].nunique(),
    )

    st.subheader("Lowest observed accuracy")

    display_dataframe(
        items.head(25),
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

    lowest_items = (
        items
        .sort_values("accuracy")
        .head(25)
        .copy()
    )

    display_bar_chart(
        lowest_items,
        x="question_type",
        y="accuracy",
        title="25 questions with the lowest observed accuracy",
        x_label="Question Type",
        y_label="Accuracy",
        hover_data=[
            "question_type",
            "accuracy",
        ],
        height=650,
    )

    display_scatter_chart(
        items,
        x="mean_response_time",
        y="accuracy",
        title="Item accuracy vs response time",
        x_label="Mean response time (seconds)",
        y_label="Observed accuracy",
        hover_data=[
            "question_id",
            "accuracy",
            "mean_response_time",
        ],
        height=550,
    )

    st.caption(
        """
        Items with only one observed attempt should not be interpreted
        as reliably difficult or easy. Repeated observations are
        needed for stable item-level conclusions.
        """
    )