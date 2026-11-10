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

from functools import lru_cache

import math

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from around_globe.config import (
    EMPIRICAL_DATA_DIR,
    EMPIRICAL_RESPONSES_PATH,
    MASTER_DATASET_FILENAME,
    PROCESSED_DATA_DIR,
)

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
# Country master-data helpers
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _load_countries_master() -> pd.DataFrame:
    """
    Load the processed countries master dataset.

    The dataset is cached because empirical logging may happen once per
    answered question during a quiz session. Re-reading the CSV for every
    answer would be unnecessary I/O.
    """
    dataset_path = (
        PROCESSED_DATA_DIR
        / MASTER_DATASET_FILENAME
    )

    if not dataset_path.exists():
        return pd.DataFrame()

    return pd.read_csv(
        dataset_path,
        keep_default_na=False,
    )


def _normalise_lookup_text(value: Any) -> str:
    """
    Normalise text for country/option lookup.

    The normalisation is deliberately conservative: it handles
    whitespace and case differences without changing the underlying
    country names.
    """
    if value is None:
        return ""

    return " ".join(
        str(value).strip().casefold().split()
    )


@lru_cache(maxsize=1)
def _build_country_lookup_maps() -> dict[str, dict[str, str]]:
    """
    Build lookup maps for country names, official names and capitals.

    Returns
    -------
    dict
        Maps:
        - country_name -> country_name
        - official_name -> country_name
        - capital -> country_name
    """
    dataframe = _load_countries_master()

    if dataframe.empty:
        return {
            "country_name": {},
            "official_name": {},
            "capital": {},
        }

    maps = {
        "country_name": {},
        "official_name": {},
        "capital": {},
    }

    for _, row in dataframe.iterrows():

        country_name = str(
            row.get("country_name", "")
        ).strip()

        if not country_name:
            continue

        for column in (
            "country_name",
            "official_name",
            "capital",
        ):

            value = str(
                row.get(column, "")
            ).strip()

            if value:
                maps[column][
                    _normalise_lookup_text(value)
                ] = country_name

    return maps


# ---------------------------------------------------------------------------
# Similarity diagnostics helpers
# ---------------------------------------------------------------------------

def _extract_numeric_value(
    value: Any,
) -> float | None:
    """
    Convert a value to float when possible.
    """
    if value is None:
        return None

    try:
        numeric_value = float(value)

        if math.isfinite(numeric_value):
            return numeric_value

    except (TypeError, ValueError):

        pass

    return None


def _extract_similarity_for_option(
    option: Any,
    similarity_scores: dict[str, Any],
) -> float | None:
    """
    Extract the similarity score corresponding to a displayed option.

    Similarity metadata may use country names while the displayed option
    may be a capital. Therefore the function first attempts a direct
    option lookup and then resolves the option to a country.
    """

    if not isinstance(
        similarity_scores,
        dict,
    ):
        return None

    option_text = str(
        option
    ).strip()

    # ---------------------------------------------------------------
    # 1. Direct lookup
    #
    # This handles question types where similarity_scores are keyed
    # by the displayed answer itself, such as language answers.
    # ---------------------------------------------------------------

    for key, value in similarity_scores.items():

        if (
            _normalise_lookup_text(key)
            == _normalise_lookup_text(option_text)
        ):
            return _extract_numeric_value(
                value
            )

    # ---------------------------------------------------------------
    # 2. Resolve displayed option to country
    #
    # This handles cases such as:
    #
    # displayed option = "Antananarivo"
    # metadata key      = "Madagascar"
    # ---------------------------------------------------------------

    resolved_country = (
        _resolve_option_to_country(
            option_text
        )
    )

    if resolved_country is None:
        return None

    for key, value in similarity_scores.items():

        if (
            _normalise_lookup_text(key)
            == _normalise_lookup_text(
                resolved_country
            )
        ):
            return _extract_numeric_value(
                value
            )

    return None


def _extract_option_similarities(
    options: list[Any],
    similarity_scores: Any,
) -> list[float | None]:
    """
    Extract similarity values in the exact displayed-option order.

    The returned list always corresponds to:

        option_1
        option_2
        option_3
        option_4

    The correct answer normally has no entry in similarity_scores,
    because the generator stores similarity scores for distractors.
    """
    if not isinstance(
        similarity_scores,
        dict,
    ):
        return [
            None
            for _ in range(4)
        ]

    similarities = []

    for option in options[:4]:

        similarities.append(
            _extract_similarity_for_option(
                option,
                similarity_scores,
            )
        )

    while len(similarities) < 4:
        similarities.append(None)

    return similarities[:4]


