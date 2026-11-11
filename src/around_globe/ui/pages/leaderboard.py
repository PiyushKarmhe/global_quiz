"""
Leaderboard page for Around the Globe Quiz.
"""

from __future__ import annotations

import streamlit as st

from around_globe.config import (
    ENABLE_ANALYSIS,
)

from around_globe.leaderboard import (
    get_display_leaderboard,
    load_leaderboard,
)

from around_globe.ui.layout import (
    display_page_header,
)


def render() -> None:
    """
    Render the global completed-quiz leaderboard.
    """

    display_page_header(
        "🏆 Leaderboard",
        "Global ranking of completed quiz attempts",
    )

    raw_leaderboard = load_leaderboard()

    if raw_leaderboard.empty:

        st.info(
            "No completed quiz attempts have "
            "been recorded yet."
        )

    else:

        total_completed = len(
            raw_leaderboard
        )

        unique_players = raw_leaderboard[
            "player_name"
        ].nunique()

        top_score = raw_leaderboard[
            "weighted_percentage"
        ].max()

        summary_col1, summary_col2, summary_col3 = (
            st.columns(3)
        )

        with summary_col1:

            st.metric(
                "Completed Quizzes",
                total_completed,
            )

        with summary_col2:

            st.metric(
                "Players",
                unique_players,
            )

        with summary_col3:

            st.metric(
                "Top Score",
                f"{top_score:.1f}%",
            )

        st.divider()

        leaderboard = get_display_leaderboard(
            limit=10
        )

        st.dataframe(
            leaderboard,
            hide_index=True,
            width="stretch",
            column_config={
                "Rank": st.column_config.NumberColumn(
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

        if total_completed > 10:

            st.caption(
                f"Showing the top 10 of "
                f"{total_completed} completed quizzes."
            )

    st.divider()

    navigation_col1, navigation_col2 = (
        st.columns(2)
    )

    with navigation_col1:

        if st.button(
            "← Back",
            width="stretch",
        ):

            st.session_state.current_page = (
                "home"
            )

            st.session_state.show_leaderboard = (
                False
            )

            st.rerun()

    with navigation_col2:

        if ENABLE_ANALYSIS:

            if st.button(
                "📊 Analysis",
                width="stretch",
            ):

                st.session_state.current_page = (
                    "analysis"
                )

                st.session_state.show_analysis = (
                    True
                )

                st.session_state.show_leaderboard = (
                    False
                )

                st.rerun()