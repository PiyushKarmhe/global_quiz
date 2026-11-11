"""
Around the Globe Quiz - Streamlit application.

The Streamlit layer is responsible for:
- player interaction
- presentation
- session state
- answer submission
- response-time measurement
- empirical logging
- leaderboard presentation
- analysis navigation
- developer/debug diagnostics
- final results presentation

Question generation remains in question_generator.py.
Quiz logic remains in quiz_engine.py.
Scoring remains in scoring.py.
Empirical logging remains in empirical_logging.py.
Leaderboard management remains in leaderboard.py.

Important data architecture:
    One row in quiz_responses.csv represents one answered question.

The empirical logging layer stores both:
    1. Question-generation metadata
    2. Player-response metadata

This allows the empirical dataset to be used as the single source
for later statistical and human-performance analysis.
"""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd
import streamlit as st

from around_globe.config import (
    ENABLE_ANALYSIS,
    ENABLE_DEBUG_PANEL,
    ENABLE_LEADERBOARD,
    MASTER_DATASET_FILENAME,
    PROCESSED_DATA_DIR,
)

from around_globe.empirical_logging import (
    append_empirical_record,
    build_empirical_record,
    create_quiz_seed,
    create_session_id,
)

from around_globe.leaderboard import (
    append_leaderboard_record,
    build_leaderboard_record,
    get_display_leaderboard,
    get_player_ranking,
    load_leaderboard,
)

from around_globe.question_generator import (
    generate_questions,
)