def _calculate_similarity_statistics(
    option_similarities: list[float | None],
    correct_option_number: int | None,
) -> dict[str, Any]:
    """
    Calculate descriptive statistics from the three distractor
    similarities.

    The correct option is excluded explicitly.
    """
    distractor_values = []

    for index, value in enumerate(
        option_similarities,
        start=1,
    ):

        if (
            correct_option_number is not None
            and index == correct_option_number
        ):
            continue

        numeric_value = _extract_numeric_value(
            value
        )

        if numeric_value is not None:
            distractor_values.append(
                numeric_value
            )

    if not distractor_values:
        return {
            "mean": None,
            "median": None,
            "sd": None,
            "min": None,
            "max": None,
            "count": 0,
            "json": "[]",
        }

    series = pd.Series(
        distractor_values,
        dtype="float64",
    )

    return {
        "mean": float(
            series.mean()
        ),
        "median": float(
            series.median()
        ),
        "sd": (
            float(series.std(ddof=1))
            if len(distractor_values) > 1
            else 0.0
        ),
        "min": float(
            series.min()
        ),
        "max": float(
            series.max()
        ),
        "count": len(
            distractor_values
        ),
        "json": _safe_json(
            distractor_values
        ),
    }

# ---------------------------------------------------------------------------
# Ranking diagnostics helpers
# ---------------------------------------------------------------------------

def _extract_ranking_values(
    options: list[Any],
    values: Any,
) -> list[float | None]:
    """
    Extract ranking values from the generator's nested ``values`` dict.

    Ranking metadata is keyed by country names, while the displayed
    options are normally country names as well. Country resolution is
    also attempted for robustness.
    """
    if not isinstance(
        values,
        dict,
    ):
        return [
            None
            for _ in range(4)
        ]

    extracted = []

    for option in options[:4]:

        value = None

        # Direct lookup.
        for key, candidate_value in values.items():

            if (
                _normalise_lookup_text(key)
                == _normalise_lookup_text(option)
            ):
                value = candidate_value
                break

        # Country-resolution lookup.
        if value is None:

            resolved_country = (
                _resolve_option_to_country(
                    option
                )
            )

            if resolved_country:

                for key, candidate_value in values.items():

                    if (
                        _normalise_lookup_text(key)
                        == _normalise_lookup_text(
                            resolved_country
                        )
                    ):
                        value = candidate_value
                        break

        extracted.append(
            _extract_numeric_value(
                value
            )
        )

    while len(extracted) < 4:
        extracted.append(None)

    return extracted[:4]


def _calculate_ranking_diagnostics(
    ranking_values: list[float | None],
    correct_option_number: int | None,
    ranking_direction: Any,
) -> dict[str, Any]:
    """
    Calculate ranking diagnostics from the four numeric option values.

    ``highest`` means larger values receive better ranks.

    ``lowest`` means smaller values receive better ranks.
    """
    valid_values = [
        value
        for value in ranking_values
        if value is not None
    ]

    if not valid_values:
        return {
            "correct_value": None,
            "valid_count": 0,
            "ranks": [None] * 4,
            "log_distances": [None] * 4,
            "absolute_differences": [None] * 4,
            "relative_differences": [None] * 4,
        }

    correct_value = None

    if (
        correct_option_number is not None
        and 1 <= correct_option_number <= 4
    ):
        correct_value = ranking_values[
            correct_option_number - 1
        ]

    direction = str(
        ranking_direction or ""
    ).strip().lower()

    descending = direction in {
        "highest",
        "high",
        "descending",
        "largest",
        "max",
        "maximum",
    }

    ascending = direction in {
        "lowest",
        "low",
        "ascending",
        "smallest",
        "min",
        "minimum",
    }

    # If the generator uses an unrecognised direction, do not invent
    # a ranking order.
    if not (
        descending
        or ascending
    ):
        ranks = [None] * 4

    else:

        indexed_values = [
            (
                index,
                value,
            )
            for index, value
            in enumerate(
                ranking_values,
                start=1,
            )
            if value is not None
        ]

        sorted_values = sorted(
            indexed_values,
            key=lambda item: item[1],
            reverse=descending,
        )

        ranks = [None] * 4

        for rank, (
            index,
            _value,
        ) in enumerate(
            sorted_values,
            start=1,
        ):
            ranks[index - 1] = rank

    log_distances = [None] * 4
    absolute_differences = [None] * 4
    relative_differences = [None] * 4

    if (
        correct_value is not None
        and correct_value != 0
    ):

        for index, value in enumerate(
            ranking_values
        ):

            if value is None:
                continue

            absolute_difference = abs(
                value - correct_value
            )

            absolute_differences[index] = (
                absolute_difference
            )

            relative_differences[index] = (
                absolute_difference
                / abs(correct_value)
            )

            if (
                value > 0
                and correct_value > 0
            ):
                log_distances[index] = abs(
                    math.log(
                        value
                        / correct_value
                    )
                )

    return {
        "correct_value": correct_value,
        "valid_count": len(valid_values),
        "ranks": ranks,
        "log_distances": log_distances,
        "absolute_differences":
            absolute_differences,
        "relative_differences":
            relative_differences,
    }

def _resolve_option_to_country(
    option: Any,
) -> str | None:
    """
    Resolve a displayed answer option to a country name.

    Resolution order:

    1. Exact country name.
    2. Official country name.
    3. Capital city.

    This is particularly important for question types such as
    ``country_to_capital`` where the displayed option is a capital,
    while generator similarity metadata is keyed by country.
    """
    option_text = _normalise_lookup_text(option)

    if not option_text:
        return None

    maps = _build_country_lookup_maps()

    for map_name in (
        "country_name",
        "official_name",
        "capital",
    ):

        country_name = maps[map_name].get(
            option_text
        )

        if country_name:
            return country_name

    return None


