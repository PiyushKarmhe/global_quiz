"""
Reusable table-display components for Around the Globe Quiz.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st


def display_dataframe(
    dataframe: pd.DataFrame,
    *,
    title: str | None = None,
    caption: str | None = None,
    height: int | str | None = None,
    hide_index: bool = True,
    column_config: dict[str, Any] | None = None,
) -> None:
    """
    Display a pandas DataFrame using the standard
    analysis-table presentation.

    Parameters
    ----------
    dataframe:
        DataFrame to display.

    title:
        Optional table title.

    caption:
        Optional explanatory caption.

    height:
        Optional table height.

        Supported values include:
        - a positive integer in pixels
        - "stretch"
        - "content"

    hide_index:
        Whether to hide the DataFrame index.

    column_config:
        Optional Streamlit column configuration mapping.
    """

    if title:
        st.markdown(
            f"### {title}"
        )

    if caption:
        st.caption(caption)

    if dataframe is None or dataframe.empty:
        st.info(
            "No data is available for this table."
        )
        return

    dataframe_kwargs: dict[str, Any] = {
        "data": dataframe,
        "width": "stretch",
        "hide_index": hide_index,
    }

    # Only pass height when explicitly provided.
    # Streamlit does not accept height=None.
    if height is not None:
        dataframe_kwargs["height"] = height

    # Only pass column_config when explicitly provided.
    if column_config is not None:
        dataframe_kwargs["column_config"] = column_config

    st.dataframe(
        **dataframe_kwargs
    )