from around_globe.quiz_engine import (
    QuizSession,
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
# Styling
# ---------------------------------------------------------------------

st.markdown(
    """
    <style>

    .main {
        max-width: 900px;
        margin: auto;
    }

    .quiz-title {
        text-align: center;
        font-size: 2.5rem;
        font-weight: 700;
        margin-bottom: 0.2rem;
    }

    .quiz-subtitle {
        text-align: center;
        color: #666666;
        font-size: 1.05rem;
        margin-bottom: 2rem;
    }

    .question-card {
        padding: 1.5rem;
        border-radius: 16px;
        border: 1px solid #e6e6e6;
        background-color: #ffffff;
        margin-bottom: 1.2rem;
    }

    .feedback-card {
        padding: 1.5rem;
        border-radius: 16px;
        border: 1px solid #e6e6e6;
        background-color: #ffffff;
        margin-top: 1rem;
        margin-bottom: 1.2rem;
    }

    .result-card {
        padding: 1.5rem;
        border-radius: 16px;
        border: 1px solid #e6e6e6;
        background-color: #ffffff;
        margin-top: 1rem;
        text-align: center;
    }

    .leaderboard-card {
        padding: 1rem;
        border-radius: 16px;
        border: 1px solid #e6e6e6;
        background-color: #ffffff;
        margin-top: 1rem;
        margin-bottom: 1rem;
    }

    .rank-highlight {
        text-align: center;
        padding: 1rem;
        border-radius: 14px;
        border: 1px solid #e6e6e6;
        margin-bottom: 1rem;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------

DEFAULT_QUESTION_COUNT = 10

MASTER_DATASET_PATH = (
    PROCESSED_DATA_DIR
    / MASTER_DATASET_FILENAME
)


# ---------------------------------------------------------------------
# Session state
# ---------------------------------------------------------------------

def initialise_session() -> None:
    """
    Initialise Streamlit session state.

    Values are only created when they do not already exist, so Streamlit
    reruns do not accidentally reset the active quiz.
    """

    defaults = {
        # -------------------------------------------------------------
        # Quiz lifecycle
        # -------------------------------------------------------------
        "quiz_started": False,
        "quiz_finished": False,

        # -------------------------------------------------------------
        # Player/session identity
        # -------------------------------------------------------------
        "player_name": "",
        "quiz_seed": None,
        "session_id": None,

        # -------------------------------------------------------------
        # Active quiz object
        # -------------------------------------------------------------
        "quiz_session": None,

        # -------------------------------------------------------------
        # Question timing
        # -------------------------------------------------------------
        "question_shown_at": None,

        # -------------------------------------------------------------
        # Immutable question snapshot
        #
        # Kept available during the answer lifecycle so that the
        # exact question shown to the player can be logged.
        # -------------------------------------------------------------
        "question_logging_snapshot": None,

        # -------------------------------------------------------------
        # Answer-feedback state
        # -------------------------------------------------------------
        "answer_submitted": False,
        "last_answer_result": None,
        "last_question": None,
        "last_answer_question": None,
        "last_response_time": None,

        # -------------------------------------------------------------
        # Leaderboard / navigation
        # -------------------------------------------------------------
        "leaderboard_saved": False,
        "current_page": "home",
        "show_leaderboard": False,
        "show_analysis": False,
    }

    for key, value in defaults.items():

        if key not in st.session_state:
            st.session_state[key] = value


# ---------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------

def load_master_dataset() -> pd.DataFrame:
    """
    Load the processed country master dataset.

    Returns
    -------
    pandas.DataFrame
        Processed country-level master dataset.

    Raises
    ------
    FileNotFoundError
        If the processed master dataset does not exist.
    """

    if not MASTER_DATASET_PATH.exists():

        raise FileNotFoundError(
            f"Master dataset not found: "
            f"{MASTER_DATASET_PATH}"
        )

    return pd.read_csv(
        MASTER_DATASET_PATH
    )


# ---------------------------------------------------------------------
# Quiz management
# ---------------------------------------------------------------------

def start_quiz(
    player_name: str,
    question_count: int,
) -> None:
    """
    Create and initialise a new quiz session.

    Parameters
    ----------
    player_name:
        Name entered by the player.

    question_count:
        Number of questions to generate.
    """

    # ---------------------------------------------------------------
    # Load source dataset
    # ---------------------------------------------------------------

    df = load_master_dataset()

    # ---------------------------------------------------------------
    # Create reproducible quiz seed
    # ---------------------------------------------------------------

    quiz_seed = create_quiz_seed()

    rng = np.random.default_rng(
        quiz_seed
    )

    # ---------------------------------------------------------------
    # Generate questions
    # ---------------------------------------------------------------

    questions = generate_questions(
        df=df,
        n_questions=question_count,
        rng=rng,
    )

    # ---------------------------------------------------------------
    # Create unique session ID
    # ---------------------------------------------------------------

    session_id = create_session_id()

    # ---------------------------------------------------------------
    # Create quiz engine
    # ---------------------------------------------------------------

    quiz_session = QuizSession(
        questions=questions,
        session_id=session_id,
        quiz_seed=quiz_seed,
    )

    # ---------------------------------------------------------------
    # Store player/session information
    # ---------------------------------------------------------------

    st.session_state.player_name = (
        player_name.strip()
    )

    st.session_state.quiz_seed = (
        quiz_seed
    )

    st.session_state.session_id = (
        session_id
    )

    st.session_state.quiz_session = (
        quiz_session
    )

    # ---------------------------------------------------------------
    # Quiz lifecycle state
    # ---------------------------------------------------------------

    st.session_state.quiz_started = True
    st.session_state.quiz_finished = False

    # ---------------------------------------------------------------
    # Reset answer-feedback state
    # ---------------------------------------------------------------

    st.session_state.answer_submitted = False
    st.session_state.last_answer_result = None
    st.session_state.last_question = None
    st.session_state.last_answer_question = None
    st.session_state.last_response_time = None

    # ---------------------------------------------------------------
    # Reset leaderboard state
    # ---------------------------------------------------------------

    st.session_state.leaderboard_saved = False

    # ---------------------------------------------------------------
    # Reset question timing
    # ---------------------------------------------------------------

    st.session_state.question_shown_at = None

    # ---------------------------------------------------------------
    # Reset question snapshot
    # ---------------------------------------------------------------

    st.session_state.question_logging_snapshot = None

    # ---------------------------------------------------------------
    # Enter quiz page
    # ---------------------------------------------------------------

    st.session_state.current_page = "quiz"

    # ---------------------------------------------------------------
    # Clear optional page state
    # ---------------------------------------------------------------

    st.session_state.show_leaderboard = False
    st.session_state.show_analysis = False


def reset_quiz() -> None:
    """
    Reset the Streamlit session to the start screen.
    """

    for key in list(
        st.session_state.keys()
    ):
        del st.session_state[key]

    st.rerun()


# ---------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------

def display_header() -> None:
    """
    Display the application header.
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


# ---------------------------------------------------------------------
# Navigation
# ---------------------------------------------------------------------

def display_navigation_buttons() -> None:
    """
    Display navigation buttons available outside the active quiz.
    """

    columns = st.columns(2)

    # ---------------------------------------------------------------
    # Leaderboard
    # ---------------------------------------------------------------

    with columns[0]:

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

                st.session_state.show_analysis = (
                    False
                )

                st.rerun()

    # ---------------------------------------------------------------
    # Analysis
    # ---------------------------------------------------------------

    with columns[1]:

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


# ---------------------------------------------------------------------
# Leaderboard
# ---------------------------------------------------------------------

def display_leaderboard() -> None:
    """
    Display the global completed-quiz leaderboard.

    Each row represents one completed quiz session.

    The leaderboard is ranked primarily by weighted percentage,
    followed by weighted points and accuracy.
    """

    st.markdown(
        '<div class="quiz-title">'
        '🏆 Leaderboard'
        '</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="quiz-subtitle">'
        'Global ranking of completed quiz attempts'
        '</div>',
        unsafe_allow_html=True,
    )

    # ---------------------------------------------------------------
    # Load raw leaderboard
    # ---------------------------------------------------------------

    raw_leaderboard = load_leaderboard()

    if raw_leaderboard.empty:

        st.info(
            "No completed quiz attempts have "
            "been recorded yet."
        )

    else:

        # -----------------------------------------------------------
        # Summary statistics
        # -----------------------------------------------------------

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

        # -----------------------------------------------------------
        # Player-facing leaderboard
        # -----------------------------------------------------------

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


# ---------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------

def display_analysis() -> None:
    """
    Display the analysis dashboard entry point.

    The detailed dashboard will be added later.

    The future analysis dashboard will use
    data/empirical/quiz_responses.csv as its primary
    data source.
    """

    st.markdown(
        '<div class="quiz-title">'
        '📊 Analysis'
        '</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="quiz-subtitle">'
        'Statistical and empirical analysis of the quiz system'
        '</div>',
        unsafe_allow_html=True,
    )

    st.info(
        """
        The full analysis dashboard will be added after
        sufficient empirical player data has been collected.
        """
    )

    st.subheader(
        "Planned analysis"
    )

    st.markdown(
        """
        - Question-generation difficulty
        - Difficulty distributions
        - Human accuracy
        - Response times
        - Question-type performance
        - Algorithmic similarity vs. human difficulty
        - Difficulty calibration
        - Target-country sensitivity
        - Player performance
        - Weighted scoring analysis
        - Ranking-question difficulty
        """
    )

    st.divider()

    if st.button(
        "← Back",
        width="stretch",
    ):

        st.session_state.current_page = (
            "home"
        )

        st.session_state.show_analysis = (
            False
        )

        st.rerun()


# ---------------------------------------------------------------------
# Debug panel
# ---------------------------------------------------------------------

def display_debug_panel(
    question: dict,
) -> None:
    """
    Display developer/debug information for the
    current question.

    This panel is controlled by ENABLE_DEBUG_PANEL
    in config.py.
    """

    if not ENABLE_DEBUG_PANEL:
        return

    metadata = question.get(
        "metadata",
        {},
    )

    with st.sidebar:

        st.subheader(
            "🔧 Admin / Debug"
        )

        st.caption(
            "Developer diagnostics only."
        )

        # -----------------------------------------------------------
        # Basic question information
        # -----------------------------------------------------------

        st.markdown(
            "### Question Information"
        )

        st.write(
            "**Question ID:**",
            question.get(
                "question_id"
            ),
        )

        st.write(
            "**Question type:**",
            question.get(
                "question_type"
            ),
        )

        st.write(
            "**Difficulty:**",
            question.get(
                "difficulty"
            ),
        )

        st.write(
            "**Target country:**",
            question.get(
                "target_country"
            ),
        )

        st.write(
            "**Prompt:**",
            question.get(
                "prompt"
            ),
        )

        st.write(
            "**Correct answer:**",
            question.get(
                "correct_answer"
            ),
        )

        st.divider()

        # -----------------------------------------------------------
        # Answer options
        # -----------------------------------------------------------

        st.markdown(
            "### Answer Options"
        )

        for index, option in enumerate(
            question.get(
                "options",
                [],
            ),
            start=1,
        ):

            st.write(
                f"{index}. {option}"
            )

        st.divider()

        # -----------------------------------------------------------
        # Similarity diagnostics
        # -----------------------------------------------------------

        st.markdown(
            "### Similarity Diagnostics"
        )

        similarity_scores = metadata.get(
            "similarity_scores"
        )

        if similarity_scores:

            similarity_table = pd.DataFrame(
                [
                    {
                        "Option": option,
                        "Similarity": score,
                    }
                    for option, score
                    in similarity_scores.items()
                ]
            )

            similarity_table[
                "Similarity"
            ] = similarity_table[
                "Similarity"
            ].map(
                lambda value: f"{value:.4f}"
            )

            st.dataframe(
                similarity_table,
                width="stretch",
                hide_index=True,
            )

        else:

            st.caption(
                "No similarity scores available "
                "for this question."
            )

        # -----------------------------------------------------------
        # Selection probabilities
        # -----------------------------------------------------------

        selection_probabilities = metadata.get(
            "selection_probabilities"
        )

        if selection_probabilities:

            st.markdown(
                "### Selection Probabilities"
            )

            probability_table = pd.DataFrame(
                [
                    {
                        "Option": option,
                        "Probability": probability,
                    }
                    for option, probability
                    in selection_probabilities.items()
                ]
            )

            probability_table[
                "Probability"
            ] = probability_table[
                "Probability"
            ].map(
                lambda value: f"{value:.4f}"
            )

            st.dataframe(
                probability_table,
                width="stretch",
                hide_index=True,
            )

        # -----------------------------------------------------------
        # Generation metadata
        # -----------------------------------------------------------

        st.divider()

        st.markdown(
            "### Generation Metadata"
        )

        metadata_fields = [
            (
                "target_similarity",
                "Target similarity",
            ),
            (
                "difficulty_target_similarity",
                "Difficulty target similarity",
            ),
            (
                "similarity_calibration_tolerance",
                "Calibration tolerance",
            ),
            (
                "fixed_target",
                "Fixed target",
            ),
            (
                "difficulty_method",
                "Difficulty method",
            ),
            (
                "candidate_count",
                "Candidate count",
            ),
            (
                "candidate_pool_size",
                "Candidate pool size",
            ),
            (
                "numeric_column",
                "Numeric column",
            ),
            (
                "excluded_features",
                "Excluded features",
            ),
            (
                "calibration_method",
                "Calibration method",
            ),
            (
                "calibration_method_exposed_by_generator",
                "Calibration method exposed",
            ),
        ]

        for key, label in metadata_fields:

            if key in metadata:

                st.write(
                    f"**{label}:** "
                    f"{metadata[key]}"
                )

        # -----------------------------------------------------------
        # Full metadata
        # -----------------------------------------------------------

        with st.expander(
            "Full question metadata"
        ):

            st.json(
                metadata
            )


# ---------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------

def display_answer_feedback() -> None:
    """
    Display feedback for the submitted question.

    Feedback is displayed before the next question.

    For the final question, feedback is displayed before
    the final-results screen.
    """

    question = (
        st.session_state.last_answer_question
    )

    result = (
        st.session_state.last_answer_result
    )

    if (
        question is None
        or result is None
    ):
        return

    # ---------------------------------------------------------------
    # Header
    # ---------------------------------------------------------------

    st.markdown(
        '<div class="quiz-title">'
        '📝 Answer Feedback'
        '</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="quiz-subtitle">'
        'Review your answer before continuing.'
        '</div>',
        unsafe_allow_html=True,
    )

    # ---------------------------------------------------------------
    # Correct / incorrect
    # ---------------------------------------------------------------

    if result["is_correct"]:

        st.success(
            "Correct! 🎉"
        )

    else:

        st.error(
            "Incorrect."
        )

    # ---------------------------------------------------------------
    # Feedback card
    # ---------------------------------------------------------------

    st.markdown(
        '<div class="feedback-card">',
        unsafe_allow_html=True,
    )

    st.markdown(
        f"**Your answer:** "
        f"{result['selected_answer']}"
    )

    st.markdown(
        f"**Correct answer:** "
        f"{result['correct_answer']}"
    )

    st.markdown(
        f"**Difficulty:** "
        f"{result['difficulty'].title()}"
    )

    st.markdown(
        f"**Points earned:** "
        f"{result['weighted_points']:.2f}"
    )

    response_time = (
        st.session_state.last_response_time
    )

    if response_time is not None:

        st.markdown(
            f"**Response time:** "
            f"{response_time:.2f} seconds"
        )

    st.markdown(
        "</div>",
        unsafe_allow_html=True,
    )

    # ---------------------------------------------------------------
    # Continue
    # ---------------------------------------------------------------

    if result["quiz_finished"]:

        st.info(
            "That was the final question. "
            "Review your feedback above before "
            "viewing your final results."
        )

        if st.button(
            "🏁 View Final Results",
            type="primary",
            width="stretch",
        ):

            st.session_state.answer_submitted = (
                False
            )

            st.session_state.quiz_finished = (
                True
            )

            st.session_state.last_answer_result = (
                None
            )

            st.session_state.last_answer_question = (
                None
            )

            st.session_state.last_response_time = (
                None
            )

            st.session_state.current_page = (
                "results"
            )

            st.rerun()

    else:

        if st.button(
            "Next Question →",
            type="primary",
            width="stretch",
        ):

            st.session_state.answer_submitted = (
                False
            )

            st.session_state.last_answer_result = (
                None
            )

            st.session_state.last_answer_question = (
                None
            )

            st.session_state.last_response_time = (
                None
            )

            st.session_state.question_shown_at = (
                None
            )

            st.session_state.question_logging_snapshot = (
                None
            )

            st.rerun()


# ---------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------

def display_results() -> None:
    """
    Display final quiz results and player ranking.
    """

    quiz_session: QuizSession = (
        st.session_state.quiz_session
    )

    results = (
        quiz_session.get_results()
    )

    # ---------------------------------------------------------------
    # Ensure completed quiz is saved to leaderboard
    # ---------------------------------------------------------------

    if not st.session_state.leaderboard_saved:

        leaderboard_record = (
            build_leaderboard_record(
                player_name=(
                    st.session_state.player_name
                ),
                results=results,
            )
        )

        append_leaderboard_record(
            leaderboard_record
        )

        st.session_state.leaderboard_saved = (
            True
        )

    # ---------------------------------------------------------------
    # Header
    # ---------------------------------------------------------------

    st.markdown(
        '<div class="quiz-title">'
        '🎉 Quiz Complete!'
        '</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        f"### Well done, "
        f"{st.session_state.player_name}!"
    )

    # ---------------------------------------------------------------
    # Main score metrics
    # ---------------------------------------------------------------

    col1, col2, col3 = st.columns(3)

    with col1:

        st.metric(
            "Correct",
            results["correct_answers"],
        )

    with col2:

        st.metric(
            "Accuracy",
            f'{results["accuracy_percentage"]:.1f}%',
        )

    with col3:

        st.metric(
            "Weighted Score",
            f'{results["weighted_percentage"]:.1f}%',
        )

    st.divider()

    # ---------------------------------------------------------------
    # Ranking
    # ---------------------------------------------------------------

    st.subheader(
        "🏆 Your Ranking"
    )

    ranking = get_player_ranking(
        st.session_state.session_id
    )

    if ranking is not None:

        rank_col1, rank_col2 = st.columns(2)

        with rank_col1:

            st.metric(
                "Rank",
                f"#{ranking['rank']}",
            )

        with rank_col2:

            st.metric(
                "Completed Quizzes",
                ranking["total_players"],
            )

        st.success(
            f"🏆 You ranked "
            f"**#{ranking['rank']} out of "
            f"{ranking['total_players']} "
            f"completed quizzes**"
        )

        st.caption(
            f"Your weighted score: "
            f"{ranking['weighted_percentage']:.1f}%"
        )

    else:

        st.info(
            "Your leaderboard ranking is "
            "not available yet."
        )

    st.divider()

    # ---------------------------------------------------------------
    # Quiz summary
    # ---------------------------------------------------------------

    st.subheader(
        "Quiz Summary"
    )

    summary_col1, summary_col2 = st.columns(2)

    with summary_col1:

        st.write(
            f'**Questions answered:** '
            f'{results["answered_questions"]} / '
            f'{results["total_questions"]}'
        )

        st.write(
            f'**Correct answers:** '
            f'{results["correct_answers"]}'
        )

    with summary_col2:

        st.write(
            f'**Weighted points:** '
            f'{results["weighted_points"]:.2f} / '
            f'{results["maximum_weight"]:.2f}'
        )

        st.write(
            f'**Accuracy:** '
            f'{results["accuracy_percentage"]:.1f}%'
        )

    st.divider()

    # ---------------------------------------------------------------
    # Session information
    # ---------------------------------------------------------------

    with st.expander(
        "Session details"
    ):

        st.write(
            f'Session ID: '
            f'`{results["session_id"]}`'
        )

        st.write(
            f'Quiz seed: '
            f'`{results["quiz_seed"]}`'
        )

    st.divider()

    # ---------------------------------------------------------------
    # Navigation
    # ---------------------------------------------------------------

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

    st.divider()

    # ---------------------------------------------------------------
    # Play again
    # ---------------------------------------------------------------

    if st.button(
        "🔄 Play Again",
        type="primary",
        width="stretch",
    ):

        reset_quiz()


# ---------------------------------------------------------------------
# Question screen
# ---------------------------------------------------------------------

def display_question() -> None:
    """
    Display the current question and handle answer submission.

    The complete generated question object is passed to
    build_empirical_record() when the answer is submitted.

    This is important because the empirical dataset must preserve
    question-generation information together with player-response
    information.
    """

    quiz_session: QuizSession = (
        st.session_state.quiz_session
    )

    question = (
        quiz_session.get_current_question_full()
    )

    # ---------------------------------------------------------------
    # Safety check
    # ---------------------------------------------------------------

    if question is None:

        st.session_state.quiz_finished = True
        st.session_state.current_page = (
            "results"
        )

        st.rerun()

    # ---------------------------------------------------------------
    # Debug panel
    # ---------------------------------------------------------------

    display_debug_panel(
        question
    )

    # ---------------------------------------------------------------
    # Question header
    # ---------------------------------------------------------------

    question_number = (
        quiz_session.current_question_number
    )

    total_questions = (
        quiz_session.total_questions
    )

    progress = (
        question_number
        / total_questions
    )

    st.progress(
        progress
    )

    col1, col2, col3 = st.columns(
        [2, 3, 2]
    )

    with col1:

        st.caption(
            f"Question {question_number} "
            f"of {total_questions}"
        )

    with col2:

        st.caption(
            f"Player: "
            f"{st.session_state.player_name}"
        )

    with col3:

        st.caption(
            f"Difficulty: "
            f"{question['difficulty'].title()}"
        )

    st.divider()

    # ---------------------------------------------------------------
    # Question card
    # ---------------------------------------------------------------

    st.markdown(
        '<div class="question-card">',
        unsafe_allow_html=True,
    )

    st.markdown(
        f"### {question['prompt']}"
    )

    flag_url = (
        question
        .get("metadata", {})
        .get("flag_url")
    )

    if flag_url:

        st.image(
            flag_url,
            width=220,
        )

    st.markdown(
        "</div>",
        unsafe_allow_html=True,
    )

    # ---------------------------------------------------------------
    # Timestamp
    # ---------------------------------------------------------------

    if (
        st.session_state.question_shown_at
        is None
    ):

        st.session_state.question_shown_at = (
            datetime.now(timezone.utc)
        )

        # -----------------------------------------------------------
        # Preserve the exact question shown to the player.
        #
        # This snapshot is not required for the current answer flow,
        # but provides an explicit immutable reference for empirical
        # logging during the current question lifecycle.
        # -----------------------------------------------------------

        st.session_state.question_logging_snapshot = (
            question.copy()
        )

    # ---------------------------------------------------------------
    # Answer
    # ---------------------------------------------------------------

    selected_answer = st.radio(
        "Select your answer:",
        options=question["options"],
        index=None,
        key=(
            f"answer_"
            f"{question['question_id']}"
        ),
    )

    # ---------------------------------------------------------------
    # Submit button
    # ---------------------------------------------------------------

    submit_clicked = st.button(
        "Submit Answer",
        type="primary",
        disabled=selected_answer is None,
        width="stretch",
    )

    if not submit_clicked:
        return

    # ---------------------------------------------------------------
    # Submission timestamp
    # ---------------------------------------------------------------

    timestamp_answer_submitted = (
        datetime.now(timezone.utc)
    )

    timestamp_question_shown = (
        st.session_state.question_shown_at
    )

    # ---------------------------------------------------------------
    # Response-time calculation
    # ---------------------------------------------------------------

    response_time_seconds = (
        timestamp_answer_submitted
        - timestamp_question_shown
    ).total_seconds()

    st.session_state.last_response_time = (
        response_time_seconds
    )

    # ---------------------------------------------------------------
    # Submit answer to quiz engine
    # ---------------------------------------------------------------

    answer_result = (
        quiz_session.submit_answer(
            selected_answer
        )
    )

    # ---------------------------------------------------------------
    # Build empirical record
    # ---------------------------------------------------------------
    #
    # IMPORTANT:
    #
    # The complete question object is passed here rather than only
    # the answer result.
    #
    # build_empirical_record() is responsible for extracting:
    #
    #   - question identity
    #   - question type
    #   - requested/generated difficulty
    #   - target similarity
    #   - target-country information
    #   - option similarities
    #   - ranking diagnostics
    #   - calibration diagnostics
    #   - generation metadata
    #   - player response information
    #
    # This keeps the Streamlit layer independent from the exact
    # empirical CSV schema.
    # ---------------------------------------------------------------

    empirical_record = (
        build_empirical_record(
            session_id=(
                st.session_state.session_id
            ),
            player_name=(
                st.session_state.player_name
            ),
            quiz_seed=(
                st.session_state.quiz_seed
            ),
            question=(
                st.session_state.question_logging_snapshot
                or question
            ),
            question_number=(
                question_number
            ),
            timestamp_question_shown=(
                timestamp_question_shown
            ),
            timestamp_answer_submitted=(
                timestamp_answer_submitted
            ),
            selected_answer=(
                selected_answer
            ),
            is_correct=(
                answer_result["is_correct"]
            ),
            difficulty_weight=(
                answer_result["difficulty_weight"]
            ),
            weighted_points=(
                answer_result["weighted_points"]
            ),
        )
    )

    # ---------------------------------------------------------------
    # Persist empirical record immediately
    # ---------------------------------------------------------------
    #
    # The record is written immediately after the answer is submitted.
    # This means a later browser refresh or session interruption does
    # not lose already completed question-level observations.
    # ---------------------------------------------------------------

    append_empirical_record(
        empirical_record
    )

    # ---------------------------------------------------------------
    # Store feedback state
    # ---------------------------------------------------------------

    st.session_state.last_answer_result = (
        answer_result
    )

    st.session_state.last_answer_question = (
        question
    )

    st.session_state.answer_submitted = True

    # ---------------------------------------------------------------
    # Save completed quiz to leaderboard
    # ---------------------------------------------------------------
    #
    # This is deliberately done only once.
    #
    # Streamlit reruns the script frequently, so the flag prevents
    # the same completed session from being appended repeatedly.
    #
    # The final feedback screen is still shown before the results page.
    # ---------------------------------------------------------------

    if (
        answer_result["quiz_finished"]
        and not st.session_state.leaderboard_saved
    ):

        results = (
            quiz_session.get_results()
        )

        leaderboard_record = (
            build_leaderboard_record(
                player_name=(
                    st.session_state.player_name
                ),
                results=results,
            )
        )

        append_leaderboard_record(
            leaderboard_record
        )

        st.session_state.leaderboard_saved = (
            True
        )

    # ---------------------------------------------------------------
    # Rerun so that feedback is displayed
    # ---------------------------------------------------------------

    st.rerun()


# ---------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------

initialise_session()

display_header()


# ---------------------------------------------------------------------
# Global page routing
# ---------------------------------------------------------------------

if (
    st.session_state.current_page
    == "leaderboard"
):

    display_leaderboard()
    st.stop()


if (
    st.session_state.current_page
    == "analysis"
):

    display_analysis()
    st.stop()


# ---------------------------------------------------------------------
# Results screen
# ---------------------------------------------------------------------

if (
    st.session_state.quiz_finished
):

    display_results()
    st.stop()


# ---------------------------------------------------------------------
# Feedback screen
# ---------------------------------------------------------------------

if (
    st.session_state.answer_submitted
):

    display_answer_feedback()
    st.stop()


# ---------------------------------------------------------------------
# Start screen
# ---------------------------------------------------------------------

if not st.session_state.quiz_started:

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

                start_quiz(
                    player_name=(
                        player_name
                    ),
                    question_count=(
                        question_count
                    ),
                )

            st.rerun()

    st.divider()

    display_navigation_buttons()

    st.stop()


# ---------------------------------------------------------------------
# Quiz screen
# ---------------------------------------------------------------------

display_question()