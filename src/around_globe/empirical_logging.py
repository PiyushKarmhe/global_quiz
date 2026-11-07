"""
Empirical quiz-response logging.

This module records one observation for every answered
question in a quiz session.

The resulting dataset is intended for empirical human-
difficulty analysis in Notebook 03.

The logger does not determine:
- question difficulty
- correctness
- scoring
- question generation

Those decisions remain the responsibility of the
question generator and quiz engine.
"""

from __future__ import annotations

import csv
import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from around_globe.config import PROJECT_ROOT
from around_globe.scoring import get_difficulty_weight


logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------
# Empirical data configuration
# ---------------------------------------------------------------------

EMPIRICAL_DATA_DIR = (
    PROJECT_ROOT / "data" / "empirical"
)

EMPIRICAL_LOG_FILENAME = (
    "quiz_responses.csv"
)

EMPIRICAL_LOG_PATH = (
    EMPIRICAL_DATA_DIR
    / EMPIRICAL_LOG_FILENAME
)


EMPIRICAL_COLUMNS = [
    "session_id",
    "player_name",
    "quiz_seed",
    "question_id",
    "question_number",
    "timestamp_question_shown",
    "timestamp_answer_submitted",
    "response_time_seconds",
    "question_type",
    "difficulty",
    "prompt",
    "option_1",
    "option_2",
    "option_3",
    "option_4",
    "selected_answer",
    "correct_answer",
    "is_correct",
    "difficulty_weight",
    "weighted_points",
    "target_country",
    "target_similarity",
    "mean_distractor_similarity",
    "question_generation_metadata",
]


# ---------------------------------------------------------------------
# Session helpers
# ---------------------------------------------------------------------

def create_session_id() -> str:
    """
    Create a unique identifier for one quiz attempt.

    Returns
    -------
    str
        UUID-based session identifier.
    """

    return str(uuid.uuid4())


def create_quiz_seed() -> int:
    """
    Create a reproducible random seed for a quiz.

    Returns
    -------
    int
        Integer random seed.
    """

    # Use UUID entropy rather than Python's global
    # random state.
    return uuid.uuid4().int % (
        2**32
    )


# ---------------------------------------------------------------------
# Timestamp helpers
# ---------------------------------------------------------------------

def utc_timestamp() -> str:
    """
    Return the current UTC timestamp in ISO-8601 format.

    Returns
    -------
    str
        ISO-8601 timestamp with timezone information.
    """

    return datetime.now(
        timezone.utc
    ).isoformat()


def calculate_response_time(
    timestamp_question_shown: datetime,
    timestamp_answer_submitted: datetime,
) -> float:
    """
    Calculate response time in seconds.

    Parameters
    ----------
    timestamp_question_shown : datetime
        Time at which the question became visible.

    timestamp_answer_submitted : datetime
        Time at which the player submitted an answer.

    Returns
    -------
    float
        Response time in seconds.

    Raises
    ------
    ValueError
        If the submitted timestamp precedes
        the shown timestamp.
    """

    response_time = (
        timestamp_answer_submitted
        - timestamp_question_shown
    ).total_seconds()

    if response_time < 0:
        raise ValueError(
            "Answer submission timestamp "
            "cannot precede question shown timestamp."
        )

    return round(
        response_time,
        3,
    )


# ---------------------------------------------------------------------
# Metadata helpers
# ---------------------------------------------------------------------

def calculate_mean_distractor_similarity(
    metadata: dict[str, Any],
) -> float | None:
    """
    Calculate mean similarity across incorrect options.

    The generator stores similarity scores for selected
    distractors in metadata['similarity_scores'].

    Returns
    -------
    float or None
        Mean distractor similarity if available.

    Notes
    -----
    For question types where the generator does not expose
    similarity scores, None is returned.

    This is intentionally not reconstructed from the
    displayed options because the generator metadata is
    the source of truth.
    """

    similarity_scores = metadata.get(
        "similarity_scores"
    )

    if not isinstance(
        similarity_scores,
        dict,
    ):
        return None

    values = []

    for value in similarity_scores.values():

        try:
            numeric_value = float(value)
        except (
            TypeError,
            ValueError,
        ):
            continue

        if numeric_value == numeric_value:
            values.append(
                numeric_value
            )

    if not values:
        return None

    return round(
        sum(values) / len(values),
        6,
    )


def serialize_metadata(
    metadata: dict[str, Any],
) -> str:
    """
    Serialize generator metadata as JSON.

    Parameters
    ----------
    metadata : dict
        Complete question-generation metadata.

    Returns
    -------
    str
        JSON string suitable for CSV storage.
    """

    return json.dumps(
        metadata,
        ensure_ascii=False,
        sort_keys=True,
        default=str,
    )


