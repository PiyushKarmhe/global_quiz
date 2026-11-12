"""
Navigation and page routing for the Around the Globe Quiz.

This module is responsible for:

- Main application navigation
- Analysis sub-navigation
- Updating Streamlit navigation state
- Routing to the correct page renderer
"""

from __future__ import annotations

import importlib

import streamlit as st

from around_globe.config import (
    ENABLE_ANALYSIS,
    ENABLE_LEADERBOARD,
)


MAIN_PAGES = {
    "home": "Home",
    "quiz": "Play Quiz",
    "results": "Results",
    "leaderboard": "Leaderboard",
    "analysis": "Analysis",
}


ANALYSIS_PAGES = {
    "overview": (
        "Overview",
        "around_globe.ui.pages.analysis.overview",
    ),
    "data_quality": (
        "Data quality",
        "around_globe.ui.pages.analysis.data_quality",
    ),
    "algorithmic_similarity": (
        "Algorithmic difficulty — similarity",
        "around_globe.ui.pages.analysis.algorithmic_similarity",
    ),
    "algorithmic_ranking": (
        "Algorithmic difficulty — ranking",
        "around_globe.ui.pages.analysis.algorithmic_ranking",
    ),
    "calibration": (
        "Target calibration",
        "around_globe.ui.pages.analysis.calibration",
    ),
    "human_performance": (
        "Human performance",
        "around_globe.ui.pages.analysis.human_performance",
    ),
    "human_hypothesis_tests": (
        "Human hypothesis testing",
        "around_globe.ui.pages.analysis.human_hypothesis_tests",
    ),
    "question_type_analysis": (
        "Question-type analysis",
        "around_globe.ui.pages.analysis.question_type_analysis",
    ),
    "item_analysis": (
        "Item analysis",
        "around_globe.ui.pages.analysis.item_analysis",
    ),
}


def navigate_to(page: str) -> None:
    """
    Navigate to a main application page.

    Parameters
    ----------
    page:
        Main page key.
    """

    if page not in MAIN_PAGES:
        raise ValueError(
            f"Unknown main page: {page}"
        )

    st.session_state.current_page = page

    if page == "analysis":

        if "analysis_page" not in st.session_state:
            st.session_state.analysis_page = "overview"


def navigate_to_analysis(page: str) -> None:
    """
    Navigate to an analysis subpage.

    Parameters
    ----------
    page:
        Analysis page key.
    """

    if page not in ANALYSIS_PAGES:
        raise ValueError(
            f"Unknown analysis page: {page}"
        )

    st.session_state.current_page = "analysis"
    st.session_state.analysis_page = page


def render_main_navigation() -> None:
    """
    Render the global navigation used by pages where
    global navigation is appropriate.
    """

    columns = st.columns(3)

    with columns[0]:

        if st.button(
            "🏠 Home",
            width="stretch",
            key="nav_home",
        ):

            navigate_to("home")
            st.rerun()

    with columns[1]:

        if ENABLE_LEADERBOARD:

            if st.button(
                "🏆 Leaderboard",
                width="stretch",
                key="nav_leaderboard",
            ):

                navigate_to("leaderboard")
                st.rerun()

    with columns[2]:

        if ENABLE_ANALYSIS:

            if st.button(
                "📊 Analysis",
                width="stretch",
                key="nav_analysis",
            ):

                navigate_to("analysis")
                st.rerun()


def render_analysis_navigation() -> None:
    """
    Render navigation between analysis sections.
    """

    if not ENABLE_ANALYSIS:
        return

    current_page = st.session_state.get(
        "analysis_page",
        "overview",
    )

    if current_page not in ANALYSIS_PAGES:

        current_page = "overview"

        st.session_state.analysis_page = (
            current_page
        )

    labels = {
        key: value[0]
        for key, value in ANALYSIS_PAGES.items()
    }

    page_keys = list(labels.keys())

    selected_page = st.radio(
        "Analysis section",
        options=page_keys,
        index=page_keys.index(
            current_page
        ),
        format_func=lambda key: labels[key],
        horizontal=True,
        label_visibility="collapsed",
        key="analysis_navigation",
    )

    if selected_page != current_page:

        st.session_state.analysis_page = (
            selected_page
        )

        st.rerun()


def render_analysis_page() -> None:
    """
    Dynamically import and render the selected analysis page.
    """

    if not ENABLE_ANALYSIS:

        st.warning(
            "Analysis is currently disabled."
        )

        return

    page_key = st.session_state.get(
        "analysis_page",
        "overview",
    )

    if page_key not in ANALYSIS_PAGES:

        page_key = "overview"

        st.session_state.analysis_page = (
            page_key
        )

    _, module_path = ANALYSIS_PAGES[
        page_key
    ]

    module = importlib.import_module(
        module_path
    )

    if not hasattr(module, "render"):

        raise AttributeError(
            f"Analysis module '{module_path}' "
            f"does not define a render() function."
        )

    module.render()


def render_analysis() -> None:
    """
    Render the analysis section.
    """

    if not ENABLE_ANALYSIS:
        return

    st.title("📊 Analysis")

    st.caption(
        "Statistical validation and empirical "
        "performance analysis"
    )

    render_analysis_navigation()

    st.divider()

    render_analysis_page()

    st.divider()

    render_main_navigation()


def route_current_page() -> None:
    """
    Route the application to the currently selected page.
    """

    current_page = st.session_state.get(
        "current_page",
        "home",
    )

    # -------------------------
    # Home
    # -------------------------

    if current_page == "home":

        from around_globe.ui.pages.home import (
            render_home,
        )

        from around_globe.ui.pages.play import (
            start_quiz,
        )

        render_home(
            start_quiz_callback=start_quiz,
        )

        return

    # -------------------------
    # Quiz
    # -------------------------

    if current_page == "quiz":

        from around_globe.ui.pages.play import (
            render,
        )

        render()

        return

    # -------------------------
    # Results
    # -------------------------

    if current_page == "results":

        from around_globe.ui.pages.play import (
            display_results,
        )

        display_results()

        return

    # -------------------------
    # Leaderboard
    # -------------------------

    if (
        current_page == "leaderboard"
        and ENABLE_LEADERBOARD
    ):

        from around_globe.ui.pages.leaderboard import (
            render,
        )

        render()

        return

    # -------------------------
    # Analysis
    # -------------------------

    if (
        current_page == "analysis"
        and ENABLE_ANALYSIS
    ):

        render_analysis()

        return

    # -------------------------
    # Fallback
    # -------------------------

    st.session_state.current_page = "home"

    from around_globe.ui.pages.home import (
        render_home,
    )

    from around_globe.ui.pages.play import (
        start_quiz,
    )

    render_home(
        start_quiz_callback=start_quiz,
    )