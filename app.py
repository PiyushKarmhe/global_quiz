"""
Around the Globe Quiz - Streamlit application.

The Streamlit layer is responsible for:
- player interaction
- presentation
- session state
- answer submission
- response-time measurement
- empirical logging
- final results presentation

Question generation remains in question_generator.py.
Quiz logic remains in quiz_engine.py.
Scoring remains in scoring.py.
"""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd
import streamlit as st

from around_globe.config import (
    MASTER_DATASET_FILENAME,
    PROCESSED_DATA_DIR,
)

from around_globe.empirical_logging import (
    append_empirical_record,
    build_empirical_record,
    create_quiz_seed,
    create_session_id,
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

    .difficulty-badge {
        display: inline-block;
        padding: 0.35rem 0.8rem;
        border-radius: 999px;
        font-size: 0.85rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.03em;
    }

    .result-card {
        padding: 1.5rem;
        border-radius: 16px;
        border: 1px solid #e6e6e6;
        margin-top: 1rem;
        text-align: center;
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
# Helper functions
# ---------------------------------------------------------------------

def load_master_dataset() -> pd.DataFrame:
    """
    Load the processed country master dataset.
    """

    if not MASTER_DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Master dataset not found: "
            f"{MASTER_DATASET_PATH}"
        )

    return pd.read_csv(
        MASTER_DATASET_PATH
    )


def initialise_session() -> None:
    """
    Initialise Streamlit session state.
    """

    defaults = {
        "quiz_started": False,
        "quiz_finished": False,
        "player_name": "",
        "quiz_seed": None,
        "session_id": None,
        "quiz_session": None,
        "question_shown_at": None,
        "last_answer_result": None,
    }

    for key, value in defaults.items():

        if key not in st.session_state:
            st.session_state[key] = value


def start_quiz(
    player_name: str,
    question_count: int,
) -> None:
    """
    Create and initialise a new quiz session.
    """

    df = load_master_dataset()

    quiz_seed = create_quiz_seed()

    rng = np.random.default_rng(
        quiz_seed
    )

    questions = generate_questions(
        df=df,
        n_questions=question_count,
        rng=rng,
    )

    session_id = create_session_id()

    quiz_session = QuizSession(
        questions=questions,
        session_id=session_id,
        quiz_seed=quiz_seed,
    )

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

    st.session_state.quiz_started = True
    st.session_state.quiz_finished = False
    st.session_state.last_answer_result = None

    st.session_state.question_shown_at = None


def reset_quiz() -> None:
    """
    Reset the Streamlit session to the start screen.
    """

    for key in list(
        st.session_state.keys()
    ):
        del st.session_state[key]

    st.rerun()


def display_header() -> None:
    """Display the application header."""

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


def display_results() -> None:
    """
    Display final quiz results.
    """

    quiz_session: QuizSession = (
        st.session_state.quiz_session
    )

    results = quiz_session.get_results()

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

    st.subheader("Quiz Summary")

    st.write(
        f'Questions answered: '
        f'{results["answered_questions"]} / '
        f'{results["total_questions"]}'
    )

    st.write(
        f'Weighted points earned: '
        f'{results["weighted_points"]:.2f} / '
        f'{results["maximum_weight"]:.2f}'
    )

    st.write(
        f'Session ID: '
        f'`{results["session_id"]}`'
    )

    st.write(
        f'Quiz seed: '
        f'`{results["quiz_seed"]}`'
    )

    st.divider()

    if st.button(
        "Play Again",
        type="primary",
        use_container_width=True,
    ):
        reset_quiz()


# ---------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------

initialise_session()

display_header()


# ---------------------------------------------------------------------
# Start screen
# ---------------------------------------------------------------------

if not st.session_state.quiz_started:

    st.markdown("## Welcome!")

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
        "Start Quiz",
        type="primary",
        use_container_width=True,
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
                    player_name=player_name,
                    question_count=question_count,
                )

            st.rerun()


# ---------------------------------------------------------------------
# Results screen
# ---------------------------------------------------------------------

elif st.session_state.quiz_finished:

    display_results()


# ---------------------------------------------------------------------
# Quiz screen
# ---------------------------------------------------------------------

else:

    quiz_session: QuizSession = (
        st.session_state.quiz_session
    )

    question = (
        quiz_session.get_current_question_full()
    )

    if question is None:

        st.session_state.quiz_finished = True

        st.rerun()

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
        (question_number - 1)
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
    # Question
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

    if st.session_state.question_shown_at is None:
        st.session_state.question_shown_at = (
            datetime.now(timezone.utc)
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
    # Submit
    # ---------------------------------------------------------------

    submit_clicked = st.button(
        "Submit Answer",
        type="primary",
        disabled=selected_answer is None,
        use_container_width=True,
    )

    if submit_clicked:

        timestamp_answer_submitted = (
            datetime.now(timezone.utc)
        )

        timestamp_question_shown = (
            st.session_state.question_shown_at
        )

        # Submit to quiz engine.
        answer_result = (
            quiz_session.submit_answer(
                selected_answer
            )
        )

        # Build empirical record using the
        # complete generated question.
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
                question=question,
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
            )
        )

        # Persist immediately.
        append_empirical_record(
            empirical_record
        )

        st.session_state.last_answer_result = (
            answer_result
        )

        if answer_result["quiz_finished"]:

            st.session_state.quiz_finished = True

        else:

            st.session_state.question_shown_at = None

        st.rerun()

# ---------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------

if (
    st.session_state.last_answer_result
    is not None
    and not st.session_state.quiz_finished
):

    result = (
        st.session_state.last_answer_result
    )

    if result["is_correct"]:
        st.success(
            "Correct! 🎉"
        )
    else:
        st.error(
            "Incorrect."
        )

    st.write(
        f'Correct answer: '
        f'**{result["correct_answer"]}**'
    )