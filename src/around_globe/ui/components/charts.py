"""
Reusable chart components for Around the Globe Quiz.

These functions provide lightweight presentation helpers.
Statistical calculations remain outside this module.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st


def display_bar_chart(
    dataframe: pd.DataFrame,
    *,
    x: str | None = None,
    y: str | list[str] | None = None,
    x_label: str | None = None,
    y_label: str | None = None,
    title: str | None = None,
) -> None:
    """
    Display a bar chart from a pandas DataFrame.

    Parameters
    ----------
    dataframe:
        DataFrame containing chart data.

    x:
        Column used for the x-axis.

    y:
        Column or columns used for the y-axis.

    x_label:
        Optional x-axis label.

    y_label:
        Optional y-axis label.

    title:
        Optional chart title.
    """

    if title:
        st.markdown(
            f"### {title}"
        )

    if dataframe is None or dataframe.empty:

        st.info(
            "No chart data is available."
        )

        return

    st.bar_chart(
        dataframe,
        x=x,
        y=y,
        width="stretch",
    )


def display_line_chart(
    dataframe: pd.DataFrame,
    *,
    x: str | None = None,
    y: str | list[str] | None = None,
    title: str | None = None,
) -> None:
    """
    Display a line chart from a pandas DataFrame.
    """

    if title:
        st.markdown(
            f"### {title}"
        )

    if dataframe is None or dataframe.empty:

        st.info(
            "No chart data is available."
        )

        return

    st.line_chart(
        dataframe,
        x=x,
        y=y,
        width="stretch",
    )


def display_area_chart(
    dataframe: pd.DataFrame,
    *,
    x: str | None = None,
    y: str | list[str] | None = None,
    title: str | None = None,
) -> None:
    """
    Display an area chart from a pandas DataFrame.
    """

    if title:
        st.markdown(
            f"### {title}"
        )

    if dataframe is None or dataframe.empty:

        st.info(
            "No chart data is available."
        )

        return

    st.area_chart(
        dataframe,
        x=x,
        y=y,
        width="stretch",
    )


def display_chart_caption(
    text: str,
) -> None:
    """
    Display a standard chart explanatory caption.
    """

    st.caption(text)