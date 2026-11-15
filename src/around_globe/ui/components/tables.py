"""
Reusable table-display components for Around the Globe Quiz.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st


# Status-style columns get colour AND a symbol, so meaning never
# depends on colour alone.
_STATUS_COLUMNS = ("Status", "Result")


def _status_style(value: Any) -> str:
    text = str(value).strip().upper()

    if text == "PASS":
        return "background-color: rgba(63,185,133,.22); color: #8CF0C4; font-weight: 700;"
    if text == "CHECK":
        return "background-color: rgba(214,164,69,.24); color: #F6CC7A; font-weight: 700;"
    if text.startswith("EVIDENCE AGAINST"):
        return "background-color: rgba(25,167,224,.22); color: #9FE0FF; font-weight: 600;"
    if text.startswith("INSUFFICIENT"):
        return "background-color: rgba(170,184,200,.14); color: #C3CFDD;"
    return ""


def _status_label(value: Any) -> str:
    text = str(value).strip().upper()

    if text == "PASS":
        return "✓ PASS"
    if text == "CHECK":
        return "⚠ CHECK"
    if text.startswith("EVIDENCE AGAINST"):
        return f"● {value}"
    if text.startswith("INSUFFICIENT"):
        return f"○ {value}"
    return str(value)


def _with_status_styling(dataframe: pd.DataFrame) -> Any:
    """Return a Styler for status columns, or the DataFrame unchanged."""

    columns = [c for c in _STATUS_COLUMNS if c in dataframe.columns]
    if not columns:
        return dataframe

    try:
        styler = dataframe.style
        apply_map = getattr(styler, "map", None) or styler.applymap
        styler = apply_map(_status_style, subset=columns)
        return styler.format(_status_label, subset=columns)
    except Exception:
        # Styling is cosmetic; never block the table.
        return dataframe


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
    Display a pandas DataFrame using the standard analysis-table
    presentation (rounded themed card, styled in ui/styles.py).

    Parameters
    ----------
    dataframe:
        DataFrame to display.
    title:
        Optional table title.
    caption:
        Optional explanatory caption.
    height:
        Optional table height (pixels, "stretch" or "content").
    hide_index:
        Whether to hide the DataFrame index.
    column_config:
        Optional Streamlit column configuration mapping.
    """

    if title:
        st.markdown(f"### {title}")

    if caption:
        st.caption(caption)

    if dataframe is None or dataframe.empty:
        st.info("No data is available for this table.")
        return

    dataframe_kwargs: dict[str, Any] = {
        # Status columns (PASS / CHECK / hypothesis result) are
        # highlighted; every other table is passed through untouched
        # so number formats in column_config behave as before.
        "data": (
            _with_status_styling(dataframe)
            if column_config is None
            else dataframe
        ),
        "width": "stretch",
        "hide_index": hide_index,
    }

    if height is not None:
        dataframe_kwargs["height"] = height

    if column_config is not None:
        dataframe_kwargs["column_config"] = column_config

    st.dataframe(**dataframe_kwargs)