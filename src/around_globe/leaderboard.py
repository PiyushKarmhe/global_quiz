"""
Leaderboard management for the Around the Globe Quiz.

The leaderboard is intentionally kept separate from the empirical
question-response dataset.

Empirical data:
    data/empirical/quiz_responses.csv

Leaderboard data:
    data/leaderboard/leaderboard.csv

The empirical dataset contains one row per answered question and is
used for statistical analysis.

The leaderboard contains one row per completed quiz session and is
used only for player-facing rankings.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from around_globe.config import (
    LEADERBOARD_DIR,
    LEADERBOARD_PATH,
)


# ---------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------

LEADERBOARD_COLUMNS = [
    "session_id",
    "player_name",
    "quiz_seed",
    "completed_at",
    "total_questions",
    "correct_answers",
    "accuracy_percentage",
    "weighted_points",
    "maximum_weight",
    "weighted_percentage",
]


# ---------------------------------------------------------------------
# File management
# ---------------------------------------------------------------------

def ensure_leaderboard_exists() -> None:
    """
    Create the leaderboard directory and CSV file if necessary.
    """

    LEADERBOARD_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    if not LEADERBOARD_PATH.exists():

        dataframe = pd.DataFrame(
            columns=LEADERBOARD_COLUMNS
        )

        dataframe.to_csv(
            LEADERBOARD_PATH,
            index=False,
        )


# ---------------------------------------------------------------------
# Record creation
# ---------------------------------------------------------------------

def build_leaderboard_record(
    *,
    player_name: str,
    results: dict,
) -> dict:
    """
    Build one completed-quiz leaderboard record.

    Parameters
    ----------
    player_name:
        Display name entered by the player.

    results:
        Result dictionary returned by QuizSession.get_results().

    Returns
    -------
    dict
        A leaderboard record.
    """

    return {
        "session_id": results["session_id"],
        "player_name": player_name.strip(),
        "quiz_seed": results["quiz_seed"],
        "completed_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "total_questions": results[
            "total_questions"
        ],
        "correct_answers": results[
            "correct_answers"
        ],
        "accuracy_percentage": results[
            "accuracy_percentage"
        ],
        "weighted_points": results[
            "weighted_points"
        ],
        "maximum_weight": results[
            "maximum_weight"
        ],
        "weighted_percentage": results[
            "weighted_percentage"
        ],
    }


# ---------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------

def append_leaderboard_record(
    record: dict,
) -> None:
    """
    Append one completed quiz to the leaderboard.

    The record is validated against the expected column schema before
    being written.
    """

    ensure_leaderboard_exists()

    dataframe = pd.DataFrame(
        [record],
        columns=LEADERBOARD_COLUMNS,
    )

    dataframe.to_csv(
        LEADERBOARD_PATH,
        mode="a",
        header=False,
        index=False,
    )


# ---------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------

def load_leaderboard() -> pd.DataFrame:
    """
    Load the leaderboard.

    Returns
    -------
    pandas.DataFrame
        Leaderboard records sorted by weighted score descending.
    """

    ensure_leaderboard_exists()

    dataframe = pd.read_csv(
        LEADERBOARD_PATH
    )

    if dataframe.empty:
        return dataframe

    dataframe["weighted_percentage"] = (
        pd.to_numeric(
            dataframe["weighted_percentage"],
            errors="coerce",
        )
    )

    dataframe["accuracy_percentage"] = (
        pd.to_numeric(
            dataframe["accuracy_percentage"],
            errors="coerce",
        )
    )

    dataframe["completed_at"] = pd.to_datetime(
        dataframe["completed_at"],
        errors="coerce",
        utc=True,
    )

    dataframe = dataframe.sort_values(
        by=[
            "weighted_percentage",
            "accuracy_percentage",
            "completed_at",
        ],
        ascending=[
            False,
            False,
            True,
        ],
    ).reset_index(drop=True)

    dataframe.insert(
        0,
        "rank",
        range(
            1,
            len(dataframe) + 1,
        ),
    )

    return dataframe


# ---------------------------------------------------------------------
# Player ranking
# ---------------------------------------------------------------------

def get_player_ranking(
    session_id: str,
) -> dict | None:
    """
    Return ranking information for a completed quiz session.

    Parameters
    ----------
    session_id:
        Completed quiz session ID.

    Returns
    -------
    dict | None
        Ranking information, or None if the session is not found.
    """

    dataframe = load_leaderboard()

    if dataframe.empty:
        return None

    matches = dataframe[
        dataframe["session_id"]
        == session_id
    ]

    if matches.empty:
        return None

    row = matches.iloc[0]

    return {
        "rank": int(row["rank"]),
        "total_players": len(dataframe),
        "weighted_percentage": float(
            row["weighted_percentage"]
        ),
    }


# ---------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------

def get_display_leaderboard(
    limit: int = 10,
) -> pd.DataFrame:
    """
    Return a compact leaderboard for display.

    Parameters
    ----------
    limit:
        Maximum number of entries to return.

    Returns
    -------
    pandas.DataFrame
        Display-ready leaderboard.
    """

    dataframe = load_leaderboard()

    if dataframe.empty:
        return dataframe

    display_columns = [
        "rank",
        "player_name",
        "weighted_percentage",
        "accuracy_percentage",
        "correct_answers",
        "total_questions",
    ]

    dataframe = dataframe[
        display_columns
    ].head(limit).copy()

    dataframe = dataframe.rename(
        columns={
            "rank": "Rank",
            "player_name": "Player",
            "weighted_percentage": "Weighted Score",
            "accuracy_percentage": "Accuracy",
            "correct_answers": "Correct",
            "total_questions": "Questions",
        }
    )

    dataframe["Weighted Score"] = (
        dataframe["Weighted Score"]
        .map(lambda value: f"{value:.1f}%")
    )

    dataframe["Accuracy"] = (
        dataframe["Accuracy"]
        .map(lambda value: f"{value:.1f}%")
    )

    return dataframe