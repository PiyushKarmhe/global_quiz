"""
Reusable metric-display components for Around the Globe Quiz.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import streamlit as st


def display_metric_row(
    metrics: Sequence[tuple[str, Any]],
) -> None:
    """
    Display a horizontal row of Streamlit metrics.

    Parameters
    ----------
    metrics:
        Sequence of (label, value) tuples.

        Example
        -------
        [
            ("Generated questions", 7800),
            ("Question types", 13),
            ("Difficulty levels", 3),
        ]
    """

    if not metrics:
        return

    columns = st.columns(len(metrics))

    for column, (label, value) in zip(
        columns,
        metrics,
    ):
        with column:
            st.metric(
                label=label,
                value=value,
            )