def _find_country_row(
    country_name: Any,
) -> pd.Series | None:
    """
    Find a country row in countries_master.csv.

    The lookup supports country names, official names and capitals.
    """
    resolved_country = _resolve_option_to_country(
        country_name
    )

    if resolved_country is None:
        return None

    dataframe = _load_countries_master()

    if dataframe.empty:
        return None

    matches = dataframe[
        dataframe["country_name"].map(
            _normalise_lookup_text
        )
        == _normalise_lookup_text(
            resolved_country
        )
    ]

    if matches.empty:
        return None

    return matches.iloc[0]


def _clean_master_value(
    value: Any,
) -> Any:
    """
    Convert pandas missing values into CSV-safe empty values.
    """
    if value is None:
        return ""

    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass

    return value


def _extract_target_country_attributes(
    target_country: Any,
) -> dict[str, Any]:
    """
    Resolve target-country attributes from countries_master.csv.

    Returns all attributes available in the current master dataset.
    """
    row = _find_country_row(
        target_country
    )

    if row is None:
        return {
            "target_country_resolution_status":
                "not_found",
            "target_country": (
                str(target_country).strip()
                if target_country is not None
                else ""
            ),
            "target_iso3": "",
            "target_continent": "",
            "target_region": "",
            "target_capital": "",
            "target_languages": "",
            "target_currency_codes": "",
            "target_borders": "",
        }

    return {
        "target_country_resolution_status":
            "resolved",
        "target_country":
            _clean_master_value(
                row.get("country_name")
            ),
        "target_iso3":
            _clean_master_value(
                row.get("iso3")
            ),
        "target_continent":
            _clean_master_value(
                row.get("continent")
            ),
        "target_region":
            _clean_master_value(
                row.get("region")
            ),
        "target_capital":
            _clean_master_value(
                row.get("capital")
            ),
        "target_languages":
            _clean_master_value(
                row.get("languages")
            ),
        "target_currency_codes":
            _clean_master_value(
                row.get("currency_codes")
            ),
        "target_borders":
            _clean_master_value(
                row.get("borders")
            ),
    }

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

# def build_empirical_record(
#     *,
#     session_id: str,
#     player_name: str,
#     quiz_seed: int | str | None,
#     question: dict[str, Any],
#     question_number: int,
#     timestamp_question_shown: datetime | str,
#     timestamp_answer_submitted: datetime | str,
#     selected_answer: str,
#     is_correct: bool,
#     difficulty_weight: float,
#     weighted_points: float,
# ) -> dict[str, Any]:
#     """
#     Build one empirical observation for one answered question.

#     The function deliberately keeps the observation at the question level.
#     The three distractors are stored as fields/JSON within the same row
#     rather than becoming separate observations.

#     The scoring fields are supplied by QuizSession.submit_answer()
#     through the application layer because they depend on the player's
#     submitted answer.
#     """

#     metadata = _extract_generation_metadata(question)
#     options = _extract_options(question)

#     correct_answer = _extract_correct_answer(question)

#     # ---------------------------------------------------------------
#     # Basic question information
#     # ---------------------------------------------------------------

#     question_id = question.get("question_id", question.get("id", ""))

#     generator_question_id = _get_metadata_value(
#         metadata,
#         "question_id",
#         "generator_question_id",
#         default=question_id,
#     )

#     question_type = _get_metadata_value(
#         metadata,
#         "question_type",
#         "type",
#         default=question.get("question_type", ""),
#     )

#     difficulty = _get_metadata_value(
#         metadata,
#         "difficulty",
#         "generated_difficulty",
#         default=question.get("difficulty", ""),
#     )

#     requested_difficulty = _get_metadata_value(
#         metadata,
#         "requested_difficulty",
#         "difficulty",
#         default=difficulty,
#     )

#     generated_difficulty = _get_metadata_value(
#         metadata,
#         "generated_difficulty",
#         "difficulty",
#         default=difficulty,
#     )

#     difficulty_label_match = _get_metadata_value(
#         metadata,
#         "difficulty_label_match",
#         default=(
#             str(requested_difficulty).lower()
#             == str(generated_difficulty).lower()
#             if requested_difficulty and generated_difficulty
#             else None
#         ),
#     )

#     # ---------------------------------------------------------------
#     # Options
#     # ---------------------------------------------------------------

#     option_labels = [
#         _option_label(option)
#         for option in options
#     ]

#     while len(option_labels) < 4:
#         option_labels.append("")

#     correct_option_number = _find_option_number(
#         options,
#         correct_answer,
#     )

#     selected_option_number = _find_option_number(
#         options,
#         selected_answer,
#     )

#     # ---------------------------------------------------------------
#     # Similarity diagnostics
#     # ---------------------------------------------------------------

#     distractor_similarities = _normalise_option_list(
#         _get_metadata_value(
#             metadata,
#             "distractor_similarities",
#             "option_similarities",
#             default=[],
#         )
#     )

