"""
Reusable metric components.
"""

from __future__ import annotations

from collections.abc import Mapping

import streamlit as st


def display_metrics(
    metrics: Mapping[str, object],
) -> None:
    """
    Display metrics in a responsive row.

    Parameters
    ----------
    metrics:
        Mapping from metric label to metric value.
    """

    columns = st.columns(
        len(metrics)
    )

    for column, (
        label,
        value,
    ) in zip(
        columns,
        metrics.items(),
    ):

        with column:

            st.metric(
                label,
                value,
            )