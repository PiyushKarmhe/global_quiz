"""
Reusable application layout components.
"""

from __future__ import annotations

import streamlit as st

from around_globe.ui.styles import (
    apply_styles,
)

def configure_page() -> None:
    """
    Configure the global Streamlit page settings.

    This should be called once at the beginning of the application.
    """
    apply_styles()

    st.set_page_config(
        page_title="Around the Globe Quiz",
        page_icon="🌍",
        layout="centered",
        initial_sidebar_state="collapsed",
    )


def display_header() -> None:
    """
    Display the main application header.
    """

    st.markdown(
        '<div class="quiz-title">'
        '🌍 Around the Globe'
        '</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="quiz-subtitle">'
        'Test your knowledge of countries, '
        'capitals, flags, borders and global data.'
        '</div>',
        unsafe_allow_html=True,
    )


def display_page_header(
    title: str,
    subtitle: str | None = None,
) -> None:
    """
    Display a reusable page header.

    Parameters
    ----------
    title:
        Main page title.

    subtitle:
        Optional page subtitle.
    """

    st.markdown(
        f'<div class="quiz-title">'
        f'{title}'
        f'</div>',
        unsafe_allow_html=True,
    )

    if subtitle:

        st.markdown(
            f'<div class="quiz-subtitle">'
            f'{subtitle}'
            f'</div>',
            unsafe_allow_html=True,
        )


def display_back_button(
    target_page: str = "home",
    label: str = "← Back",
) -> None:
    """
    Display a reusable back-navigation button.

    Parameters
    ----------
    target_page:
        Page to navigate to.

    label:
        Button label.
    """

    if st.button(
        label,
        width="stretch",
    ):

        st.session_state.current_page = target_page

        st.session_state.show_leaderboard = (
            target_page == "leaderboard"
        )

        st.session_state.show_analysis = (
            target_page == "analysis"
        )

        st.rerun()