#     # Some generators may expose the individual option similarities
#     # instead of a list.
#     if not distractor_similarities:
#         individual = [
#             _get_metadata_value(
#                 metadata,
#                 f"option_{index}_similarity",
#                 f"distractor_{index}_similarity",
#             )
#             for index in range(1, 5)
#         ]

#         distractor_similarities = [
#             value
#             for value in individual
#             if value is not None
#         ]

#     # Convert numeric-looking similarity values to floats where possible.
#     numeric_similarities: list[float] = []

#     for value in distractor_similarities:
#         try:
#             numeric_similarities.append(float(value))
#         except (TypeError, ValueError):
#             continue

#     target_similarity = _get_metadata_value(
#         metadata,
#         "target_similarity",
#         "difficulty_target_similarity",
#         default=None,
#     )

#     mean_distractor_similarity = _get_metadata_value(
#         metadata,
#         "mean_distractor_similarity",
#         "mean_similarity",
#         default=None,
#     )

#     if mean_distractor_similarity is None and numeric_similarities:
#         mean_distractor_similarity = sum(
#             numeric_similarities
#         ) / len(numeric_similarities)

#     median_distractor_similarity = _get_metadata_value(
#         metadata,
#         "median_distractor_similarity",
#         default=None,
#     )

#     sd_distractor_similarity = _get_metadata_value(
#         metadata,
#         "sd_distractor_similarity",
#         default=None,
#     )

#     min_distractor_similarity = _get_metadata_value(
#         metadata,
#         "min_distractor_similarity",
#         default=None,
#     )

#     max_distractor_similarity = _get_metadata_value(
#         metadata,
#         "max_distractor_similarity",
#         default=None,
#     )

#     # Calculate basic descriptive diagnostics if the generator did not
#     # already provide them.
#     if numeric_similarities:
#         similarity_series = pd.Series(numeric_similarities)

#         if median_distractor_similarity is None:
#             median_distractor_similarity = float(
#                 similarity_series.median()
#             )

#         if sd_distractor_similarity is None:
#             sd_distractor_similarity = float(
#                 similarity_series.std(ddof=1)
#             )

#         if min_distractor_similarity is None:
#             min_distractor_similarity = float(
#                 similarity_series.min()
#             )

#         if max_distractor_similarity is None:
#             max_distractor_similarity = float(
#                 similarity_series.max()
#             )

#     similarity_target_absolute_error = _get_metadata_value(
#         metadata,
#         "similarity_target_absolute_error",
#         "target_similarity_error",
#         default=None,
#     )

#     if (
#         similarity_target_absolute_error is None
#         and target_similarity is not None
#         and mean_distractor_similarity is not None
#     ):
#         try:
#             similarity_target_absolute_error = abs(
#                 float(mean_distractor_similarity)
#                 - float(target_similarity)
#             )
#         except (TypeError, ValueError):
#             similarity_target_absolute_error = None

#     similarity_target_achieved = _get_metadata_value(
#         metadata,
#         "similarity_target_achieved",
#         "target_achieved",
#         default=None,
#     )

#     # ---------------------------------------------------------------
#     # Target country information
#     # ---------------------------------------------------------------

#     target_country = _get_metadata_value(
#         metadata,
#         "target_country",
#         "country_name",
#         default=question.get("target_country", ""),
#     )

#     target_iso3 = _get_metadata_value(
#         metadata,
#         "target_iso3",
#         "iso3",
#         default="",
#     )

#     target_continent = _get_metadata_value(
#         metadata,
#         "target_continent",
#         "continent",
#         default="",
#     )

#     target_region = _get_metadata_value(
#         metadata,
#         "target_region",
#         "region",
#         default="",
#     )

#     target_capital = _get_metadata_value(
#         metadata,
#         "target_capital",
#         "capital",
#         default="",
#     )

#     target_languages = _get_metadata_value(
#         metadata,
#         "target_languages",
#         "languages",
#         default="",
#     )

#     target_currency_codes = _get_metadata_value(
#         metadata,
#         "target_currency_codes",
#         "currency_codes",
#         default="",
#     )

#     target_borders = _get_metadata_value(
#         metadata,
#         "target_borders",
#         "borders",
#         default="",
#     )

#     target_country_resolution_status = _get_metadata_value(
#         metadata,
#         "target_country_resolution_status",
#         "target_country_resolved",
#         default="",
#     )

#     # ---------------------------------------------------------------
#     # Ranking diagnostics
#     # ---------------------------------------------------------------

#     ranking_metric = _get_metadata_value(
#         metadata,
#         "ranking_metric",
#         "metric",
#         default="",
#     )

#     ranking_direction = _get_metadata_value(
#         metadata,
#         "ranking_direction",
#         default="",
#     )

#     correct_ranking_value = _get_metadata_value(
#         metadata,
#         "correct_ranking_value",
#         "correct_value",
#         default=None,
#     )

#     valid_numeric_option_count = _get_metadata_value(
#         metadata,
#         "valid_numeric_option_count",
#         default=None,
#     )

#     # ---------------------------------------------------------------
#     # Scoring
#     # ---------------------------------------------------------------

