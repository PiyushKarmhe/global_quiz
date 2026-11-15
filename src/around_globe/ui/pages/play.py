"""
Quiz-play pages and lifecycle management.

Presentation layer for quiz creation, question display, answer
submission, answer feedback, final results and developer diagnostics.

Question generation   -> question_generator.py
Quiz logic            -> quiz_engine.py
Scoring               -> scoring.py
Empirical logging     -> empirical_logging.py
Leaderboard storage   -> leaderboard.py
"""

from __future__ import annotations

from datetime import datetime, timezone
from html import escape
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
from around_globe.question_generator import generate_questions
from around_globe.quiz_engine import QuizSession
from around_globe.ui.layout import display_page_header


MASTER_DATASET_PATH = PROCESSED_DATA_DIR / MASTER_DATASET_FILENAME


# ======================================================================
# SESSION + LIFECYCLE  (logic unchanged)
# ======================================================================

def initialize_session() -> None:
    """Initialise required session-state variables (existing values kept)."""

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
    """Load the processed country master dataset."""

    if not MASTER_DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Master dataset not found: {MASTER_DATASET_PATH}"
        )

    return pd.read_csv(MASTER_DATASET_PATH)


def start_quiz(player_name: str, question_count: int) -> None:
    """Create and initialise a new quiz session."""

    df = load_master_dataset()

    quiz_seed = create_quiz_seed()
    rng = np.random.default_rng(quiz_seed)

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

    st.session_state.player_name = player_name.strip()
    st.session_state.quiz_seed = quiz_seed
    st.session_state.session_id = session_id
    st.session_state.quiz_session = quiz_session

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
    """Reset the Streamlit session to the start screen."""

    for key in list(st.session_state.keys()):
        del st.session_state[key]

    st.rerun()


# ======================================================================
# SMALL HTML HELPERS
# ======================================================================

def _chip(text: str, accent: bool = False, extra: str = "") -> str:
    cls = "chip is-accent" if accent else "chip"
    if extra:
        cls = f"chip {extra}"
    return f'<span class="{cls}">{escape(str(text))}</span>'


def _difficulty_tone(difficulty: Any) -> str:
    level = str(difficulty or "").strip().lower()
    return f"diff-{level}" if level in {"easy", "medium", "hard"} else ""


def _difficulty_chip(difficulty: Any) -> str:
    tone = _difficulty_tone(difficulty)
    label = escape(str(difficulty).title())
    return (
        f'<span class="chip {tone}"><span class="dot"></span>'
        f"Difficulty: {label}</span>"
    )


def _stat_tile(icon: str, value: str, label: str, tone: str = "") -> str:
    return (
        '<div class="stat-tile">'
        f'<div class="stat-icon">{icon}</div>'
        f'<div class="stat-value {tone}">{escape(str(value))}</div>'
        f'<div class="stat-label">{escape(label)}</div>'
        "</div>"
    )


def _progress_html(fraction: float) -> str:
    pct = max(0.0, min(1.0, fraction)) * 100
    return (
        '<div class="progress" role="progressbar" '
        f'aria-valuenow="{pct:.0f}" aria-valuemin="0" aria-valuemax="100">'
        f'<div class="progress-fill" style="width:{pct:.1f}%"></div></div>'
    )


def _select_answer(key: str, value: Any) -> None:
    """Button callback: remember the chosen option for this question."""
    st.session_state[key] = value


def _pretty(value: Any) -> str:
    return str(value or "").replace("_", " ").strip().title()


# ======================================================================
# DEBUG PANEL (sidebar, developer only)
# ======================================================================

def _dbg_card(icon: str, title: str, inner: str) -> str:
    return (
        '<div class="dbg-card">'
        f'<div class="dbg-title"><span>{icon}</span>{escape(title)}</div>'
        f"{inner}</div>"
    )


def _dbg_row(key: str, value: Any) -> str:
    return (
        '<div class="dbg-row">'
        f'<span class="dbg-key">{escape(key)}</span>'
        f'<span class="dbg-val">{escape(str(value))}</span></div>'
    )


