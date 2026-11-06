"""
Analysis utilities for generated quiz questions
and completed quiz sessions.
"""

from __future__ import annotations

from collections import Counter

import pandas as pd


def question_type_distribution(
    questions: list[dict],
) -> pd.Series:
    """Return the frequency of each question type."""

    counts = Counter(
        question["question_type"]
        for question in questions
    )

    return pd.Series(
        counts,
        dtype=int,
    ).sort_values(
        ascending=False
    )


def difficulty_distribution(
    questions: list[dict],
) -> pd.Series:
    """Return the frequency of each difficulty."""

    counts = Counter(
        question["difficulty"]
        for question in questions
    )

    return pd.Series(
        counts,
        dtype=int,
    ).reindex(
        ["easy", "medium", "hard"],
        fill_value=0,
    )


def calculate_accuracy_by_difficulty(
    answers: list[dict],
) -> pd.DataFrame:
    """Calculate accuracy separately by difficulty."""

    rows = []

    for difficulty in [
        "easy",
        "medium",
        "hard",
    ]:

        subset = [
            answer
            for answer in answers
            if answer["difficulty"]
            == difficulty
        ]

        if not subset:
            rows.append({
                "difficulty": difficulty,
                "questions": 0,
                "correct": 0,
                "accuracy": 0.0,
            })
            continue

        correct = sum(
            answer["is_correct"]
            for answer in subset
        )

        rows.append({
            "difficulty": difficulty,
            "questions": len(subset),
            "correct": correct,
            "accuracy": (
                correct / len(subset) * 100
            ),
        })

    return pd.DataFrame(rows)


def calculate_accuracy_by_question_type(
    answers: list[dict],
) -> pd.DataFrame:
    """Calculate accuracy by question type."""

    rows = []

    types = sorted(
        {
            answer["question_type"]
            for answer in answers
        }
    )

    for question_type in types:

        subset = [
            answer
            for answer in answers
            if answer["question_type"]
            == question_type
        ]

        correct = sum(
            answer["is_correct"]
            for answer in subset
        )

        rows.append({
            "question_type": question_type,
            "questions": len(subset),
            "correct": correct,
            "accuracy": (
                correct / len(subset) * 100
            ),
        })

    return pd.DataFrame(rows)


def extract_selected_distractor_similarities(
    questions: list[dict],
) -> pd.DataFrame:
    """
    Extract selected distractor similarity
    information from question metadata.

    Questions without similarity metadata
    are skipped.
    """

    rows = []

    for question in questions:

        metadata = question.get(
            "metadata",
            {},
        )

        similarities = metadata.get(
            "similarity_scores"
        )

        if not similarities:
            continue

        for option, similarity in similarities.items():

            rows.append({
                "question_id": question[
                    "question_id"
                ],
                "question_type": question[
                    "question_type"
                ],
                "difficulty": question[
                    "difficulty"
                ],
                "option": option,
                "similarity": similarity,
            })

    return pd.DataFrame(rows)