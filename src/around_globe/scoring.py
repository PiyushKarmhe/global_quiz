"""
Difficulty-weighted quiz scoring.
"""

from __future__ import annotations


DIFFICULTY_WEIGHTS = {
    "easy": 0.25,
    "medium": 0.50,
    "hard": 0.85,
}


def get_difficulty_weight(
    difficulty: str,
) -> float:
    """Return the scoring weight for a difficulty level."""

    if difficulty not in DIFFICULTY_WEIGHTS:
        raise ValueError(
            f"Unknown difficulty: {difficulty}"
        )

    return DIFFICULTY_WEIGHTS[difficulty]


def calculate_weighted_score(
    answers: list[dict],
) -> dict:
    """
    Calculate difficulty-weighted quiz performance.

    Each question contributes:

        weight × correctness

    The final percentage is:

        sum(weight × correctness)
        -------------------------
             sum(weights)

    This means a correct hard question contributes
    more than a correct easy question.
    """

    if not answers:
        return {
            "weighted_points": 0.0,
            "maximum_weight": 0.0,
            "weighted_percentage": 0.0,
        }

    weighted_points = 0.0
    maximum_weight = 0.0

    for answer in answers:

        difficulty = answer["difficulty"]

        weight = get_difficulty_weight(
            difficulty
        )

        maximum_weight += weight

        if answer["is_correct"]:
            weighted_points += weight

    percentage = (
        weighted_points / maximum_weight * 100
        if maximum_weight > 0
        else 0.0
    )

    return {
        "weighted_points": round(
            weighted_points,
            4,
        ),
        "maximum_weight": round(
            maximum_weight,
            4,
        ),
        "weighted_percentage": round(
            percentage,
            2,
        ),
    }


def calculate_question_points(
    difficulty: str,
    is_correct: bool,
) -> float:
    """Return the weighted points for one answer."""

    if not is_correct:
        return 0.0

    return get_difficulty_weight(
        difficulty
    )