# ---------------------------------------------------------------------
# Record construction
# ---------------------------------------------------------------------

def build_empirical_record(
    *,
    session_id: str,
    player_name: str,
    quiz_seed: int,
    question: dict[str, Any],
    question_number: int,
    timestamp_question_shown: datetime,
    timestamp_answer_submitted: datetime,
    selected_answer: str,
    is_correct: bool,
) -> dict[str, Any]:
    """
    Build one empirical observation.

    Parameters
    ----------
    session_id : str
        Unique quiz-session identifier.

    player_name : str
        Name entered by the player.

    quiz_seed : int
        Random seed used for quiz generation.

    question : dict
        Complete generated question.

    question_number : int
        Position of the question within the quiz.

    timestamp_question_shown : datetime
        Timestamp when the question was displayed.

    timestamp_answer_submitted : datetime
        Timestamp when the answer was submitted.

    selected_answer : str
        Player's selected option.

    is_correct : bool
        Whether the selected answer was correct.

    Returns
    -------
    dict
        One complete empirical dataset row.
    """

    metadata = question.get(
        "metadata",
        {},
    )

    if not isinstance(
        metadata,
        dict,
    ):
        metadata = {}

    difficulty = str(
        question["difficulty"]
    ).strip().casefold()

    difficulty_weight = (
        get_difficulty_weight(
            difficulty
        )
    )

    weighted_points = (
        difficulty_weight
        if is_correct
        else 0.0
    )

    options = list(
        question.get(
            "options",
            [],
        )
    )

    if len(options) != 4:
        raise ValueError(
            "Empirical logging requires "
            "exactly four answer options."
        )

    response_time_seconds = (
        calculate_response_time(
            timestamp_question_shown=(
                timestamp_question_shown
            ),
            timestamp_answer_submitted=(
                timestamp_answer_submitted
            ),
        )
    )

    target_similarity = metadata.get(
        "target_similarity"
    )

    if target_similarity is not None:
        try:
            target_similarity = float(
                target_similarity
            )
        except (
            TypeError,
            ValueError,
        ):
            target_similarity = None

    mean_similarity = (
        calculate_mean_distractor_similarity(
            metadata
        )
    )

    return {
        "session_id": session_id,
        "player_name": player_name,
        "quiz_seed": quiz_seed,
        "question_id": question[
            "question_id"
        ],
        "question_number": question_number,
        "timestamp_question_shown": (
            timestamp_question_shown.isoformat()
        ),
        "timestamp_answer_submitted": (
            timestamp_answer_submitted.isoformat()
        ),
        "response_time_seconds": (
            response_time_seconds
        ),
        "question_type": question[
            "question_type"
        ],
        "difficulty": difficulty,
        "prompt": question[
            "prompt"
        ],
        "option_1": options[0],
        "option_2": options[1],
        "option_3": options[2],
        "option_4": options[3],
        "selected_answer": selected_answer,
        "correct_answer": question[
            "correct_answer"
        ],
        "is_correct": int(
            is_correct
        ),
        "difficulty_weight": (
            difficulty_weight
        ),
        "weighted_points": (
            weighted_points
        ),
        "target_country": question.get(
            "target_country"
        ),
        "target_similarity": (
            target_similarity
        ),
        "mean_distractor_similarity": (
            mean_similarity
        ),
        "question_generation_metadata": (
            serialize_metadata(
                metadata
            )
        ),
    }


# ---------------------------------------------------------------------
# CSV persistence
# ---------------------------------------------------------------------

def ensure_empirical_log_exists(
    output_path: Path = EMPIRICAL_LOG_PATH,
) -> None:
    """
    Create the empirical CSV file with its header
    if it does not already exist.
    """

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    if output_path.exists():
        return

    with output_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=EMPIRICAL_COLUMNS,
        )

        writer.writeheader()


def append_empirical_record(
    record: dict[str, Any],
    output_path: Path = EMPIRICAL_LOG_PATH,
) -> None:
    """
    Append one empirical observation to the CSV dataset.

    Parameters
    ----------
    record : dict
        Empirical question-response record.

    output_path : Path
        Destination CSV file.
    """

    missing_columns = [
        column
        for column in EMPIRICAL_COLUMNS
        if column not in record
    ]

    if missing_columns:
        raise ValueError(
            "Empirical record is missing columns: "
            f"{missing_columns}"
        )

    ensure_empirical_log_exists(
        output_path
    )

    row = {
        column: record.get(
            column
        )
        for column in EMPIRICAL_COLUMNS
    }

    with output_path.open(
        "a",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=EMPIRICAL_COLUMNS,
        )

        writer.writerow(row)

    logger.info(
        "Recorded empirical response: "
        "session=%s question=%s",
        record["session_id"],
        record["question_id"],
    )