#     # These values are calculated by QuizSession.submit_answer()
#     # and passed explicitly by the application layer.
#     #
#     # They must not be read from question-generation metadata because
#     # scoring is a player-response property, not a question-generation
#     # property.

#     difficulty_weight = float(difficulty_weight)
#     weighted_points = float(weighted_points)

#     # ---------------------------------------------------------------
#     # Build the final record
#     # ---------------------------------------------------------------

#     record = {
#         # Session / player
#         "session_id": session_id,
#         "player_name": player_name.strip(),
#         "quiz_seed": quiz_seed,
#         "question_number": question_number,
#         "timestamp_question_shown": timestamp_question_shown,
#         "timestamp_answer_submitted": timestamp_answer_submitted,
#         "response_time_seconds": _calculate_response_time(
#             timestamp_question_shown,
#             timestamp_answer_submitted,
#         ),

#         # Question identity / presentation
#         "question_id": question_id,
#         "generator_question_id": generator_question_id,
#         "question_type": question_type,
#         "difficulty": difficulty,
#         "requested_difficulty": requested_difficulty,
#         "generated_difficulty": generated_difficulty,
#         "difficulty_label_match": difficulty_label_match,
#         "prompt": question.get("prompt", question.get("question", "")),
#         "option_1": option_labels[0],
#         "option_2": option_labels[1],
#         "option_3": option_labels[2],
#         "option_4": option_labels[3],
#         "correct_answer": correct_answer,
#         "correct_option_number": correct_option_number,
#         "selected_answer": selected_answer,
#         "selected_option_number": selected_option_number,
#         "is_correct": bool(is_correct),

#         # Scoring
#         "difficulty_weight": difficulty_weight,
#         "weighted_points": weighted_points,

#         # Difficulty-generation configuration
#         "difficulty_target_similarity": _get_metadata_value(
#             metadata,
#             "difficulty_target_similarity",
#             "target_similarity",
#             default=None,
#         ),
#         "similarity_calibration_tolerance": _get_metadata_value(
#             metadata,
#             "similarity_calibration_tolerance",
#             "calibration_tolerance",
#             default=None,
#         ),
#         "target_similarity": target_similarity,
#         "target_country_resolution_status":
#             target_country_resolution_status,
#         "candidate_pool_size": _get_metadata_value(
#             metadata,
#             "candidate_pool_size",
#             default=None,
#         ),
#         "candidate_pool_size_source": _get_metadata_value(
#             metadata,
#             "candidate_pool_size_source",
#             default="",
#         ),
#         "calibration_method_exposed_by_generator":
#             _get_metadata_value(
#                 metadata,
#                 "calibration_method_exposed_by_generator",
#                 "calibration_method",
#                 default="",
#             ),

#         # Target country
#         "target_country": target_country,
#         "target_iso3": target_iso3,
#         "target_continent": target_continent,
#         "target_region": target_region,
#         "target_capital": target_capital,
#         "target_languages": _serialize_value(target_languages),
#         "target_currency_codes":
#             _serialize_value(target_currency_codes),
#         "target_borders": _serialize_value(target_borders),

#         # Core similarity
#         "option_1_similarity":
#             numeric_similarities[0]
#             if len(numeric_similarities) > 0
#             else None,
#         "option_2_similarity":
#             numeric_similarities[1]
#             if len(numeric_similarities) > 1
#             else None,
#         "option_3_similarity":
#             numeric_similarities[2]
#             if len(numeric_similarities) > 2
#             else None,
#         "option_4_similarity":
#             numeric_similarities[3]
#             if len(numeric_similarities) > 3
#             else None,
#         "mean_distractor_similarity":
#             mean_distractor_similarity,
#         "median_distractor_similarity":
#             median_distractor_similarity,
#         "sd_distractor_similarity":
#             sd_distractor_similarity,
#         "min_distractor_similarity":
#             min_distractor_similarity,
#         "max_distractor_similarity":
#             max_distractor_similarity,
#         "distractor_similarity_count":
#             len(numeric_similarities),
#         "distractor_similarities_json":
#             _safe_json(numeric_similarities),

#         # Calibration
#         "similarity_target_absolute_error":
#             similarity_target_absolute_error,
#         "similarity_target_achieved":
#             similarity_target_achieved,
#         "similarity_calibration_status":
#             _get_metadata_value(
#                 metadata,
#                 "similarity_calibration_status",
#                 "calibration_status",
#                 default="",
#             ),
#         "similarity_measure_note":
#             _get_metadata_value(
#                 metadata,
#                 "similarity_measure_note",
#                 default="",
#             ),

#         # Ranking
#         "ranking_metric": ranking_metric,
#         "ranking_direction": ranking_direction,
#         "correct_ranking_value": correct_ranking_value,
#         "valid_numeric_option_count":
#             valid_numeric_option_count,

