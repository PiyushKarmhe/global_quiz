"""
Leaderboard page for Around the Globe Quiz.

Displays a podium for the top three, summary tiles and a themed
ranking table. All styling lives in ui/styles.py.
"""

from __future__ import annotations

from html import escape

import pandas as pd
import streamlit as st

from around_globe.config import ENABLE_ANALYSIS
from around_globe.leaderboard import (
    get_display_leaderboard,
    load_leaderboard,
)
from around_globe.ui.layout import display_page_header


MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}


def _rank_value(rank: object) -> int:
    try:
        return int(rank)
    except (TypeError, ValueError):
        return 0


def _format_rank(rank: object) -> str:
    """Add a medal to the first three leaderboard positions."""

    position = _rank_value(rank)
    medal = MEDALS.get(position)

    if medal:
        return f"{medal}&nbsp;&nbsp;{position}"

    return escape(str(rank))


def _stat_tile(icon: str, value: str, label: str) -> str:
    return (
        '<div class="stat-tile">'
        f'<div class="stat-icon">{icon}</div>'
        f'<div class="stat-value">{escape(value)}</div>'
        f'<div class="stat-label">{escape(label)}</div>'
        "</div>"
    )


def _display_summary(
    total_completed: int,
    unique_players: int,
    top_score: float,
) -> None:
    """Display leaderboard summary tiles."""

    tiles = [
        _stat_tile("✅", f"{total_completed:,}", "Completed quizzes"),
        _stat_tile("👥", f"{unique_players:,}", "Players"),
        _stat_tile("🏆", f"{top_score:.1f}%", "Highest weighted score"),
    ]

    st.markdown(
        f'<div class="stat-grid">{"".join(tiles)}</div>',
        unsafe_allow_html=True,
    )


def _podium_html(df: pd.DataFrame) -> str:
    """Top-three podium. Skipped if expected columns are missing."""

    if "Player" not in df.columns or "Rank" not in df.columns:
        return ""

    score_col = "Weighted Score" if "Weighted Score" in df.columns else None
    cards = []

    for _, row in df.head(3).iterrows():
        position = _rank_value(row["Rank"])
        if position not in MEDALS:
            continue

        score = escape(str(row[score_col])) if score_col else ""
        sub = ""
        if "Accuracy" in df.columns:
            sub = f"Accuracy {escape(str(row['Accuracy']))}"

        cards.append(
            f'<div class="podium-card p{position}">'
            f'<div class="podium-medal">{MEDALS[position]}</div>'
            f'<div class="podium-name">{escape(str(row["Player"]))}</div>'
            f'<div class="podium-score">{score}</div>'
            f'<div class="podium-sub">{sub}</div>'
            "</div>"
        )

    return f'<div class="podium">{"".join(cards)}</div>' if cards else ""


def _table_html(df: pd.DataFrame) -> str:
    """Themed ranking table with highlighted top three."""

    head = "".join(f"<th>{escape(str(c))}</th>" for c in df.columns)

    body = []
    for _, row in df.iterrows():
        position = _rank_value(row.get("Rank"))
        css = f"top-{position}" if position in MEDALS else ""

        cells = []
        for column in df.columns:
            if column == "Rank":
                cells.append(f"<td>{_format_rank(row[column])}</td>")
            else:
                cells.append(f"<td>{escape(str(row[column]))}</td>")

        body.append(f'<tr class="{css}">{"".join(cells)}</tr>')

    return (
        '<div class="lb-wrap"><table class="lb-table">'
        f"<thead><tr>{head}</tr></thead>"
        f'<tbody>{"".join(body)}</tbody></table></div>'
    )


def _display_leaderboard_table(
    leaderboard: pd.DataFrame,
    total_completed: int,
) -> None:
    """Display podium and ranked table."""

    st.markdown(
        '<div class="section-title">🏅 Top players</div>',
        unsafe_allow_html=True,
    )

    st.caption(
        "The highest-ranked completed quiz attempts appear first."
    )

    if leaderboard is None or leaderboard.empty:
        st.info("There are no leaderboard entries to display yet.")
        return

    display_df = leaderboard.copy()

    st.markdown(_podium_html(display_df), unsafe_allow_html=True)
    st.markdown(_table_html(display_df), unsafe_allow_html=True)

    if total_completed > len(display_df):
        st.caption(
            f"Showing the top {len(display_df)} of "
            f"{total_completed:,} completed quiz attempts."
        )


def _display_empty_state() -> None:
    """Friendly message when no quizzes exist."""

    st.markdown(
        """
        <div class="empty-state">
            <div style="font-size:3rem; margin-bottom:.4rem;">🏆</div>
            <div style="color:#fff; font-size:1.2rem; font-weight:650;">
                No rankings yet
            </div>
            <p>Complete your first quiz to appear on the global leaderboard.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _display_navigation() -> None:
    """Navigation buttons at the bottom of the page."""

    st.divider()

    columns = st.columns(2 if ENABLE_ANALYSIS else 1)

    with columns[0]:
        if st.button(
            "Back to Home",
            icon=":material/arrow_back:",
            width="stretch",
            key="lb_back_home",
        ):
            st.session_state.current_page = "home"
            st.session_state.show_leaderboard = False
            st.rerun()

    if ENABLE_ANALYSIS:
        with columns[1]:
            if st.button(
                "View Analysis",
                icon=":material/bar_chart:",
                width="stretch",
                key="lb_view_analysis",
            ):
                st.session_state.current_page = "analysis"
                st.session_state.show_analysis = True
                st.session_state.show_leaderboard = False
                st.rerun()


def render() -> None:
    """Render the global completed-quiz leaderboard."""

    with st.container(key="leaderboard-glass"):

        display_page_header(
            "🏆 Global Leaderboard",
            "See how players around the world are performing.",
        )

        raw_leaderboard = load_leaderboard()

        if raw_leaderboard.empty:
            _display_empty_state()

        else:
            total_completed = len(raw_leaderboard)
            unique_players = raw_leaderboard["player_name"].nunique()

            score_values = pd.to_numeric(
                raw_leaderboard["weighted_percentage"],
                errors="coerce",
            )

            top_score = (
                float(score_values.max())
                if score_values.notna().any()
                else 0.0
            )

            _display_summary(
                total_completed=total_completed,
                unique_players=unique_players,
                top_score=top_score,
            )

            leaderboard = get_display_leaderboard(limit=20)

            _display_leaderboard_table(
                leaderboard=leaderboard,
                total_completed=total_completed,
            )

        _display_navigation()