def _dbg_bars(values: dict[str, float], correct: Any) -> str:
    """Horizontal bars, scaled to the largest value."""

    numeric = {}
    for name, value in values.items():
        try:
            numeric[str(name)] = float(value)
        except (TypeError, ValueError):
            numeric[str(name)] = 0.0

    top = max((abs(v) for v in numeric.values()), default=0.0) or 1.0

    rows = []
    for name, value in numeric.items():
        width = max(2.0, abs(value) / top * 100)
        css = "dbg-bar is-correct" if name == str(correct) else "dbg-bar"
        rows.append(
            f'<div class="{css}"><div class="lbl"><span>{escape(name)}</span>'
            f"<b>{value:.4f}</b></div>"
            f'<div class="track"><div class="fill" style="width:{width:.1f}%">'
            "</div></div></div>"
        )
    return "".join(rows)


def display_debug_panel(question: dict[str, Any]) -> None:
    """Developer diagnostics for the current question (config-controlled)."""

    if not ENABLE_DEBUG_PANEL:
        return

    metadata = question.get("metadata", {})
    correct = question.get("correct_answer")

    with st.sidebar:

        st.markdown(
            f"""
            <div class="dbg-head">
                <div class="dbg-ico">🔧</div>
                <div>
                    <div class="dbg-h1">Admin / Debug</div>
                    <div class="dbg-h2">Developer diagnostics only</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        difficulty = question.get("difficulty")
        question_rows = "".join(
            [
                _dbg_row("Question ID", question.get("question_id")),
                _dbg_row("Type", question.get("question_type")),
                (
                    '<div class="dbg-row"><span class="dbg-key">Difficulty</span>'
                    f'<span class="dbg-val">{_difficulty_chip(difficulty)}</span></div>'
                ),
                _dbg_row("Target country", question.get("target_country")),
                _dbg_row("Prompt", question.get("prompt")),
                _dbg_row("Correct answer", correct),
            ]
        )
        st.markdown(
            _dbg_card("❓", "Question", question_rows),
            unsafe_allow_html=True,
        )

        option_rows = "".join(
            f'<div class="dbg-opt{" is-correct" if option == correct else ""}">'
            f'<span class="k">{chr(65 + i)}</span><span>{escape(str(option))}</span>'
            f'{"<span class=tag>Correct</span>" if option == correct else ""}</div>'
            for i, option in enumerate(question.get("options", []))
        )
        st.markdown(
            _dbg_card("🔠", "Answer options", option_rows),
            unsafe_allow_html=True,
        )

        similarity_scores = metadata.get("similarity_scores")
        if similarity_scores:
            similarity_html = _dbg_bars(similarity_scores, correct)
        else:
            similarity_html = (
                '<div class="dbg-key">No similarity scores available '
                "for this question.</div>"
            )
        st.markdown(
            _dbg_card("📐", "Similarity", similarity_html),
            unsafe_allow_html=True,
        )

        selection_probabilities = metadata.get("selection_probabilities")
        if selection_probabilities:
            st.markdown(
                _dbg_card(
                    "🎲",
                    "Selection probabilities",
                    _dbg_bars(selection_probabilities, correct),
                ),
                unsafe_allow_html=True,
            )

        metadata_fields = [
            ("target_similarity", "Target similarity"),
            ("difficulty_target_similarity", "Difficulty target similarity"),
            ("similarity_calibration_tolerance", "Calibration tolerance"),
            ("fixed_target", "Fixed target"),
            ("difficulty_method", "Difficulty method"),
            ("candidate_count", "Candidate count"),
            ("candidate_pool_size", "Candidate pool size"),
            ("excluded_features", "Excluded features"),
            ("calibration_method", "Calibration method"),
            (
                "calibration_method_exposed_by_generator",
                "Calibration method exposed",
            ),
        ]
        meta_rows = "".join(
            _dbg_row(label, metadata[key])
            for key, label in metadata_fields
            if key in metadata
        )
        if meta_rows:
            st.markdown(
                _dbg_card("⚙️", "Generation metadata", meta_rows),
                unsafe_allow_html=True,
            )

        with st.expander("Full question metadata"):
            st.json(metadata)


# ======================================================================
# ANSWER FEEDBACK
# ======================================================================

def _review_options_html(
    options: list[str],
    selected: str,
    correct: str,
) -> str:
    """2 x 2 review grid; state shown by border style + text label."""

    cells = []
    for index, option in enumerate(options):
        key = chr(65 + index)
        css, tag = "option", ""

        if option == correct and option == selected:
            css, tag = "option is-correct", "Your answer · Correct"
        elif option == correct:
            css, tag = "option is-correct", "Correct answer"
        elif option == selected:
            css, tag = "option is-incorrect", "Your answer"

        state = f'<span class="option-state">{tag}</span>' if tag else ""
        cells.append(
            f'<div class="{css}"><span class="option-key">{key}</span>'
            f'<span class="option-label">{escape(str(option))}</span>{state}</div>'
        )

    return f'<div class="options-grid">{"".join(cells)}</div>'


def display_answer_feedback() -> None:
    """Display feedback for the submitted question."""

    question = st.session_state.last_answer_question
    result = st.session_state.last_answer_result

    if question is None or result is None:
        return

    with st.container(key="feedback-glass"):

        display_page_header(
            "📝 Answer Feedback",
            "Review your answer before continuing.",
        )

        if result["is_correct"]:
            st.markdown(
                """
                <div class="result-banner is-correct">
                    <div class="rb-icon">✓</div>
                    <div>
                        <div class="rb-title">Correct! 🎉</div>
                        <div class="rb-sub">Nicely done. Points have been added.</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                """
                <div class="result-banner is-incorrect">
                    <div class="rb-icon">✕</div>
                    <div>
                        <div class="rb-title">Not quite</div>
                        <div class="rb-sub">The correct answer is highlighted below.</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown(
            _review_options_html(
                list(question.get("options", [])),
                str(result["selected_answer"]),
                str(result["correct_answer"]),
            ),
            unsafe_allow_html=True,
        )

        tiles = [
            _stat_tile(
                "🎯",
                str(result["difficulty"]).title(),
                "Difficulty",
                _difficulty_tone(result["difficulty"]),
            ),
            _stat_tile("⭐", f"{result['weighted_points']:.2f}", "Points earned"),
        ]

        response_time = st.session_state.last_response_time
        if response_time is not None:
            tiles.append(
                _stat_tile("⏱️", f"{response_time:.2f}s", "Response time")
            )

        st.markdown(
            f'<div class="stat-grid">{"".join(tiles)}</div>',
            unsafe_allow_html=True,
        )

        if result["quiz_finished"]:

            st.info(
                "That was the final question. Review your feedback above "
                "before viewing your final results."
            )

            if st.button(
                "View Final Results",
                icon=":material/flag:",
                type="primary",
                width="stretch",
                key="feedback_final",
            ):
                st.session_state.answer_submitted = False
                st.session_state.quiz_finished = True
                st.session_state.last_answer_result = None
                st.session_state.last_answer_question = None
                st.session_state.last_response_time = None
                st.session_state.current_page = "results"
                st.rerun()

        else:

            if st.button(
                "Next Question",
                type="primary",
                width="stretch",
                key="feedback_next",
            ):
                st.session_state.answer_submitted = False
                st.session_state.last_answer_result = None
                st.session_state.last_answer_question = None
                st.session_state.last_response_time = None
                st.session_state.question_shown_at = None
                st.session_state.question_logging_snapshot = None
                st.rerun()


# ======================================================================
# FINAL RESULTS
# ======================================================================

def display_results() -> None:
    """Display final quiz results and player ranking."""

    quiz_session: QuizSession = st.session_state.quiz_session
    results = quiz_session.get_results()

    if not st.session_state.leaderboard_saved:
        append_leaderboard_record(
            build_leaderboard_record(
                player_name=st.session_state.player_name,
                results=results,
            )
        )
        st.session_state.leaderboard_saved = True

    weighted_pct = float(results["weighted_percentage"])
    ring_pct = max(0.0, min(100.0, weighted_pct))

    with st.container(key="results-glass"):

        display_page_header(
            "🎉 Quiz Complete!",
            f"Well done, {escape(st.session_state.player_name)}!",
        )

        st.markdown(
            f"""
            <div class="score-ring" style="--pct:{ring_pct:.1f}">
                <div class="score-ring-inner">
                    <div class="score-value">{weighted_pct:.0f}%</div>
                    <div class="score-label">Weighted score</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        tiles = [
            _stat_tile(
                "✅",
                f'{results["correct_answers"]} / {results["total_questions"]}',
                "Correct answers",
            ),
            _stat_tile(
                "🎯",
                f'{results["accuracy_percentage"]:.1f}%',
                "Accuracy",
            ),
            _stat_tile(
                "⭐",
                f'{results["weighted_points"]:.2f} / {results["maximum_weight"]:.2f}',
                "Weighted points",
            ),
        ]
        st.markdown(
            f'<div class="stat-grid">{"".join(tiles)}</div>',
            unsafe_allow_html=True,
        )

        # ---- Ranking -------------------------------------------------
        st.markdown(
            '<div class="section-title">🏆 Your ranking</div>',
            unsafe_allow_html=True,
        )

        ranking = get_player_ranking(st.session_state.session_id)

        if ranking is not None:
            st.markdown(
                f"""
                <div class="rank-card">
                    <div class="rank-num">#{ranking['rank']}</div>
                    <div class="rank-text">
                        You ranked <b>#{ranking['rank']} out of
                        {ranking['total_players']}</b> completed quizzes.<br>
                        Your weighted score: {ranking['weighted_percentage']:.1f}%
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.info("Your leaderboard ranking is not available yet.")

        # ---- Summary -------------------------------------------------
        st.markdown(
            '<div class="section-title">📋 Quiz summary</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            f"""
            <div class="kv-list">
                <div>Questions answered: <b>{results["answered_questions"]} / {results["total_questions"]}</b></div>
                <div>Weighted points: <b>{results["weighted_points"]:.2f} / {results["maximum_weight"]:.2f}</b></div>
                <div>Correct answers: <b>{results["correct_answers"]}</b></div>
                <div>Accuracy: <b>{results["accuracy_percentage"]:.1f}%</b></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.expander("Session details"):
            st.write(f'Session ID: `{results["session_id"]}`')
            st.write(f'Quiz seed: `{results["quiz_seed"]}`')

        # ---- Navigation ---------------------------------------------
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
                key="results_leaderboard",
            ):
                st.session_state.current_page = "leaderboard"
                st.session_state.show_leaderboard = True
                st.rerun()

        with nav_col2:
            if ENABLE_ANALYSIS and st.button(
                "Analysis",
                icon=":material/bar_chart:",
                width="stretch",
                key="results_analysis",
            ):
                st.session_state.current_page = "analysis"
                st.session_state.show_analysis = True
                st.rerun()

        st.write("")

        if st.button(
            "Play Again",
            icon=":material/replay:",
            type="primary",
            width="stretch",
            key="results_play_again",
        ):
            reset_quiz()


# ======================================================================
# QUESTION
# ======================================================================

def display_question() -> None:
    """Display the current question and handle answer submission."""

    quiz_session: QuizSession = st.session_state.quiz_session
    question = quiz_session.get_current_question_full()

    if question is None:
        st.session_state.quiz_finished = True
        st.session_state.current_page = "results"
        st.rerun()

    display_debug_panel(question)

    question_number = quiz_session.current_question_number
    total_questions = quiz_session.total_questions

    if st.session_state.question_shown_at is None:
        st.session_state.question_shown_at = datetime.now(timezone.utc)
        st.session_state.question_logging_snapshot = question.copy()

    with st.container(key="quiz-glass"):

        # ---- Header: meta chips + progress --------------------------
        chips = [
            _chip(f"Question {question_number} of {total_questions}", True),
            _chip(f"Player: {st.session_state.player_name}"),
            _difficulty_chip(question["difficulty"]),
        ]
        if question.get("question_type"):
            chips.insert(1, _chip(_pretty(question["question_type"])))

        st.markdown(
            f'<div class="quiz-meta">{"".join(chips)}</div>'
            + _progress_html(question_number / total_questions),
            unsafe_allow_html=True,
        )

        # ---- Question ------------------------------------------------
        with st.container(key="question-card"):

            st.markdown(
                (
                    '<div class="question-text">'
                    f'<span class="q-badge">Q{question_number}</span>'
                    f'{escape(str(question["prompt"]))}</div>'
                ),
                unsafe_allow_html=True,
            )

            flag_url = question.get("metadata", {}).get("flag_url")
            if flag_url:
                st.image(flag_url, width=220)

        # ---- Answers: real buttons, two per row ----------------------
        selection_key = f"selected_answer_{question['question_id']}"
        selected_answer = st.session_state.get(selection_key)

        st.markdown(
            '<div class="section-title" style="margin-top:.2rem">'
            "Choose your answer</div>",
            unsafe_allow_html=True,
        )

        options = list(question["options"])

        for row_start in range(0, len(options), 2):
            columns = st.columns(2, gap="medium")

            for offset, column in enumerate(columns):
                index = row_start + offset
                if index >= len(options):
                    break

                option = options[index]
                prefix = "optsel" if option == selected_answer else "opt"

                with column:
                    st.button(
                        f"{chr(65 + index)}.  {option}",
                        key=f"{prefix}_{index}_{question['question_id']}",
                        on_click=_select_answer,
                        args=(selection_key, option),
                        width="stretch",
                    )

        st.write("")

        submit_clicked = st.button(
            "Submit Answer",
            type="primary",
            disabled=selected_answer is None,
            width="stretch",
            key="quiz_submit",
        )

    if not submit_clicked:
        return

    # ---- Submission (logic unchanged) --------------------------------
    timestamp_answer_submitted = datetime.now(timezone.utc)
    timestamp_question_shown = st.session_state.question_shown_at

    response_time_seconds = (
        timestamp_answer_submitted - timestamp_question_shown
    ).total_seconds()

    st.session_state.last_response_time = response_time_seconds

    answer_result = quiz_session.submit_answer(selected_answer)

    empirical_record = build_empirical_record(
        session_id=st.session_state.session_id,
        player_name=st.session_state.player_name,
        quiz_seed=st.session_state.quiz_seed,
        question=st.session_state.question_logging_snapshot or question,
        question_number=question_number,
        timestamp_question_shown=timestamp_question_shown,
        timestamp_answer_submitted=timestamp_answer_submitted,
        selected_answer=selected_answer,
        is_correct=answer_result["is_correct"],
        difficulty_weight=answer_result["difficulty_weight"],
        weighted_points=answer_result["weighted_points"],
    )

    append_empirical_record(empirical_record)

    st.session_state.last_answer_result = answer_result
    st.session_state.last_answer_question = question
    st.session_state.answer_submitted = True

    if (
        answer_result["quiz_finished"]
        and not st.session_state.leaderboard_saved
    ):
        append_leaderboard_record(
            build_leaderboard_record(
                player_name=st.session_state.player_name,
                results=quiz_session.get_results(),
            )
        )
        st.session_state.leaderboard_saved = True

    st.rerun()


# ======================================================================
# ROUTER
# ======================================================================

def render() -> None:
    """Route between question, answer feedback and final results."""

    if st.session_state.quiz_finished:
        display_results()
        return

    if st.session_state.answer_submitted:
        display_answer_feedback()
        return

    display_question()