#         # Individual ranking values
#         "option_1_ranking_value":
#             _get_metadata_value(
#                 metadata,
#                 "option_1_ranking_value",
#             ),
#         "option_2_ranking_value":
#             _get_metadata_value(
#                 metadata,
#                 "option_2_ranking_value",
#             ),
#         "option_3_ranking_value":
#             _get_metadata_value(
#                 metadata,
#                 "option_3_ranking_value",
#             ),
#         "option_4_ranking_value":
#             _get_metadata_value(
#                 metadata,
#                 "option_4_ranking_value",
#             ),

#         # Rank among four
#         "option_1_rank_among_four":
#             _get_metadata_value(
#                 metadata,
#                 "option_1_rank_among_four",
#             ),
#         "option_2_rank_among_four":
#             _get_metadata_value(
#                 metadata,
#                 "option_2_rank_among_four",
#             ),
#         "option_3_rank_among_four":
#             _get_metadata_value(
#                 metadata,
#                 "option_3_rank_among_four",
#             ),
#         "option_4_rank_among_four":
#             _get_metadata_value(
#                 metadata,
#                 "option_4_rank_among_four",
#             ),

#         # Log distances
#         "option_1_log_distance_from_correct":
#             _get_metadata_value(
#                 metadata,
#                 "option_1_log_distance_from_correct",
#             ),
#         "option_2_log_distance_from_correct":
#             _get_metadata_value(
#                 metadata,
#                 "option_2_log_distance_from_correct",
#             ),
#         "option_3_log_distance_from_correct":
#             _get_metadata_value(
#                 metadata,
#                 "option_3_log_distance_from_correct",
#             ),
#         "option_4_log_distance_from_correct":
#             _get_metadata_value(
#                 metadata,
#                 "option_4_log_distance_from_correct",
#             ),

#         # Absolute differences
#         "option_1_absolute_difference_from_correct":
#             _get_metadata_value(
#                 metadata,
#                 "option_1_absolute_difference_from_correct",
#             ),
#         "option_2_absolute_difference_from_correct":
#             _get_metadata_value(
#                 metadata,
#                 "option_2_absolute_difference_from_correct",
#             ),
#         "option_3_absolute_difference_from_correct":
#             _get_metadata_value(
#                 metadata,
#                 "option_3_absolute_difference_from_correct",
#             ),
#         "option_4_absolute_difference_from_correct":
#             _get_metadata_value(
#                 metadata,
#                 "option_4_absolute_difference_from_correct",
#             ),

#         # Relative differences
#         "option_1_relative_difference_from_correct":
#             _get_metadata_value(
#                 metadata,
#                 "option_1_relative_difference_from_correct",
#             ),
#         "option_2_relative_difference_from_correct":
#             _get_metadata_value(
#                 metadata,
#                 "option_2_relative_difference_from_correct",
#             ),
#         "option_3_relative_difference_from_correct":
#             _get_metadata_value(
#                 metadata,
#                 "option_3_relative_difference_from_correct",
#             ),
#         "option_4_relative_difference_from_correct":
#             _get_metadata_value(
#                 metadata,
#                 "option_4_relative_difference_from_correct",
#             ),

#         # Full raw metadata
#         "question_generation_metadata":
#             _safe_json(metadata),
#     }

#     return record


