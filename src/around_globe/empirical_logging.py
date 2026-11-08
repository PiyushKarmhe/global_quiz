"""
Empirical response logging for the Around the Globe Quiz.

This module records one row per answered question.

The empirical dataset combines:

1. Question-generation metadata
   - question type
   - difficulty
   - target country
   - similarity diagnostics
   - ranking diagnostics
   - calibration diagnostics
   - raw generation metadata

2. Player-response metadata
   - session
   - player
   - timestamps
   - response time
   - selected answer
   - correctness
   - weighted score

The resulting CSV is intended to be the primary source for later
empirical analysis of human quiz performance.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from around_globe.config import EMPIRICAL_DATA_DIR, EMPIRICAL_RESPONSES_PATH


# ---------------------------------------------------------------------------
# Empirical dataset schema
# ---------------------------------------------------------------------------

EMPIRICAL_COLUMNS = [
    # Session / player
    "session_id",
    "player_name",
    "quiz_seed",
    "question_number",
    "timestamp_question_shown",
    "timestamp_answer_submitted",
    "response_time_seconds",

    # Question identity / presentation
    "question_id",
    "generator_question_id",
    "question_type",
    "difficulty",
    "requested_difficulty",
    "generated_difficulty",
    "difficulty_label_match",
    "prompt",
    "option_1",
    "option_2",
    "option_3",
    "option_4",
    "correct_answer",
    "correct_option_number",
    "selected_answer",
    "selected_option_number",
    "is_correct",

    # Scoring
    "difficulty_weight",
    "weighted_points",

    # Difficulty-generation configuration
    "difficulty_target_similarity",
    "similarity_calibration_tolerance",
    "target_similarity",
    "target_country_resolution_status",
    "candidate_pool_size",
    "candidate_pool_size_source",
    "calibration_method_exposed_by_generator",

    # Target country
    "target_country",
    "target_iso3",
    "target_continent",
    "target_region",
    "target_capital",
    "target_languages",
    "target_currency_codes",
    "target_borders",

    # Core option similarity
    "option_1_similarity",
    "option_2_similarity",
    "option_3_similarity",
    "option_4_similarity",
    "mean_distractor_similarity",
    "median_distractor_similarity",
    "sd_distractor_similarity",
    "min_distractor_similarity",
    "max_distractor_similarity",
    "distractor_similarity_count",
    "distractor_similarities_json",

    # Calibration outcome
    "similarity_target_absolute_error",
    "similarity_target_achieved",
    "similarity_calibration_status",
    "similarity_measure_note",

    # Ranking diagnostics
    "ranking_metric",
    "ranking_direction",
    "correct_ranking_value",
    "valid_numeric_option_count",
    "option_1_ranking_value",
    "option_2_ranking_value",
    "option_3_ranking_value",
    "option_4_ranking_value",
    "option_1_rank_among_four",
    "option_2_rank_among_four",
    "option_3_rank_among_four",
    "option_4_rank_among_four",
    "option_1_log_distance_from_correct",
    "option_2_log_distance_from_correct",
    "option_3_log_distance_from_correct",
    "option_4_log_distance_from_correct",
    "option_1_absolute_difference_from_correct",
    "option_2_absolute_difference_from_correct",
    "option_3_absolute_difference_from_correct",
    "option_4_absolute_difference_from_correct",
    "option_1_relative_difference_from_correct",
    "option_2_relative_difference_from_correct",
    "option_3_relative_difference_from_correct",
    "option_4_relative_difference_from_correct",

    # Full raw generator metadata
    "question_generation_metadata",
]


# ---------------------------------------------------------------------------
# Session identifiers
# ---------------------------------------------------------------------------

def create_session_id() -> str:
    """Create a unique identifier for one quiz session."""
    return str(uuid.uuid4())


def create_quiz_seed() -> int:
    """Create a reproducible random seed for one quiz session."""
    # Keep the seed within the range commonly accepted by Python's
    # random-number generators and NumPy.
    return int.from_bytes(uuid.uuid4().bytes[:8], byteorder="big") % (
        2**32 - 1
    )


# ---------------------------------------------------------------------------
# File management
# ---------------------------------------------------------------------------

def ensure_empirical_dataset_exists() -> None:
    """Create the empirical directory and CSV if they do not exist."""
    EMPIRICAL_DATA_DIR.mkdir(parents=True, exist_ok=True)

    if not EMPIRICAL_RESPONSES_PATH.exists():
        pd.DataFrame(columns=EMPIRICAL_COLUMNS).to_csv(
            EMPIRICAL_RESPONSES_PATH,
            index=False,
        )


# ---------------------------------------------------------------------------
# Generic metadata helpers
# ---------------------------------------------------------------------------

def _get_metadata_value(
    metadata: dict[str, Any],
    *keys: str,
    default: Any = None,
) -> Any:
    """
    Return the first non-null metadata value among the supplied keys.

    This allows the empirical logger to remain compatible with slightly
    different metadata names used by different question generators.
    """
    for key in keys:
        if key in metadata and metadata[key] is not None:
            return metadata[key]

    return default


def _safe_json(value: Any) -> str:
    """Serialize a value to JSON without failing on uncommon objects."""
    if value is None:
        return ""

    try:
        return json.dumps(
            value,
            ensure_ascii=False,
            default=str,
            separators=(",", ":"),
        )
    except (TypeError, ValueError):
        return json.dumps(str(value), ensure_ascii=False)


def _serialize_value(value: Any) -> Any:
    """
    Convert complex values into CSV-safe representations.

    Lists and dictionaries are stored as JSON strings so that the CSV
    remains one-row-per-question.
    """
    if value is None:
        return ""

    if isinstance(value, (dict, list, tuple, set)):
        return _safe_json(value)

    return value


def _normalise_option_list(value: Any) -> list[Any]:
    """Return a value as a list where possible."""
    if value is None:
        return []

    if isinstance(value, (list, tuple)):
        return list(value)

    if isinstance(value, str):
        return [value]

    return [value]


# ---------------------------------------------------------------------------
# Question metadata extraction
# ---------------------------------------------------------------------------

def _extract_generation_metadata(question: dict[str, Any]) -> dict[str, Any]:
    """
    Extract the generator metadata attached to a question.

    The question generator may store metadata under either
    ``question_generation_metadata`` or ``metadata``.
    """
    metadata = question.get("question_generation_metadata")

    if metadata is None:
        metadata = question.get("metadata")

    if isinstance(metadata, dict):
        return metadata

    return {}


def _extract_options(question: dict[str, Any]) -> list[Any]:
    """Extract the four displayed answer options."""
    options = question.get("options", [])

    if not isinstance(options, list):
        return []

    return options[:4]


def _option_label(option: Any) -> str:
    """Extract a human-readable option label."""
    if isinstance(option, dict):
        return str(
            option.get(
                "label",
                option.get(
                    "value",
                    "",
                ),
            )
        )

    return str(option)


def _extract_correct_answer(question: dict[str, Any]) -> str:
    """Extract the correct answer from common question representations."""
    correct_answer = question.get("correct_answer")

    if correct_answer is not None:
        return str(correct_answer)

    correct_answer = question.get("answer")

    if correct_answer is not None:
        return str(correct_answer)

    correct_answers = question.get("correct_answers")

    if isinstance(correct_answers, list) and correct_answers:
        return str(correct_answers[0])

    return ""


def _find_option_number(
    options: list[Any],
    answer: Any,
) -> int | None:
    """Return the 1-based position of an answer among the options."""
    if answer is None:
        return None

    answer_string = str(answer)

    for index, option in enumerate(options, start=1):
        if _option_label(option) == answer_string:
            return index

    return None


# ---------------------------------------------------------------------------
# Main record builder
# ---------------------------------------------------------------------------

def build_empirical_record(
    *,
    session_id: str,
    player_name: str,
    quiz_seed: int | str | None,
    question: dict[str, Any],
    question_number: int,
    timestamp_question_shown: str,
    timestamp_answer_submitted: str,
    selected_answer: str,
    is_correct: bool,
) -> dict[str, Any]:
    """
    Build one empirical observation for one answered question.

    The function deliberately keeps the observation at the question level.
    The three distractors are stored as fields/JSON within the same row
    rather than becoming separate observations.
    """

    metadata = _extract_generation_metadata(question)
    options = _extract_options(question)

    correct_answer = _extract_correct_answer(question)

    # ---------------------------------------------------------------
    # Basic question information
    # ---------------------------------------------------------------

    question_id = question.get("question_id", question.get("id", ""))

    generator_question_id = _get_metadata_value(
        metadata,
        "question_id",
        "generator_question_id",
        default=question_id,
    )

    question_type = _get_metadata_value(
        metadata,
        "question_type",
        "type",
        default=question.get("question_type", ""),
    )

    difficulty = _get_metadata_value(
        metadata,
        "difficulty",
        "generated_difficulty",
        default=question.get("difficulty", ""),
    )

    requested_difficulty = _get_metadata_value(
        metadata,
        "requested_difficulty",
        "difficulty",
        default=difficulty,
    )

    generated_difficulty = _get_metadata_value(
        metadata,
        "generated_difficulty",
        "difficulty",
        default=difficulty,
    )

    difficulty_label_match = _get_metadata_value(
        metadata,
        "difficulty_label_match",
        default=(
            str(requested_difficulty).lower()
            == str(generated_difficulty).lower()
            if requested_difficulty and generated_difficulty
            else None
        ),
    )

    # ---------------------------------------------------------------
    # Options
    # ---------------------------------------------------------------

    option_labels = [
        _option_label(option)
        for option in options
    ]

    while len(option_labels) < 4:
        option_labels.append("")

    correct_option_number = _find_option_number(
        options,
        correct_answer,
    )

    selected_option_number = _find_option_number(
        options,
        selected_answer,
    )

    # ---------------------------------------------------------------
    # Similarity diagnostics
    # ---------------------------------------------------------------

    distractor_similarities = _normalise_option_list(
        _get_metadata_value(
            metadata,
            "distractor_similarities",
            "option_similarities",
            default=[],
        )
    )

    # Some generators may expose the individual option similarities
    # instead of a list.
    if not distractor_similarities:
        individual = [
            _get_metadata_value(
                metadata,
                f"option_{index}_similarity",
                f"distractor_{index}_similarity",
            )
            for index in range(1, 5)
        ]

        distractor_similarities = [
            value
            for value in individual
            if value is not None
        ]

    # Convert numeric-looking similarity values to floats where possible.
    numeric_similarities: list[float] = []

    for value in distractor_similarities:
        try:
            numeric_similarities.append(float(value))
        except (TypeError, ValueError):
            continue

    target_similarity = _get_metadata_value(
        metadata,
        "target_similarity",
        "difficulty_target_similarity",
        default=None,
    )

    mean_distractor_similarity = _get_metadata_value(
        metadata,
        "mean_distractor_similarity",
        "mean_similarity",
        default=None,
    )

    if mean_distractor_similarity is None and numeric_similarities:
        mean_distractor_similarity = sum(
            numeric_similarities
        ) / len(numeric_similarities)

    median_distractor_similarity = _get_metadata_value(
        metadata,
        "median_distractor_similarity",
        default=None,
    )

    sd_distractor_similarity = _get_metadata_value(
        metadata,
        "sd_distractor_similarity",
        default=None,
    )

    min_distractor_similarity = _get_metadata_value(
        metadata,
        "min_distractor_similarity",
        default=None,
    )

    max_distractor_similarity = _get_metadata_value(
        metadata,
        "max_distractor_similarity",
        default=None,
    )

    # Calculate basic descriptive diagnostics if the generator did not
    # already provide them.
    if numeric_similarities:
        similarity_series = pd.Series(numeric_similarities)

        if median_distractor_similarity is None:
            median_distractor_similarity = float(
                similarity_series.median()
            )

        if sd_distractor_similarity is None:
            sd_distractor_similarity = float(
                similarity_series.std(ddof=1)
            )

        if min_distractor_similarity is None:
            min_distractor_similarity = float(
                similarity_series.min()
            )

        if max_distractor_similarity is None:
            max_distractor_similarity = float(
                similarity_series.max()
            )

    similarity_target_absolute_error = _get_metadata_value(
        metadata,
        "similarity_target_absolute_error",
        "target_similarity_error",
        default=None,
    )

    if (
        similarity_target_absolute_error is None
        and target_similarity is not None
        and mean_distractor_similarity is not None
    ):
        try:
            similarity_target_absolute_error = abs(
                float(mean_distractor_similarity)
                - float(target_similarity)
            )
        except (TypeError, ValueError):
            similarity_target_absolute_error = None

    similarity_target_achieved = _get_metadata_value(
        metadata,
        "similarity_target_achieved",
        "target_achieved",
        default=None,
    )

    # ---------------------------------------------------------------
    # Target country information
    # ---------------------------------------------------------------

    target_country = _get_metadata_value(
        metadata,
        "target_country",
        "country_name",
        default=question.get("target_country", ""),
    )

    target_iso3 = _get_metadata_value(
        metadata,
        "target_iso3",
        "iso3",
        default="",
    )

    target_continent = _get_metadata_value(
        metadata,
        "target_continent",
        "continent",
        default="",
    )

    target_region = _get_metadata_value(
        metadata,
        "target_region",
        "region",
        default="",
    )

    target_capital = _get_metadata_value(
        metadata,
        "target_capital",
        "capital",
        default="",
    )

    target_languages = _get_metadata_value(
        metadata,
        "target_languages",
        "languages",
        default="",
    )

    target_currency_codes = _get_metadata_value(
        metadata,
        "target_currency_codes",
        "currency_codes",
        default="",
    )

    target_borders = _get_metadata_value(
        metadata,
        "target_borders",
        "borders",
        default="",
    )

    target_country_resolution_status = _get_metadata_value(
        metadata,
        "target_country_resolution_status",
        "target_country_resolved",
        default="",
    )

    # ---------------------------------------------------------------
    # Ranking diagnostics
    # ---------------------------------------------------------------

    ranking_metric = _get_metadata_value(
        metadata,
        "ranking_metric",
        "metric",
        default="",
    )

    ranking_direction = _get_metadata_value(
        metadata,
        "ranking_direction",
        default="",
    )

    correct_ranking_value = _get_metadata_value(
        metadata,
        "correct_ranking_value",
        "correct_value",
        default=None,
    )

    valid_numeric_option_count = _get_metadata_value(
        metadata,
        "valid_numeric_option_count",
        default=None,
    )

    # ---------------------------------------------------------------
    # Scoring
    # ---------------------------------------------------------------

    difficulty_weight = _get_metadata_value(
        metadata,
        "difficulty_weight",
        default=question.get("difficulty_weight"),
    )

    weighted_points = _get_metadata_value(
        metadata,
        "weighted_points",
        default=question.get("weighted_points"),
    )

    # ---------------------------------------------------------------
    # Build the final record
    # ---------------------------------------------------------------

    record = {
        # Session / player
        "session_id": session_id,
        "player_name": player_name.strip(),
        "quiz_seed": quiz_seed,
        "question_number": question_number,
        "timestamp_question_shown": timestamp_question_shown,
        "timestamp_answer_submitted": timestamp_answer_submitted,
        "response_time_seconds": _calculate_response_time(
            timestamp_question_shown,
            timestamp_answer_submitted,
        ),

        # Question identity / presentation
        "question_id": question_id,
        "generator_question_id": generator_question_id,
        "question_type": question_type,
        "difficulty": difficulty,
        "requested_difficulty": requested_difficulty,
        "generated_difficulty": generated_difficulty,
        "difficulty_label_match": difficulty_label_match,
        "prompt": question.get("prompt", question.get("question", "")),
        "option_1": option_labels[0],
        "option_2": option_labels[1],
        "option_3": option_labels[2],
        "option_4": option_labels[3],
        "correct_answer": correct_answer,
        "correct_option_number": correct_option_number,
        "selected_answer": selected_answer,
        "selected_option_number": selected_option_number,
        "is_correct": bool(is_correct),

        # Scoring
        "difficulty_weight": difficulty_weight,
        "weighted_points": weighted_points,

        # Difficulty-generation configuration
        "difficulty_target_similarity": _get_metadata_value(
            metadata,
            "difficulty_target_similarity",
            "target_similarity",
            default=None,
        ),
        "similarity_calibration_tolerance": _get_metadata_value(
            metadata,
            "similarity_calibration_tolerance",
            "calibration_tolerance",
            default=None,
        ),
        "target_similarity": target_similarity,
        "target_country_resolution_status":
            target_country_resolution_status,
        "candidate_pool_size": _get_metadata_value(
            metadata,
            "candidate_pool_size",
            default=None,
        ),
        "candidate_pool_size_source": _get_metadata_value(
            metadata,
            "candidate_pool_size_source",
            default="",
        ),
        "calibration_method_exposed_by_generator":
            _get_metadata_value(
                metadata,
                "calibration_method_exposed_by_generator",
                "calibration_method",
                default="",
            ),

        # Target country
        "target_country": target_country,
        "target_iso3": target_iso3,
        "target_continent": target_continent,
        "target_region": target_region,
        "target_capital": target_capital,
        "target_languages": _serialize_value(target_languages),
        "target_currency_codes":
            _serialize_value(target_currency_codes),
        "target_borders": _serialize_value(target_borders),

        # Core similarity
        "option_1_similarity":
            numeric_similarities[0]
            if len(numeric_similarities) > 0
            else None,
        "option_2_similarity":
            numeric_similarities[1]
            if len(numeric_similarities) > 1
            else None,
        "option_3_similarity":
            numeric_similarities[2]
            if len(numeric_similarities) > 2
            else None,
        "option_4_similarity":
            numeric_similarities[3]
            if len(numeric_similarities) > 3
            else None,
        "mean_distractor_similarity":
            mean_distractor_similarity,
        "median_distractor_similarity":
            median_distractor_similarity,
        "sd_distractor_similarity":
            sd_distractor_similarity,
        "min_distractor_similarity":
            min_distractor_similarity,
        "max_distractor_similarity":
            max_distractor_similarity,
        "distractor_similarity_count":
            len(numeric_similarities),
        "distractor_similarities_json":
            _safe_json(numeric_similarities),

        # Calibration
        "similarity_target_absolute_error":
            similarity_target_absolute_error,
        "similarity_target_achieved":
            similarity_target_achieved,
        "similarity_calibration_status":
            _get_metadata_value(
                metadata,
                "similarity_calibration_status",
                "calibration_status",
                default="",
            ),
        "similarity_measure_note":
            _get_metadata_value(
                metadata,
                "similarity_measure_note",
                default="",
            ),

        # Ranking
        "ranking_metric": ranking_metric,
        "ranking_direction": ranking_direction,
        "correct_ranking_value": correct_ranking_value,
        "valid_numeric_option_count":
            valid_numeric_option_count,

        # Individual ranking values
        "option_1_ranking_value":
            _get_metadata_value(
                metadata,
                "option_1_ranking_value",
            ),
        "option_2_ranking_value":
            _get_metadata_value(
                metadata,
                "option_2_ranking_value",
            ),
        "option_3_ranking_value":
            _get_metadata_value(
                metadata,
                "option_3_ranking_value",
            ),
        "option_4_ranking_value":
            _get_metadata_value(
                metadata,
                "option_4_ranking_value",
            ),

        # Rank among four
        "option_1_rank_among_four":
            _get_metadata_value(
                metadata,
                "option_1_rank_among_four",
            ),
        "option_2_rank_among_four":
            _get_metadata_value(
                metadata,
                "option_2_rank_among_four",
            ),
        "option_3_rank_among_four":
            _get_metadata_value(
                metadata,
                "option_3_rank_among_four",
            ),
        "option_4_rank_among_four":
            _get_metadata_value(
                metadata,
                "option_4_rank_among_four",
            ),

        # Log distances
        "option_1_log_distance_from_correct":
            _get_metadata_value(
                metadata,
                "option_1_log_distance_from_correct",
            ),
        "option_2_log_distance_from_correct":
            _get_metadata_value(
                metadata,
                "option_2_log_distance_from_correct",
            ),
        "option_3_log_distance_from_correct":
            _get_metadata_value(
                metadata,
                "option_3_log_distance_from_correct",
            ),
        "option_4_log_distance_from_correct":
            _get_metadata_value(
                metadata,
                "option_4_log_distance_from_correct",
            ),

        # Absolute differences
        "option_1_absolute_difference_from_correct":
            _get_metadata_value(
                metadata,
                "option_1_absolute_difference_from_correct",
            ),
        "option_2_absolute_difference_from_correct":
            _get_metadata_value(
                metadata,
                "option_2_absolute_difference_from_correct",
            ),
        "option_3_absolute_difference_from_correct":
            _get_metadata_value(
                metadata,
                "option_3_absolute_difference_from_correct",
            ),
        "option_4_absolute_difference_from_correct":
            _get_metadata_value(
                metadata,
                "option_4_absolute_difference_from_correct",
            ),

        # Relative differences
        "option_1_relative_difference_from_correct":
            _get_metadata_value(
                metadata,
                "option_1_relative_difference_from_correct",
            ),
        "option_2_relative_difference_from_correct":
            _get_metadata_value(
                metadata,
                "option_2_relative_difference_from_correct",
            ),
        "option_3_relative_difference_from_correct":
            _get_metadata_value(
                metadata,
                "option_3_relative_difference_from_correct",
            ),
        "option_4_relative_difference_from_correct":
            _get_metadata_value(
                metadata,
                "option_4_relative_difference_from_correct",
            ),

        # Full raw metadata
        "question_generation_metadata":
            _safe_json(metadata),
    }

    return record


# ---------------------------------------------------------------------------
# Timestamp / response-time helpers
# ---------------------------------------------------------------------------

def _calculate_response_time(
    timestamp_question_shown: str,
    timestamp_answer_submitted: str,
) -> float | None:
    """Calculate response time in seconds from ISO timestamps."""
    try:
        shown = datetime.fromisoformat(
            timestamp_question_shown.replace("Z", "+00:00")
        )
        submitted = datetime.fromisoformat(
            timestamp_answer_submitted.replace("Z", "+00:00")
        )

        return max(
            0.0,
            (submitted - shown).total_seconds(),
        )

    except (AttributeError, TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# CSV persistence
# ---------------------------------------------------------------------------

def append_empirical_record(record: dict[str, Any]) -> None:
    """
    Append one empirical observation to the CSV.

    The function guarantees the expected column order and creates the
    dataset automatically when necessary.
    """
    ensure_empirical_dataset_exists()

    normalised_record = {
        column: record.get(column, "")
        for column in EMPIRICAL_COLUMNS
    }

    dataframe = pd.DataFrame(
        [normalised_record],
        columns=EMPIRICAL_COLUMNS,
    )

    dataframe.to_csv(
        EMPIRICAL_RESPONSES_PATH,
        mode="a",
        header=False,
        index=False,
    )