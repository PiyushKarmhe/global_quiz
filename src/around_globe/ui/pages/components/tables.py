"""
Reusable table components.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st


def display_table(
    data: pd.DataFrame,
    *,
    hide_index: bool = True,
) -> None:
    """
    Display a DataFrame consistently across analysis pages.

    Parameters
    ----------
    data:
        DataFrame to display.

    hide_index:
        Whether to hide the DataFrame index.
    """

    st.dataframe(
        data,
        hide_index=hide_index,
        width="stretch",
    )