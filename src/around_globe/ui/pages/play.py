"""
Quiz-play pages and lifecycle management.

This module contains the Streamlit presentation layer for:

- quiz creation
- question display
- answer submission
- answer feedback
- final results
- developer diagnostics

Question generation remains in question_generator.py.
Quiz logic remains in quiz_engine.py.
Scoring remains in scoring.py.
Empirical logging remains in empirical_logging.py.
Leaderboard persistence remains in leaderboard.py.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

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
    get_player_ranking,
)

from around_globe.question_generator import (
    generate_questions,
)

from around_globe.quiz_engine import (
    QuizSession,
)

from around_globe.ui.layout import (
    display_page_header,
)


MASTER_DATASET_PATH = (
    PROCESSED_DATA_DIR
    / MASTER_DATASET_FILENAME
)

def initialize_session() -> None:
    """
    Initialise required Streamlit session-state variables.

    This function is called once on every application rerun.
    Existing values are preserved so that quiz progress is not lost.
    """

    defaults = {
        "quiz_started": False,
        "quiz_finished": False,
        "player_name": "",
        "quiz_seed": None,
        "session_id": None,
        "quiz_session": None,
        "question_shown_at": None,
        "question_logging_snapshot": None,
        "answer_submitted": False,
        "last_answer_result": None,
        "last_question": None,
        "last_answer_question": None,
        "last_response_time": None,
        "leaderboard_saved": False,
        "current_page": "home",
        "show_leaderboard": False,
        "show_analysis": False,
    }

    for key, default_value in defaults.items():

        if key not in st.session_state:
            st.session_state[key] = default_value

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

    st.session_state.answer_submitted = False
    st.session_state.last_answer_result = None
    st.session_state.last_question = None
    st.session_state.last_answer_question = None
    st.session_state.last_response_time = None

    st.session_state.leaderboard_saved = False

    st.session_state.question_shown_at = None

    st.session_state.question_logging_snapshot = None

    st.session_state.current_page = "quiz"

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


def display_debug_panel(
    question: dict[str, Any],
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

        with st.expander(
            "Full question metadata"
        ):

            st.json(
                metadata
            )


def display_answer_feedback() -> None:
    """
    Display feedback for the submitted question.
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

    display_page_header(
        "📝 Answer Feedback",
        "Review your answer before continuing.",
    )

    if result["is_correct"]:

        st.success(
            "Correct! 🎉"
        )

    else:

        st.error(
            "Incorrect."
        )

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

    display_page_header(
        "🎉 Quiz Complete!",
        f"Well done, "
        f"{st.session_state.player_name}!",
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

    if st.button(
        "🔄 Play Again",
        type="primary",
        width="stretch",
    ):

        reset_quiz()


def display_question() -> None:
    """
    Display the current question and handle answer submission.
    """

    quiz_session: QuizSession = (
        st.session_state.quiz_session
    )

    question = (
        quiz_session.get_current_question_full()
    )

    if question is None:

        st.session_state.quiz_finished = True
        st.session_state.current_page = (
            "results"
        )

        st.rerun()

    display_debug_panel(
        question
    )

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

    if (
        st.session_state.question_shown_at
        is None
    ):

        st.session_state.question_shown_at = (
            datetime.now(timezone.utc)
        )

        st.session_state.question_logging_snapshot = (
            question.copy()
        )

    selected_answer = st.radio(
        "Select your answer:",
        options=question["options"],
        index=None,
        key=(
            f"answer_"
            f"{question['question_id']}"
        ),
    )

    submit_clicked = st.button(
        "Submit Answer",
        type="primary",
        disabled=selected_answer is None,
        width="stretch",
    )

    if not submit_clicked:
        return

    timestamp_answer_submitted = (
        datetime.now(timezone.utc)
    )

    timestamp_question_shown = (
        st.session_state.question_shown_at
    )

    response_time_seconds = (
        timestamp_answer_submitted
        - timestamp_question_shown
    ).total_seconds()

    st.session_state.last_response_time = (
        response_time_seconds
    )

    answer_result = (
        quiz_session.submit_answer(
            selected_answer
        )
    )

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

    append_empirical_record(
        empirical_record
    )

    st.session_state.last_answer_result = (
        answer_result
    )

    st.session_state.last_answer_question = (
        question
    )

    st.session_state.answer_submitted = True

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

    st.rerun()


def render() -> None:
    """
    Render the active quiz page.

    This function routes between:

    - question
    - answer feedback
    - final results
    """

    if st.session_state.quiz_finished:

        display_results()
        return

    if st.session_state.answer_submitted:

        display_answer_feedback()
        return

    display_question()