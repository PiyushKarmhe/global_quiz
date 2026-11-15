"""
Reusable application layout components.
"""

from __future__ import annotations

import streamlit as st

from around_globe.ui.styles import apply_styles
from around_globe.ui.components.background import (
    render_background_video,
)

_GLOBE_SVG = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/>'
    '<path d="M12 3c2.6 2.7 3.9 5.7 3.9 9s-1.3 6.3-3.9 9c-2.6-2.7-3.9-5.7-3.9-9S9.4 5.7 12 3z"/></svg>'
)


def configure_page() -> None:
    """Configure global page settings. Call once at app start."""

    st.set_page_config(
        page_title="Around the Globe Quiz",
        page_icon="🌍",
        layout="centered",
        initial_sidebar_state="collapsed",
    )

    render_background_video()
    apply_styles()


def display_header() -> None:
    """Display the application brand and tagline."""

    st.markdown(
        f"""
        <div class="brand">{_GLOBE_SVG}<span>Around the Globe</span></div>
        <div class="quiz-subtitle">
            Test your knowledge of countries, capitals, flags,
            borders and global data.
        </div>
        """,
        unsafe_allow_html=True,
    )


def display_page_header(title: str, subtitle: str | None = None) -> None:
    """Display a page title with an optional subtitle."""

    st.markdown(
        f'<div class="page-title">{title}</div>',
        unsafe_allow_html=True,
    )

    if subtitle:
        st.markdown(
            f'<div class="page-subtitle">{subtitle}</div>',
            unsafe_allow_html=True,
        )


def display_back_button(
    target_page: str = "home",
    label: str = "Back",
) -> None:
    """Display a back-navigation button."""

    if st.button(
        label,
        icon=":material/arrow_back:",
        width="stretch",
    ):
        st.session_state.current_page = target_page
        st.session_state.show_leaderboard = target_page == "leaderboard"
        st.session_state.show_analysis = target_page == "analysis"
        st.rerun()