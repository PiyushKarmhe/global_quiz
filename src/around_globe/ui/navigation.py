"""
Application navigation and session-state management.
"""

from __future__ import annotations

import streamlit as st

from around_globe.config import (
    ENABLE_ANALYSIS,
    ENABLE_LEADERBOARD,
)


def initialise_session() -> None:
    """
    Initialise Streamlit session state.

    Existing values are preserved across Streamlit reruns.
    """

    defaults = {
        # Quiz lifecycle
        "quiz_started": False,
        "quiz_finished": False,

        # Player/session identity
        "player_name": "",
        "quiz_seed": None,
        "session_id": None,

        # Active quiz object
        "quiz_session": None,

        # Question timing
        "question_shown_at": None,

        # Immutable question snapshot
        "question_logging_snapshot": None,

        # Answer-feedback state
        "answer_submitted": False,
        "last_answer_result": None,
        "last_question": None,
        "last_answer_question": None,
        "last_response_time": None,

        # Leaderboard
        "leaderboard_saved": False,

        # Navigation
        "current_page": "home",
        "show_leaderboard": False,
        "show_analysis": False,
    }

    for key, value in defaults.items():

        if key not in st.session_state:
            st.session_state[key] = value


def go_to_page(page: str) -> None:
    """
    Navigate to an application page.

    Parameters
    ----------
    page:
        Internal page identifier.
    """

    st.session_state.current_page = page

    st.session_state.show_leaderboard = (
        page == "leaderboard"
    )

    st.session_state.show_analysis = (
        page == "analysis"
    )

    st.rerun()


def display_navigation_buttons() -> None:
    """
    Display navigation buttons available outside
    an active quiz.
    """

    columns = st.columns(2)

    with columns[0]:

        if ENABLE_LEADERBOARD:

            if st.button(
                "🏆 Leaderboard",
                width="stretch",
            ):

                go_to_page("leaderboard")

    with columns[1]:

        if ENABLE_ANALYSIS:

            if st.button(
                "📊 Analysis",
                width="stretch",
            ):

                go_to_page("analysis")