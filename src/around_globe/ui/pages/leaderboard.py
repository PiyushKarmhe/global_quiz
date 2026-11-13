
"""
Leaderboard page for Around the Globe Quiz.

Displays global quiz rankings, summary statistics and
a highlighted leaderboard table.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from around_globe.config import ENABLE_ANALYSIS
from around_globe.leaderboard import (
    get_display_leaderboard,
    load_leaderboard,
)
from around_globe.ui.layout import display_page_header


def _format_rank(rank: object) -> str:
    """Add a medal to the first three leaderboard positions."""

    try:
        position = int(rank)
    except (TypeError, ValueError):
        return str(rank)

    medals = {
        1: "🥇",
        2: "🥈",
        3: "🥉",
    }

    medal = medals.get(position)

    if medal:
        return f"{medal}  {position}"

    return str(position)


def _highlight_leaderboard_row(row: pd.Series) -> list[str]:
    """Apply dark-theme-friendly highlighting to the top three."""

    rank_text = str(row.get("Rank", ""))

    try:
        rank = int(rank_text.split()[-1])
    except (ValueError, IndexError):
        rank = 0

    if rank == 1:
        background = "#3D3520"
        text_color = "#FFE8A3"
    elif rank == 2:
        background = "#30343A"
        text_color = "#E6E9ED"
    elif rank == 3:
        background = "#3B2F27"
        text_color = "#FFD8B5"
    else:
        background = ""
        text_color = ""

    if background:
        return [
            (
                f"background-color: {background}; "
                f"color: {text_color}; "
                "font-weight: 600;"
            )
        ] * len(row)

    return [""] * len(row)


def _style_leaderboard(dataframe: pd.DataFrame):
    """Create a dark-theme-friendly Pandas table for Streamlit."""

    styled = (
        dataframe.style
        .apply(_highlight_leaderboard_row, axis=1)
        .set_properties(
            **{
                "padding": "12px 10px",
                "font-size": "14px",
                "vertical-align": "middle",
                "color": "#F1F3F5",
            }
        )
        .set_table_styles(
            [
                {
                    "selector": "th",
                    "props": [
                        ("background-color", "#252A31"),
                        ("color", "#F1F3F5"),
                        ("font-weight", "700"),
                        ("padding", "13px 10px"),
                        ("text-align", "left"),
                    ],
                },
                {
                    "selector": "td",
                    "props": [
                        ("border-bottom", "1px solid #3A4048"),
                    ],
                },
            ]
        )
        .hide(axis="index")
    )

    return styled

def _display_summary(
    total_completed: int,
    unique_players: int,
    top_score: float,
) -> None:
    """Display leaderboard summary metrics."""

    st.markdown("### Leaderboard statistics")

    metric_columns = st.columns(3)

    with metric_columns[0]:
        with st.container(border=True):
            st.metric(
                label="Completed quizzes",
                value=f"{total_completed:,}",
                help="Total number of completed quiz attempts.",
            )

    with metric_columns[1]:
        with st.container(border=True):
            st.metric(
                label="Players",
                value=f"{unique_players:,}",
                help="Number of distinct player names.",
            )

    with metric_columns[2]:
        with st.container(border=True):
            st.metric(
                label="Highest weighted score",
                value=f"{top_score:.1f}%",
                help="Highest weighted percentage achieved.",
            )


def _display_leaderboard_table(
    leaderboard: pd.DataFrame,
    total_completed: int,
) -> None:
    """Display the ranked leaderboard table."""

    st.markdown("### 🏆 Top players")

    st.caption(
        "The highest-ranked completed quiz attempts appear first."
    )

    if leaderboard is None or leaderboard.empty:
        st.info("There are no leaderboard entries to display yet.")
        return

    display_df = leaderboard.copy()

    # Convert numerical ranks into medal-labelled positions.
    if "Rank" in display_df.columns:
        display_df["Rank"] = display_df["Rank"].apply(_format_rank)

    styled_df = _style_leaderboard(display_df)

    st.dataframe(
        styled_df,
        hide_index=True,
        width="stretch",
        height=min(650, 42 * (len(display_df) + 1)),
        column_config={
            "Rank": st.column_config.TextColumn(
                "Rank",
                width="small",
            ),
            "Player": st.column_config.TextColumn(
                "Player",
                width="medium",
            ),
            "Weighted Score": st.column_config.TextColumn(
                "Weighted Score",
                width="medium",
            ),
            "Accuracy": st.column_config.TextColumn(
                "Accuracy",
                width="small",
            ),
            "Correct": st.column_config.NumberColumn(
                "Correct",
                width="small",
            ),
            "Questions": st.column_config.NumberColumn(
                "Questions",
                width="small",
            ),
            "Completed": st.column_config.TextColumn(
                "Completed",
                width="medium",
            ),
        },
    )

    if total_completed > len(display_df):
        st.caption(
            f"Showing the top {len(display_df)} of "
            f"{total_completed:,} completed quiz attempts."
        )


def _display_empty_state() -> None:
    """Display a friendly message when no quizzes exist."""

    with st.container(border=True):
        st.markdown(
            """
            <div style="text-align:center; padding:25px 10px;">
                <div style="font-size:48px;">🏆</div>
                <h3>No rankings yet</h3>
                <p style="color:#777;">
                    Complete your first quiz to appear on the
                    global leaderboard.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _display_navigation() -> None:
    """Display navigation buttons at the bottom of the page."""

    st.divider()

    if ENABLE_ANALYSIS:
        navigation_columns = st.columns(2)
    else:
        navigation_columns = st.columns(1)

    with navigation_columns[0]:
        if st.button("← Back to Home", width="stretch"):
            st.session_state.current_page = "home"
            st.session_state.show_leaderboard = False
            st.rerun()

    if ENABLE_ANALYSIS:
        with navigation_columns[1]:
            if st.button("📊 View Analysis", width="stretch"):
                st.session_state.current_page = "analysis"
                st.session_state.show_analysis = True
                st.session_state.show_leaderboard = False
                st.rerun()


def render() -> None:
    """Render the global completed-quiz leaderboard."""

    display_page_header(
        "🏆 Global Leaderboard",
        "See how players around the world are performing.",
    )

    st.write("")

    raw_leaderboard = load_leaderboard()

    if raw_leaderboard.empty:
        _display_empty_state()

    else:
        total_completed = len(raw_leaderboard)

        unique_players = raw_leaderboard[
            "player_name"
        ].nunique()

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

        st.divider()

        leaderboard = get_display_leaderboard(limit=20)

        _display_leaderboard_table(
            leaderboard=leaderboard,
            total_completed=total_completed,
        )

    _display_navigation()
