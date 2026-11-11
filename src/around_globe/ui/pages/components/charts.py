"""
Reusable chart components.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st


def display_bar_chart(
    data: pd.DataFrame,
    *,
    x: str,
    y: str,
    x_label: str | None = None,
    y_label: str | None = None,
) -> None:
    """
    Display a simple Streamlit bar chart.

    Parameters
    ----------
    data:
        DataFrame containing chart data.

    x:
        Column used for the x-axis.

    y:
        Column used for the y-axis.

    x_label:
        Optional x-axis label.

    y_label:
        Optional y-axis label.
    """

    chart_data = data.set_index(
        x
    )[[y]]

    st.bar_chart(
        chart_data
    )

    if x_label or y_label:

        caption_parts = []

        if x_label:
            caption_parts.append(
                f"X: {x_label}"
            )

        if y_label:
            caption_parts.append(
                f"Y: {y_label}"
            )

        st.caption(
            " | ".join(
                caption_parts
            )
        )