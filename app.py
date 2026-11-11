"""
Around the Globe Quiz - Streamlit application.

The Streamlit entry point is responsible only for:

- Streamlit configuration
- global styling
- session initialisation
- top-level page routing

Application screens are implemented in the ui package.

Quiz generation remains in question_generator.py.
Quiz logic remains in quiz_engine.py.
Scoring remains in scoring.py.
Empirical logging remains in empirical_logging.py.
Leaderboard management remains in leaderboard.py.
Statistical analysis remains in analysis.py.
"""

from __future__ import annotations

import streamlit as st

from around_globe.ui.layout import display_header
from around_globe.ui.navigation import initialise_session
from around_globe.ui.styles import apply_styles

from around_globe.ui.pages.home import render_home
from around_globe.ui.pages.leaderboard import render as render_leaderboard
from around_globe.ui.pages.play import (
    render as render_play,
    start_quiz,
)

from around_globe.ui.pages.analysis import (
    render as render_analysis,
)


# ---------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------

st.set_page_config(
    page_title="Around the Globe Quiz",
    page_icon="🌍",
    layout="centered",
    initial_sidebar_state="collapsed",
)


# ---------------------------------------------------------------------
# Global application setup
# ---------------------------------------------------------------------

apply_styles()

initialise_session()

display_header()


# ---------------------------------------------------------------------
# Top-level routing
# ---------------------------------------------------------------------

current_page = (
    st.session_state.current_page
)


# ---------------------------------------------------------------------
# Leaderboard
# ---------------------------------------------------------------------

if current_page == "leaderboard":

    render_leaderboard()

    st.stop()


# ---------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------

if current_page == "analysis":

    render_analysis()

    st.stop()


# ---------------------------------------------------------------------
# Quiz
# ---------------------------------------------------------------------

if current_page in {
    "quiz",
    "results",
}:

    render_play()

    st.stop()


# ---------------------------------------------------------------------
# Home
# ---------------------------------------------------------------------

render_home(
    start_quiz_callback=start_quiz,
)