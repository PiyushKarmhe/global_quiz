"""
Reusable metric-display components for Around the Globe Quiz.
"""

from __future__ import annotations

from collections.abc import Sequence
from html import escape
from numbers import Integral
from typing import Any

import streamlit as st


# First matching keyword wins, so more specific words come first.
_ICON_RULES = [
    ("unresolved", "⚠️"), ("resolved", "✅"), ("fail", "⚠️"),
    ("not achieved", "⚠️"), ("achieve", "🎯"), ("within", "✅"),
    ("accuracy", "🎯"), (" rate", "🎯"), ("calibr", "🎚️"),
    ("player", "👥"), ("session", "🗂️"), ("answered", "📝"),
    ("question type", "🧩"), ("question", "❓"), ("difficulty", "🎚️"),
    ("countr", "🌍"), ("similarity", "📐"), ("ranking", "🏁"),
    ("ordering", "↕️"), ("significant", "🧪"), ("test", "🧪"),
    ("seed", "🎲"), ("generated", "⚙️"), ("expected", "📏"),
    ("rows", "🧾"), ("columns", "🧱"), ("observ", "🔭"),
]


def _icon_for(label: str) -> str:
    lowered = f" {label.lower()}"
    for keyword, icon in _ICON_RULES:
        if keyword in lowered:
            return icon
    return "📊"


def _format_value(value: Any) -> str:
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, Integral):
        return f"{int(value):,}"
    return str(value)


def display_metric_row(
    metrics: Sequence[tuple[Any, ...]],
) -> None:
    """
    Display a responsive row of metric tiles.

    Parameters
    ----------
    metrics:
        Sequence of (label, value) tuples. An optional third item
        overrides the automatically chosen icon.

        Example
        -------
        [
            ("Generated questions", 7800),
            ("Question types", 13),
            ("Difficulty levels", 3, "🎚️"),
        ]
    """

    if not metrics:
        return

    tiles = []

    for item in metrics:
        label, value = str(item[0]), item[1]
        icon = item[2] if len(item) > 2 else _icon_for(label)

        tiles.append(
            '<div class="stat-tile">'
            f'<div class="stat-icon">{escape(str(icon))}</div>'
            f'<div class="stat-value">{escape(_format_value(value))}</div>'
            f'<div class="stat-label">{escape(label)}</div>'
            "</div>"
        )

    st.markdown(
        f'<div class="stat-grid">{"".join(tiles)}</div>',
        unsafe_allow_html=True,
    )