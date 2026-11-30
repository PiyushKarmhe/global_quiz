"""
Home page for Around the Globe Quiz.
"""

from __future__ import annotations

from collections.abc import Callable

import streamlit as st

from around_globe.config import (
    ENABLE_ANALYSIS,
    ENABLE_LEADERBOARD,
)

# Emoji icons render reliably through st.html and need no sanitising.
_FEATURES = [
    ("🌎", "Explore the World", "Countries, capitals, flags and borders"),
    ("🧠", "Test Your Knowledge", "Questions across several difficulty levels"),
    ("📊", "Track Your Score", "See how your results improve over time"),
]


def _feature_strip_html() -> str:
    items = "".join(
        f"""
        <div class="feature-item">
            <div class="feature-icon">{icon}</div>
            <div class="feature-body">
                <div class="feature-title">{title}</div>
                <div class="feature-text">{text}</div>
            </div>
        </div>"""
        for icon, title, text in _FEATURES
    )
    return f'<div class="feature-strip">{items}</div>'


def render_home(
    start_quiz_callback: Callable[[str, int], None],
) -> None:
    """
    Render the home page inside the main glass panel.

    Parameters
    ----------
    start_quiz_callback:
        Callback used to create and initialise a new quiz session.
    """

    with st.container(key="home-glass"):

        # Hero
        st.markdown(
            """
            <div class="home-welcome">Ready to explore the world?</div>
            <div class="home-description">
                Answer questions about countries, capitals, flags, borders
                and global statistics, and see how much you really know
                about our planet.
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Player configuration
        input_col, select_col = st.columns([1.6, 1], gap="medium")

        with input_col:
            player_name = st.text_input(
                "Player name",
                placeholder="Enter your name",
                max_chars=200,
                key="home_player_name",
            )

        with select_col:
            question_count = st.selectbox(
                "Number of questions",
                options=[5, 10, 15, 20, 25, 50],
                index=1,
                key="home_question_count",
            )

        st.write("")

        # Primary action
        start_clicked = st.button(
            "Start Your Adventure",
            type="primary",
            width="stretch",
            key="home_start_quiz",
        )

        if start_clicked:
            if not player_name.strip():
                st.error("Enter your name to start the quiz.")
            else:
                with st.spinner("Preparing your quiz..."):
                    start_quiz_callback(
                        player_name=player_name.strip(),
                        question_count=question_count,
                    )
                st.rerun()

        # Feature cards (informational, not interactive)
        st.html(_feature_strip_html())

        # Secondary navigation
        if ENABLE_LEADERBOARD or ENABLE_ANALYSIS:
            st.markdown(
                '<div class="section-title">Explore more</div>',
                unsafe_allow_html=True,
            )

        nav_col1, nav_col2 = st.columns(2)

        with nav_col1:
            if ENABLE_LEADERBOARD and st.button(
                "Leaderboard",
                icon=":material/emoji_events:",
                width="stretch",
                key="home_leaderboard",
            ):
                st.session_state.current_page = "leaderboard"
                st.session_state.show_leaderboard = True
                st.rerun()

        with nav_col2:
            if ENABLE_ANALYSIS and st.button(
                "Performance",
                icon=":material/bar_chart:",
                width="stretch",
                key="home_analysis",
            ):
                st.session_state.current_page = "analysis"
                st.session_state.show_analysis = True
                st.rerun()