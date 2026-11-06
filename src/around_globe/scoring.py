
"""
Difficulty-weighted quiz scoring.

Each correctly answered question earns points according
to its difficulty weight. Incorrect answers earn zero.

The final weighted percentage is normalised by the
maximum possible points for the questions attempted.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any


DIFFICULTY_WEIGHTS = {
    "easy": 0.25,
    "medium": 0.50,
    "hard": 0.85,
}


def get_difficulty_weight(difficulty: str) -> float:
    """
    Return the scoring weight for a difficulty level.
    """

    if not isinstance(difficulty, str):
        raise TypeError("Difficulty must be a string.")

    difficulty = difficulty.strip().casefold()

    if difficulty not in DIFFICULTY_WEIGHTS:
        raise ValueError(
            f"Unknown difficulty: {difficulty}"
        )

    return DIFFICULTY_WEIGHTS[difficulty]


def calculate_question_points(
    difficulty: str,
    is_correct: bool,
) -> float:
    """
    Calculate points earned for one question.

    Correct answer: full difficulty weight.
    Incorrect answer: zero points.
    """

    if not isinstance(is_correct, bool):
        raise TypeError(
            "is_correct must be a boolean."
        )

    if not is_correct:
        return 0.0

    return get_difficulty_weight(difficulty)


def calculate_weighted_score(
    answers: Sequence[dict[str, Any]],
) -> dict[str, float]:
    """
    Calculate difficulty-weighted quiz performance.

    Formula:

        Weighted percentage =
            sum(weight × correctness)
            ------------------------- × 100
                 sum(weights)

    The maximum possible weight includes every
    answered question, whether correct or incorrect.
    """

    if not answers:
        return {
            "weighted_points": 0.0,
            "maximum_weight": 0.0,
            "weighted_percentage": 0.0,
        }

    weighted_points = 0.0
    maximum_weight = 0.0

    for index, answer in enumerate(answers, start=1):

        if not isinstance(answer, dict):
            raise TypeError(
                f"Answer {index} must be a dictionary."
            )

        if "difficulty" not in answer:
            raise ValueError(
                f"Answer {index} is missing difficulty."
            )

        if "is_correct" not in answer:
            raise ValueError(
                f"Answer {index} is missing is_correct."
            )

        weight = get_difficulty_weight(
            answer["difficulty"]
        )

        points = calculate_question_points(
            difficulty=answer["difficulty"],
            is_correct=answer["is_correct"],
        )

        maximum_weight += weight
        weighted_points += points

    weighted_percentage = (
        weighted_points / maximum_weight * 100
        if maximum_weight > 0
        else 0.0
    )

    return {
        "weighted_points": round(
            weighted_points, 4
        ),
        "maximum_weight": round(
            maximum_weight, 4
        ),
        "weighted_percentage": round(
            weighted_percentage, 2
        ),
    }
