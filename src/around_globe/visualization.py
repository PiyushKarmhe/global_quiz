"""
Visualization utilities for quiz analysis.
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd


def plot_difficulty_distribution(
    questions: list[dict],
):
    """Plot generated question difficulty."""

    counts = (
        pd.Series(
            [
                question["difficulty"]
                for question in questions
            ]
        )
        .value_counts()
        .reindex(
            ["easy", "medium", "hard"],
            fill_value=0,
        )
    )

    ax = counts.plot(
        kind="bar",
        title="Question Difficulty Distribution",
        xlabel="Difficulty",
        ylabel="Number of Questions",
    )

    plt.tight_layout()

    return ax


def plot_question_type_distribution(
    questions: list[dict],
):
    """Plot generated question types."""

    counts = pd.Series(
        [
            question["question_type"]
            for question in questions
        ]
    ).value_counts()

    ax = counts.plot(
        kind="bar",
        title="Question Type Distribution",
        xlabel="Question Type",
        ylabel="Number of Questions",
    )

    plt.xticks(
        rotation=45,
        ha="right",
    )

    plt.tight_layout()

    return ax


def plot_accuracy_by_difficulty(
    accuracy_df: pd.DataFrame,
):
    """Plot accuracy by difficulty."""

    ax = accuracy_df.plot(
        x="difficulty",
        y="accuracy",
        kind="bar",
        legend=False,
        title="Accuracy by Difficulty",
        xlabel="Difficulty",
        ylabel="Accuracy (%)",
    )

    plt.tight_layout()

    return ax


def plot_similarity_distribution(
    similarity_df: pd.DataFrame,
):
    """Plot selected distractor similarities."""

    if similarity_df.empty:
        raise ValueError(
            "No similarity data available."
        )

    ax = similarity_df.boxplot(
        column="similarity",
        by="difficulty",
    )

    ax.set_title(
        "Selected Distractor Similarity "
        "by Difficulty"
    )

    ax.set_xlabel("Difficulty")
    ax.set_ylabel("Similarity")

    plt.suptitle("")

    plt.tight_layout()

    return ax