def build_empirical_record(
    *,
    session_id: str,
    player_name: str,
    quiz_seed: int | str | None,
    question: dict[str, Any],
    question_number: int,
    timestamp_question_shown: datetime | str,
    timestamp_answer_submitted: datetime | str,
    selected_answer: str,
    is_correct: bool,
    difficulty_weight: float,
    weighted_points: float,
) -> dict[str, Any]:
    """
    Build one empirical observation for one answered question.

    The record combines question-generation metadata with the actual
    player response.

    Scoring values are supplied directly by QuizSession.submit_answer()
    because they depend on the player's submitted answer.
    """

    metadata = _extract_generation_metadata(
        question
    )

    options = _extract_options(
        question
    )

    correct_answer = _extract_correct_answer(
        question
    )

    # ---------------------------------------------------------------
    # Basic question information
    # ---------------------------------------------------------------

    question_id = question.get(
        "question_id",
        question.get(
            "id",
            "",
        ),
    )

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
        default=question.get(
            "question_type",
            "",
        ),
    )

    difficulty = _get_metadata_value(
        metadata,
        "difficulty",
        "generated_difficulty",
        default=question.get(
            "difficulty",
            "",
        ),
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
            str(
                requested_difficulty
            ).lower()
            ==
            str(
                generated_difficulty
            ).lower()
            if (
                requested_difficulty
                and generated_difficulty
            )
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

    similarity_scores = metadata.get(
        "similarity_scores",
        {},
    )

    option_similarities = (
        _extract_option_similarities(
            options,
            similarity_scores,
        )
    )

    similarity_statistics = (
        _calculate_similarity_statistics(
            option_similarities,
            correct_option_number,
        )
    )

    observed_target_similarity = (
        _extract_numeric_value(
            metadata.get(
                "target_similarity"
            )
        )
    )

    # IMPORTANT:
    #
    # target_similarity = observed similarity
    #
    # fixed_target = intended difficulty target
    #
    difficulty_target_similarity = (
        _extract_numeric_value(
            metadata.get(
                "fixed_target"
            )
        )
    )

    similarity_target_absolute_error = (
        _extract_numeric_value(
            metadata.get(
                "similarity_target_absolute_error"
            )
        )
    )

    # If the generator did not explicitly provide the error,
    # calculate it from the observed target and intended target.
    if (
        similarity_target_absolute_error is None
        and (
            observed_target_similarity
            is not None
        )
        and (
            difficulty_target_similarity
            is not None
        )
    ):
        similarity_target_absolute_error = abs(
            observed_target_similarity
            - difficulty_target_similarity
        )

    similarity_target_achieved = (
        _get_metadata_value(
            metadata,
            "similarity_target_achieved",
            "target_achieved",
            default=None,
        )
    )

    # ---------------------------------------------------------------
    # Target country
    # ---------------------------------------------------------------

    target_country = _get_metadata_value(
        metadata,
        "target_country",
        "country_name",
        default=question.get(
            "target_country",
            "",
        ),
    )

    target_country_attributes = (
        _extract_target_country_attributes(
            target_country
        )
    )

    target_country_resolution_status = (
        _get_metadata_value(
            metadata,
            "target_country_resolution_status",
            "target_country_resolved",
            default=(
                target_country_attributes[
                    "target_country_resolution_status"
                ]
            ),
        )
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

    ranking_values = (
        _extract_ranking_values(
            options,
            metadata.get(
                "values",
                {},
            ),
        )
    )

    ranking_diagnostics = (
        _calculate_ranking_diagnostics(
            ranking_values,
            correct_option_number,
            ranking_direction,
        )
    )

    # ---------------------------------------------------------------
    # Scoring
    # ---------------------------------------------------------------

    # These values are calculated by
    # QuizSession.submit_answer().
    #
    # They are deliberately NOT read from question metadata.
    difficulty_weight = float(
        difficulty_weight
    )

    weighted_points = float(
        weighted_points
    )

    # ---------------------------------------------------------------
    # Final record
    # ---------------------------------------------------------------

    record = {

        # -----------------------------------------------------------
        # Session / player
        # -----------------------------------------------------------

        "session_id":
            session_id,

        "player_name":
            player_name.strip(),

        "quiz_seed":
            quiz_seed,

        "question_number":
            question_number,

        "timestamp_question_shown":
            timestamp_question_shown,

        "timestamp_answer_submitted":
            timestamp_answer_submitted,

        "response_time_seconds":
            _calculate_response_time(
                timestamp_question_shown,
                timestamp_answer_submitted,
            ),

        # -----------------------------------------------------------
        # Question identity / presentation
        # -----------------------------------------------------------

        "question_id":
            question_id,

        "generator_question_id":
            generator_question_id,

        "question_type":
            question_type,

        "difficulty":
            difficulty,

        "requested_difficulty":
            requested_difficulty,

        "generated_difficulty":
            generated_difficulty,

        "difficulty_label_match":
            difficulty_label_match,

        "prompt":
            question.get(
                "prompt",
                question.get(
                    "question",
                    "",
                ),
            ),

        "option_1":
            option_labels[0],

        "option_2":
            option_labels[1],

        "option_3":
            option_labels[2],

        "option_4":
            option_labels[3],

        "correct_answer":
            correct_answer,

        "correct_option_number":
            correct_option_number,

        "selected_answer":
            selected_answer,

        "selected_option_number":
            selected_option_number,

        "is_correct":
            bool(is_correct),

        # -----------------------------------------------------------
        # Scoring
        # -----------------------------------------------------------

        "difficulty_weight":
            difficulty_weight,

        "weighted_points":
            weighted_points,

        # -----------------------------------------------------------
        # Difficulty-generation configuration
        # -----------------------------------------------------------

        "difficulty_target_similarity":
            difficulty_target_similarity,

        "similarity_calibration_tolerance":
            _get_metadata_value(
                metadata,
                "similarity_calibration_tolerance",
                "calibration_tolerance",
                default=None,
            ),

        "target_similarity":
            observed_target_similarity,

        "target_country_resolution_status":
            target_country_resolution_status,

        "candidate_pool_size": _get_metadata_value(
            metadata,
            "candidate_pool_size",
            "candidate_count",
            default=None,
        ),

        "candidate_pool_size_source":
            _get_metadata_value(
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

        # -----------------------------------------------------------
        # Target country
        # -----------------------------------------------------------

        "target_country":
            target_country_attributes[
                "target_country"
            ],

        "target_iso3":
            target_country_attributes[
                "target_iso3"
            ],

        "target_continent":
            target_country_attributes[
                "target_continent"
            ],

        "target_region":
            target_country_attributes[
                "target_region"
            ],

        "target_capital":
            target_country_attributes[
                "target_capital"
            ],

        "target_languages":
            _serialize_value(
                target_country_attributes[
                    "target_languages"
                ]
            ),

        "target_currency_codes":
            _serialize_value(
                target_country_attributes[
                    "target_currency_codes"
                ]
            ),

        "target_borders":
            _serialize_value(
                target_country_attributes[
                    "target_borders"
                ]
            ),

        # -----------------------------------------------------------
        # Core option similarity
        # -----------------------------------------------------------

        "option_1_similarity":
            option_similarities[0],

        "option_2_similarity":
            option_similarities[1],

        "option_3_similarity":
            option_similarities[2],

        "option_4_similarity":
            option_similarities[3],

        "mean_distractor_similarity":
            similarity_statistics[
                "mean"
            ],

        "median_distractor_similarity":
            similarity_statistics[
                "median"
            ],

        "sd_distractor_similarity":
            similarity_statistics[
                "sd"
            ],

        "min_distractor_similarity":
            similarity_statistics[
                "min"
            ],

        "max_distractor_similarity":
            similarity_statistics[
                "max"
            ],

        "distractor_similarity_count":
            similarity_statistics[
                "count"
            ],

        "distractor_similarities_json":
            similarity_statistics[
                "json"
            ],

        # -----------------------------------------------------------
        # Calibration outcome
        # -----------------------------------------------------------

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

        # -----------------------------------------------------------
        # Ranking diagnostics
        # -----------------------------------------------------------

        "ranking_metric":
            ranking_metric,

        "ranking_direction":
            ranking_direction,

        "correct_ranking_value":
            ranking_diagnostics[
                "correct_value"
            ],

        "valid_numeric_option_count":
            ranking_diagnostics[
                "valid_count"
            ],

        "option_1_ranking_value":
            ranking_values[0],

        "option_2_ranking_value":
            ranking_values[1],

        "option_3_ranking_value":
            ranking_values[2],

        "option_4_ranking_value":
            ranking_values[3],

        "option_1_rank_among_four":
            ranking_diagnostics[
                "ranks"
            ][0],

        "option_2_rank_among_four":
            ranking_diagnostics[
                "ranks"
            ][1],

        "option_3_rank_among_four":
            ranking_diagnostics[
                "ranks"
            ][2],

        "option_4_rank_among_four":
            ranking_diagnostics[
                "ranks"
            ][3],

        "option_1_log_distance_from_correct":
            ranking_diagnostics[
                "log_distances"
            ][0],

        "option_2_log_distance_from_correct":
            ranking_diagnostics[
                "log_distances"
            ][1],

        "option_3_log_distance_from_correct":
            ranking_diagnostics[
                "log_distances"
            ][2],

        "option_4_log_distance_from_correct":
            ranking_diagnostics[
                "log_distances"
            ][3],

        "option_1_absolute_difference_from_correct":
            ranking_diagnostics[
                "absolute_differences"
            ][0],

        "option_2_absolute_difference_from_correct":
            ranking_diagnostics[
                "absolute_differences"
            ][1],

        "option_3_absolute_difference_from_correct":
            ranking_diagnostics[
                "absolute_differences"
            ][2],

        "option_4_absolute_difference_from_correct":
            ranking_diagnostics[
                "absolute_differences"
            ][3],

        "option_1_relative_difference_from_correct":
            ranking_diagnostics[
                "relative_differences"
            ][0],

        "option_2_relative_difference_from_correct":
            ranking_diagnostics[
                "relative_differences"
            ][1],

        "option_3_relative_difference_from_correct":
            ranking_diagnostics[
                "relative_differences"
            ][2],

        "option_4_relative_difference_from_correct":
            ranking_diagnostics[
                "relative_differences"
            ][3],

        # -----------------------------------------------------------
        # Full raw generator metadata
        # -----------------------------------------------------------

        "question_generation_metadata":
            _safe_json(
                metadata
            ),
    }

    return record

# ---------------------------------------------------------------------------
# Timestamp / response-time helpers
# ---------------------------------------------------------------------------

def _calculate_response_time(
    timestamp_question_shown: datetime | str,
    timestamp_answer_submitted: datetime | str,
) -> float | None:
    """
    Calculate response time in seconds.

    The function accepts either timezone-aware datetime objects
    or ISO-formatted timestamp strings.

    Parameters
    ----------
    timestamp_question_shown:
        Timestamp recorded when the question was displayed.

    timestamp_answer_submitted:
        Timestamp recorded when the player submitted the answer.

    Returns
    -------
    float | None
        Response time in seconds, or None if the timestamps
        cannot be parsed safely.
    """

    try:
        if isinstance(
            timestamp_question_shown,
            datetime,
        ):
            shown = timestamp_question_shown

        else:
            shown = datetime.fromisoformat(
                str(timestamp_question_shown).replace(
                    "Z",
                    "+00:00",
                )
            )

        if isinstance(
            timestamp_answer_submitted,
            datetime,
        ):
            submitted = timestamp_answer_submitted

        else:
            submitted = datetime.fromisoformat(
                str(timestamp_answer_submitted).replace(
                    "Z",
                    "+00:00",
                )
            )

        # Make naive timestamps UTC-aware if necessary.
        if shown.tzinfo is None:
            shown = shown.replace(
                tzinfo=timezone.utc
            )

        if submitted.tzinfo is None:
            submitted = submitted.replace(
                tzinfo=timezone.utc
            )

        return max(
            0.0,
            (
                submitted - shown
            ).total_seconds(),
        )

    except (
        AttributeError,
        TypeError,
        ValueError,
    ):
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