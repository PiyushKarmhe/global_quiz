"""
Home page for Around the Globe Quiz.
"""

from __future__ import annotations

from collections.abc import Callable

import streamlit as st

from around_globe.config import (
    ENABLE_ANALYSIS,
    ENABLE_DEBUG_PANEL,
    ENABLE_LEADERBOARD,
)

def render_home(
    start_quiz_callback: Callable[
        [str, int],
        None,
    ],
) -> None:
    """
    Render the quiz start page.

    Parameters
    ----------
    start_quiz_callback:
        Callback used to create and initialise
        a new quiz session.
    """

    st.markdown(
        "## Welcome!"
    )

    st.write(
        "Enter your name to begin the quiz."
    )

    player_name = st.text_input(
        "Player name",
        placeholder="Enter your name",
        max_chars=80,
    )

    question_count = st.selectbox(
        "Number of questions",
        options=[5, 10, 15, 20],
        index=1,
    )

    start_clicked = st.button(
        "🌍 Start Quiz",
        type="primary",
        width="stretch",
    )

    if start_clicked:

        if not player_name.strip():

            st.error(
                "Please enter your name "
                "before starting the quiz."
            )

        else:

            with st.spinner(
                "Preparing your quiz..."
            ):

                start_quiz_callback(
                    player_name=player_name,
                    question_count=question_count,
                )

            st.rerun()
    
    st.subheader(
        "Explore"
    )

    nav_col1, nav_col2 = st.columns(2)

    with nav_col1:

        if ENABLE_LEADERBOARD:

            if st.button(
                "🏆 Leaderboard",
                width="stretch",
            ):

                st.session_state.current_page = (
                    "leaderboard"
                )

                st.session_state.show_leaderboard = (
                    True
                )

                st.rerun()

    with nav_col2:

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

                st.rerun()
