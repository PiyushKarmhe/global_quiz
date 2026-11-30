"""
Create a quiz session.

Parameters
----------
questions : list[dict[str, Any]]
    Generated questions (see ``question_generator``).
session_id : str, optional
    Unique identifier for this attempt.
quiz_seed : int, optional
    Seed that generated the quiz, kept for reproducibility.

Raises
------
ValueError
    If ``questions`` is empty.
"""

from __future__ import annotations

from typing import Any

from around_globe.scoring import (
    calculate_question_points,
    calculate_weighted_score,
    get_difficulty_weight,

)

class QuizSession:
    """
    Manage one complete quiz attempt.

    Parameters
    ----------
    questions : list[dict[str, Any]]
        Generated questions.

    session_id : str, optional
        Unique identifier for this quiz attempt.

    quiz_seed : int, optional
        Random seed used to generate the quiz.

    Notes
    -----
    The question generator remains the source of truth
    for question content, difficulty, and metadata.
    """

    def __init__(
        self,
        questions: list[dict[str, Any]],
        session_id: str | None = None,
        quiz_seed: int | None = None,
    ) -> None:
        """
        Create a quiz session.

        Parameters
        ----------
        questions : list[dict[str, Any]]
            Generated questions (see ``question_generator``).
        session_id : str, optional
            Unique identifier for this attempt.
        quiz_seed : int, optional
            Seed that generated the quiz, kept for reproducibility.

        Raises
        ------
        ValueError
            If ``questions`` is empty.
        """

        if not questions:
            raise ValueError(
                "A quiz must contain at least one question."
            )

        self.questions = questions
        self.current_index = 0
        self.answers: list[dict[str, Any]] = []

        self.total_questions = len(questions)

        self.session_id = session_id
        self.quiz_seed = quiz_seed

    # ------------------------------------------------------------------
    # Session state
    # ------------------------------------------------------------------

    @property
    def is_finished(self) -> bool:
        """Return True when all questions have been answered."""
        return self.current_index >= self.total_questions

    @property
    def current_question_number(self) -> int:
        """Return the one-based current question number."""
        if self.is_finished:
            return self.total_questions

        return self.current_index + 1

    # ------------------------------------------------------------------
    # Question presentation
    # ------------------------------------------------------------------

    def get_current_question(self) -> dict[str, Any] | None:
        """
        Return the current question in a form that is safe to display.

        Only presentation data is exposed. The correct answer and the
        generator metadata are deliberately left out; the only metadata
        key passed through is ``flag_url``.

        Returns
        -------
        dict[str, Any] or None
            ``question_id``, ``question_number``, ``total_questions``,
            ``question_type``, ``difficulty``, ``prompt``, ``options``
            (a copy) and ``metadata`` (``flag_url`` if present).
            ``None`` once the quiz is finished.
        """

        if self.is_finished:
            return None

        question = self.questions[self.current_index]

        safe_metadata = {}

        # Only expose presentation-relevant metadata.
        # The full metadata remains available internally.
        if "flag_url" in question.get("metadata", {}):
            safe_metadata["flag_url"] = (
                question["metadata"]["flag_url"]
            )

        return {
            "question_id": question["question_id"],
            "question_number": self.current_question_number,
            "total_questions": self.total_questions,
            "question_type": question["question_type"],
            "difficulty": question["difficulty"],
            "prompt": question["prompt"],
            "options": question["options"].copy(),
            "metadata": safe_metadata,
        }

    def get_current_question_full(self) -> dict[str, Any] | None:
        """
        Return the complete current question, including metadata.

        Intended for trusted application code and the empirical
        logging layer. Contains the correct answer, so it must never be
        shown to the player.

        Returns
        -------
        dict[str, Any] or None
            A copy of the full generated question (with copied
            ``options`` and ``metadata``). ``None`` once the quiz is
            finished.
        """

        if self.is_finished:
            return None

        question = self.questions[self.current_index]

        return {
            **question,
            "options": question["options"].copy(),
            "metadata": question.get(
                "metadata",
                {},
            ).copy(),
        }
    
    def get_current_question_for_logging(self):
        """
        Return the current question fields needed for empirical logging.

        Contains the correct answer; intended for the application
        logging layer only.

        Returns
        -------
        dict[str, Any] or None
            ``question_id``, ``question_type``, ``difficulty``,
            ``prompt``, ``options`` (copy), ``correct_answer`` and a
            copy of ``metadata``. ``None`` once the quiz is finished.
        """

        if self.is_finished:
            return None

        question = self.questions[self.current_index]

        return {
            "question_id": question["question_id"],
            "question_type": question["question_type"],
            "difficulty": question["difficulty"],
            "prompt": question["prompt"],
            "options": question["options"].copy(),
            "correct_answer": question["correct_answer"],
            "metadata": dict(
                question.get("metadata", {})
            ),
        }

    # ------------------------------------------------------------------
    # Answer submission
    # ------------------------------------------------------------------

    def submit_answer(
        self,
        selected_answer: str,
    ) -> dict[str, Any]:
        """
        Check and record the player's answer.

        Parameters
        ----------
        selected_answer : str
            Answer selected by the player.

        Returns
        -------
        dict[str, Any]
            Result of the answer submission.

        Raises
        ------
        RuntimeError
            If the quiz has already finished.

        ValueError
            If the selected answer is not one of
            the displayed options.
        """

        if self.is_finished:
            raise RuntimeError(
                "The quiz has already finished."
            )

        question = self.questions[
            self.current_index
        ]

        valid_options = question["options"]

        normalized_options = {
            str(option).strip().casefold()
            for option in valid_options
        }

        normalized_answer = (
            str(selected_answer)
            .strip()
            .casefold()
        )

        if normalized_answer not in normalized_options:
            raise ValueError(
                "Please select one of the available options."
            )

        correct_answer = question[
            "correct_answer"
        ]

        is_correct = (
            normalized_answer
            == str(correct_answer)
            .strip()
            .casefold()
        )

        difficulty = question[
            "difficulty"
        ]

        weighted_points = calculate_question_points(
            difficulty=difficulty,
            is_correct=is_correct,
        )

        answer_record = {
            "question_id": question[
                "question_id"
            ],
            "question_number": (
                self.current_question_number
            ),
            "question_type": question[
                "question_type"
            ],
            "difficulty": difficulty,
            "selected_answer": selected_answer,
            "correct_answer": correct_answer,
            "is_correct": is_correct,
            "difficulty_weight": (
                self._get_difficulty_weight(
                    difficulty
                )
            ),
            "weighted_points": weighted_points,
        }

        self.answers.append(answer_record)

        self.current_index += 1

        return {
            "is_correct": is_correct,
            "selected_answer": selected_answer,
            "correct_answer": correct_answer,
            "question_number": self.current_index,
            "quiz_finished": self.is_finished,
            "difficulty": difficulty,
            "difficulty_weight": (
                self._get_difficulty_weight(
                    difficulty
                )
            ),
            "weighted_points": weighted_points,
        }

    # ------------------------------------------------------------------
    # Score helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _get_difficulty_weight(
        difficulty: str,
    ) -> float:
        """Return the scoring weight for a difficulty level."""
        return get_difficulty_weight(difficulty)

    @property
    def correct_count(self) -> int:
        """Return the number of correct answers."""
        return sum(
            answer["is_correct"]
            for answer in self.answers
        )

    @property
    def incorrect_count(self) -> int:
        """Return the number of incorrect answers."""
        return (
            len(self.answers)
            - self.correct_count
        )

    @property
    def answered_count(self) -> int:
        """Return the number of answered questions."""
        return len(self.answers)

    @property
    def accuracy(self) -> float:
        """Return ordinary percentage accuracy."""
        if self.answered_count == 0:
            return 0.0

        return (
            self.correct_count
            / self.answered_count
        ) * 100

    # ------------------------------------------------------------------
    # Final results
    # ------------------------------------------------------------------

    def get_results(self) -> dict[str, Any]:
        """
        Return final quiz results.

        Raises
        ------
        RuntimeError
            If the quiz is incomplete.
        """

        if not self.is_finished:
            raise RuntimeError(
                "Complete all questions before "
                "requesting final results."
            )

        weighted = calculate_weighted_score(
            self.answers
        )

        return {
            "session_id": self.session_id,
            "quiz_seed": self.quiz_seed,
            "total_questions": (
                self.total_questions
            ),
            "answered_questions": (
                self.answered_count
            ),
            "correct_answers": (
                self.correct_count
            ),
            "incorrect_answers": (
                self.incorrect_count
            ),
            "accuracy_percentage": round(
                self.accuracy,
                2,
            ),
            "weighted_points": weighted[
                "weighted_points"
            ],
            "maximum_weight": weighted[
                "maximum_weight"
            ],
            "weighted_percentage": weighted[
                "weighted_percentage"
            ],
            "answers": self.answers.copy(),
        }