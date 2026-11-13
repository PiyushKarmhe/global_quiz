"""
Generate a question-level experimental dataset for statistical validation.

Run from the project root:
    python -m around_globe.generate_statistical_dataset

The script uses the existing question_generator and distractors modules.
It does not modify demo_questions.py or the production question-generation code.

Output:
    reports/statistical_question_dataset.csv
    reports/statistical_question_generation_failures.csv
    reports/statistical_question_dataset_summary.csv

One CSV row represents one generated question. The three distractors are
stored as option-level columns in that same row; they are NOT separate
experimental observations.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import secrets
from collections.abc import Callable

from around_globe.config import (
    MASTER_DATASET_FILENAME,
    PROCESSED_DATA_DIR,
    REPORTS_DIR,
)
from around_globe.distractors import (
    FEATURE_WEIGHTS,
    calculate_country_similarity,
    get_question_feature_exclusions,
)
from around_globe.question_generator import generate_question


# ---------------------------------------------------------------------
# EXPERIMENT CONFIGURATION
# ---------------------------------------------------------------------

DATA_PATH = PROCESSED_DATA_DIR / MASTER_DATASET_FILENAME

OUTPUT_PATH = REPORTS_DIR / "statistical_question_dataset.csv"
FAILURE_PATH = REPORTS_DIR / "statistical_question_generation_failures.csv"
SUMMARY_PATH = REPORTS_DIR / "statistical_question_dataset_summary.csv"

QUESTION_TYPES = [
    "country_to_capital",
    "capital_to_country",
    "country_to_continent",
    "continent_to_country",
    "country_to_currency",
    "country_to_languages",
    "flag_to_country",
    "country_to_borders",
    "population_ranking",
    "area_ranking",
    "gdp_ranking",
    "gdp_per_capita_ranking",
    "life_expectancy_ranking",
]

DIFFICULTIES = ["easy", "medium", "hard"]

DIFFICULTY_TARGETS = {
    "easy": 0.15,
    "medium": 0.50,
    "hard": 0.85,
}

QUESTIONS_PER_CELL = 200
BASE_SEED = 20261106

# A generated question is retained even when its observed mean similarity
# is not close to its target. This tolerance is only used to label the
# observed calibration outcome; it does not alter question generation.
SIMILARITY_CALIBRATION_TOLERANCE = 0.10

# Avoid an infinite loop if a particular question type cannot be generated.
MAX_ATTEMPTS_PER_CELL = QUESTIONS_PER_CELL * 5
MAX_CONSECUTIVE_FAILURES = 25

NUMERIC_COLUMNS = {
    "population_ranking": "population",
    "area_ranking": "area",
    "gdp_ranking": "gdp_usd",
    "gdp_per_capita_ranking": "gdp_per_capita_usd",
    "life_expectancy_ranking": "life_expectancy",
}

VALUE_COLUMNS = {
    "country_to_currency": "currency_codes",
    "country_to_languages": "languages",
}

COUNTRY_ANSWER_TYPES = {
    "capital_to_country",
    "continent_to_country",
    "flag_to_country",
    "country_to_borders",
}


# ---------------------------------------------------------------------
# GENERAL DATA HELPERS
# ---------------------------------------------------------------------

def is_missing(value: Any) -> bool:
    """Return True for None, NaN, pandas NA, or an empty string."""
    if value is None:
        return True

    if isinstance(value, str):
        return not value.strip()

    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def normalize_text(value: Any) -> str:
    if is_missing(value):
        return ""
    return str(value).strip().casefold()


def split_values(value: Any) -> set[str]:
    """Parse the semicolon-separated values used in the master dataset."""
    if is_missing(value):
        return set()

    return {
        normalize_text(part)
        for part in str(value).split(";")
        if normalize_text(part)
    }


def json_value(value: Any) -> Any:
    """Convert pandas/numpy values into JSON-serialisable Python values."""
    if value is None:
        return None

    if isinstance(value, (np.integer,)):
        return int(value)

    if isinstance(value, (np.floating,)):
        return None if not np.isfinite(value) else float(value)

    if isinstance(value, (np.bool_,)):
        return bool(value)

    if pd.isna(value):
        return None

    return value


def json_dump(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        default=str,
        allow_nan=False,
    )


def find_country_row(df: pd.DataFrame, country_name: Any):
    if is_missing(country_name):
        return None

    target = normalize_text(country_name)
    matches = df[
        df["country_name"].astype(str).str.strip().str.casefold().eq(target)
    ]
    return matches.iloc[0] if not matches.empty else None


def find_country_row_by_capital(df: pd.DataFrame, capital: Any):
    if is_missing(capital) or "capital" not in df.columns:
        return None

    target = normalize_text(capital)
    matches = df[
        df["capital"].notna()
        & df["capital"].astype(str).str.strip().str.casefold().eq(target)
    ]
    return matches.iloc[0] if not matches.empty else None


def find_country_row_by_iso3(df: pd.DataFrame, iso3: Any):
    if is_missing(iso3) or "iso3" not in df.columns:
        return None

    target = normalize_text(iso3)
    matches = df[
        df["iso3"].astype(str).str.strip().str.casefold().eq(target)
    ]
    return matches.iloc[0] if not matches.empty else None


# ---------------------------------------------------------------------
# TARGET COUNTRY RESOLUTION
# ---------------------------------------------------------------------

def extract_target_country(
    df: pd.DataFrame,
    question: dict,
    question_type: str,
):
    """
    Resolve the country that the question is about.

    This follows the resolution logic used by demo_questions.py:
    metadata first, then question-type-specific prompt interpretation,
    then flag URL, and finally the correct answer for
    continent_to_country and ranking questions.
    """
    metadata = question.get("metadata", {}) or {}

    for key in (
        "target_country",
        "source_country",
        "country_name",
        "correct_country",
    ):
        row = find_country_row(df, metadata.get(key))
        if row is not None:
            return row

    for key in ("target_iso3", "source_iso3", "iso3"):
        row = find_country_row_by_iso3(df, metadata.get(key))
        if row is not None:
            return row

    prompt = str(question.get("prompt", "")).strip()

    patterns_by_type = {
        "country_to_capital": [
            r"What is the capital of (.+?)\?",
            r"capital of (.+?)\?",
        ],
        "country_to_continent": [
            r"Which continent is (.+?) located in\?",
            r"continent is (.+?) located in\?",
            r"located in (.+?)\?",
        ],
        "capital_to_country": [
            r"has (.+?) as its capital\?",
        ],
        "country_to_borders": [
            r"border(?:s|ing)? with (.+?)\?",
            r"border(?:s|ing)? (.+?)\?",
            r"land border with (.+?)\?",
        ],
        "country_to_currency": [
            r"associated with (.+?)\?",
            r"listed for (.+?)\?",
        ],
        "country_to_languages": [
            r"associated with (.+?)\?",
            r"listed for (.+?)\?",
        ],
    }

    for pattern in patterns_by_type.get(question_type, []):
        match = re.search(pattern, prompt, flags=re.IGNORECASE)
        if not match:
            continue

        extracted_value = match.group(1).strip()

        if question_type == "capital_to_country":
            row = find_country_row_by_capital(df, extracted_value)
        else:
            row = find_country_row(df, extracted_value)

        if row is not None:
            return row

    # Flag questions may identify the target through flag_url metadata.
    flag_url = metadata.get("flag_url")
    if not is_missing(flag_url) and "flag_url" in df.columns:
        matches = df[
            df["flag_url"].astype(str).str.strip().eq(str(flag_url).strip())
        ]
        if not matches.empty:
            return matches.iloc[0]

    # For these question types, the correct answer is the target country.
    if question_type in {"continent_to_country", *NUMERIC_COLUMNS.keys()}:
        return find_country_row(df, question.get("correct_answer"))

    return None


# ---------------------------------------------------------------------
# SIMILARITY DIAGNOSTICS
# ---------------------------------------------------------------------

def categorical_similarity(value_a: Any, value_b: Any) -> float:
    a = normalize_text(value_a)
    b = normalize_text(value_b)
    if not a or not b:
        return 0.0
    return 1.0 if a == b else 0.0


def jaccard_similarity(value_a: Any, value_b: Any) -> float:
    set_a = split_values(value_a)
    set_b = split_values(value_b)

    if not set_a or not set_b:
        return 0.0

    union = set_a | set_b
    return len(set_a & set_b) / len(union) if union else 0.0


def numeric_similarity(value_a: Any, value_b: Any) -> float:
    try:
        a = float(value_a)
        b = float(value_b)
    except (TypeError, ValueError):
        return 0.0

    if not np.isfinite(a) or not np.isfinite(b) or a <= 0 or b <= 0:
        return 0.0

    return float(np.exp(-abs(np.log(a) - np.log(b))))


def border_set_similarity(row_a, row_b) -> float:
    borders_a = split_values(row_a.get("borders"))
    borders_b = split_values(row_b.get("borders"))

    if not borders_a or not borders_b:
        return 0.0

    union = borders_a | borders_b
    return len(borders_a & borders_b) / len(union) if union else 0.0


def country_similarity_breakdown(row_a, row_b) -> dict[str, float]:
    """Feature-level diagnostics matching demo_questions.py."""
    return {
        "continent": categorical_similarity(
            row_a.get("continent"), row_b.get("continent")
        ),
        "region": categorical_similarity(
            row_a.get("region"), row_b.get("region")
        ),
        "border": border_set_similarity(row_a, row_b),
        "currency": jaccard_similarity(
            row_a.get("currency_codes"), row_b.get("currency_codes")
        ),
        "language": jaccard_similarity(
            row_a.get("languages"), row_b.get("languages")
        ),
        "capital": categorical_similarity(
            row_a.get("capital"), row_b.get("capital")
        ),
        "population": numeric_similarity(
            row_a.get("population"), row_b.get("population")
        ),
        "area": numeric_similarity(
            row_a.get("area"), row_b.get("area")
        ),
        "gdp": numeric_similarity(
            row_a.get("gdp_usd"), row_b.get("gdp_usd")
        ),
        "gdp_per_capita": numeric_similarity(
            row_a.get("gdp_per_capita_usd"),
            row_b.get("gdp_per_capita_usd"),
        ),
        "life_expectancy": numeric_similarity(
            row_a.get("life_expectancy"),
            row_b.get("life_expectancy"),
        ),
    }


def weighted_similarity(
    breakdown: dict[str, float],
    excluded_features: set[str] | None = None,
) -> float:
    excluded_features = excluded_features or set()

    numerator = 0.0
    denominator = 0.0

    for feature, weight in FEATURE_WEIGHTS.items():
        if feature in excluded_features:
            continue

        numerator += weight * breakdown.get(feature, 0.0)
        denominator += weight

    return numerator / denominator if denominator else 0.0


def option_country_row(
    df: pd.DataFrame,
    option: Any,
    question_type: str,
):
    """Resolve an option to a country row when its answer is a country/capital."""
    if question_type == "country_to_capital":
        return find_country_row_by_capital(df, option)

    if question_type in COUNTRY_ANSWER_TYPES | {"continent_to_country"}:
        return find_country_row(df, option)

    return None


# ---------------------------------------------------------------------
# OPTION-LEVEL DIAGNOSTICS
# ---------------------------------------------------------------------

def base_option_record(option_number: int, option: Any, correct_answer: Any):
    return {
        f"option_{option_number}": option,
        f"option_{option_number}_is_correct": (
            normalize_text(option) == normalize_text(correct_answer)
        ),
    }


def add_country_fields(record: dict, prefix: str, row) -> None:
    """Add country attributes without dropping missing values or years."""
    if row is None:
        return

    for column, value in row.items():
        record[f"{prefix}_{column}"] = json_value(value)


def get_diagnostic_feature_exclusions(question_type: str) -> set[str]:
    """
    Return the feature exclusions used when diagnosing distractor similarity.

    The shared helper has predefined configurations for country-name
    question types. Currency, language, and border questions need an
    additional answer-feature exclusion so that the feature being tested
    does not inflate the similarity score.
    """
    additional_exclusions = {
        "country_to_currency": {"currency"},
        "country_to_languages": {"language"},
        "country_to_borders": {"border"},
    }

    if question_type in additional_exclusions:
        return get_question_feature_exclusions(
            question_type=None,
            additional_exclusions=additional_exclusions[question_type],
        )

    return get_question_feature_exclusions(question_type=question_type)


def diagnose_option(
    df: pd.DataFrame,
    question: dict,
    question_type: str,
    target_row,
    option_number: int,
    option: Any,
    correct_answer: Any,
) -> tuple[dict, float | None]:
    """
    Return wide option diagnostics and the option's similarity score.

    The returned similarity is None for categorical continent answers and
    numeric-ranking questions, where the generator's answer mechanism is not
    the country-feature similarity measure.
    """
    record = base_option_record(option_number, option, correct_answer)
    similarity = None

    # Country/capital answer options.
    option_row = option_country_row(df, option, question_type)

    if option_row is not None:
        add_country_fields(record, f"option_{option_number}_country", option_row)

        if target_row is not None:
            exclusions = get_diagnostic_feature_exclusions(question_type)

            # Use the canonical similarity implementation for country records.
            similarity = float(
                calculate_country_similarity(
                    target_row,
                    option_row,
                    exclude_features=exclusions,
                )
            )

            breakdown = country_similarity_breakdown(target_row, option_row)

            record[f"option_{option_number}_similarity"] = similarity
            record[f"option_{option_number}_feature_similarity_json"] = json_dump(
                breakdown
            )

            for feature, value in breakdown.items():
                record[
                    f"option_{option_number}_similarity_{feature}"
                ] = value

    # Currency/language options can map to multiple countries.
    elif question_type in VALUE_COLUMNS:
        value_column = VALUE_COLUMNS[question_type]
        option_value = normalize_text(option)

        matching_rows = [
            row
            for _, row in df.iterrows()
            if option_value in split_values(row.get(value_column))
        ]

        record[f"option_{option_number}_matching_country_count"] = len(
            matching_rows
        )

        matching_country_names = [
            str(row["country_name"]) for row in matching_rows
        ]
        record[f"option_{option_number}_matching_countries_json"] = json_dump(
            matching_country_names
        )

        if target_row is not None:
            exclusions = get_diagnostic_feature_exclusions(question_type)

            candidates = []
            for candidate_row in matching_rows:
                breakdown = country_similarity_breakdown(
                    target_row, candidate_row
                )
                candidate_similarity = weighted_similarity(
                    breakdown, exclusions
                )
                candidates.append(
                    (candidate_similarity, str(candidate_row["country_name"]))
                )

            candidates.sort(reverse=True)

            if candidates:
                similarity = float(candidates[0][0])
                record[
                    f"option_{option_number}_best_source_country_similarity"
                ] = similarity
                record[
                    f"option_{option_number}_closest_matching_countries_json"
                ] = json_dump([name for _, name in candidates[:5]])
            else:
                record[
                    f"option_{option_number}_best_source_country_similarity"
                ] = None

            record[f"option_{option_number}_similarity"] = similarity

    # Country -> continent: options are categorical continent labels.
    elif question_type == "country_to_continent":
        normalized_option = normalize_text(option)
        matching_count = int(
            df["continent"]
            .fillna("")
            .astype(str)
            .str.strip()
            .str.casefold()
            .eq(normalized_option)
            .sum()
        )
        record[f"option_{option_number}_countries_in_continent"] = matching_count
        record[f"option_{option_number}_matches_target_continent"] = (
            target_row is not None
            and normalized_option == normalize_text(target_row.get("continent"))
        )

    # Country -> borders: compare ISO3 codes in both directions.
    # This is a separate check (not an elif) because border options are
    # country rows and have already passed through the generic country
    # similarity diagnostic above.
    if question_type == "country_to_borders":
        if target_row is not None and option_row is not None:
            target_iso3 = normalize_text(target_row.get("iso3"))
            option_iso3 = normalize_text(option_row.get("iso3"))
            target_borders = split_values(target_row.get("borders"))
            option_borders = split_values(option_row.get("borders"))

            record[f"option_{option_number}_target_lists_option"] = (
                option_iso3 in target_borders
            )
            record[f"option_{option_number}_option_lists_target"] = (
                target_iso3 in option_borders
            )
            record[f"option_{option_number}_border_relationship_either_direction"] = (
                option_iso3 in target_borders or target_iso3 in option_borders
            )

    # Numeric ranking questions: preserve raw values and rank options.
    if question_type in NUMERIC_COLUMNS:
        metric = NUMERIC_COLUMNS[question_type]
        numeric_row = find_country_row(df, option)

        raw_value = None
        if numeric_row is not None:
            raw_value = pd.to_numeric(
                pd.Series([numeric_row.get(metric)]),
                errors="coerce",
            ).iloc[0]

        record[f"option_{option_number}_ranking_metric"] = metric
        record[f"option_{option_number}_ranking_value"] = (
            float(raw_value) if pd.notna(raw_value) else None
        )

    return record, similarity


def add_numeric_ranking_diagnostics(
    df: pd.DataFrame,
    question_type: str,
    options: list[Any],
    correct_answer: Any,
    option_records: list[dict],
) -> dict:
    """Add rank and distance-to-correct metrics for ranking questions."""
    metric = NUMERIC_COLUMNS[question_type]
    option_values = []

    for option in options:
        row = find_country_row(df, option)
        value = pd.to_numeric(
            pd.Series([row.get(metric) if row is not None else np.nan]),
            errors="coerce",
        ).iloc[0]
        option_values.append(float(value) if pd.notna(value) else np.nan)

    valid = [
        (index, value)
        for index, value in enumerate(option_values)
        if np.isfinite(value)
    ]
    ranked = sorted(valid, key=lambda item: item[1], reverse=True)
    rank_by_index = {
        option_index: rank
        for rank, (option_index, _) in enumerate(ranked, start=1)
    }

    correct_value = None
    for index, option in enumerate(options):
        if normalize_text(option) == normalize_text(correct_answer):
            value = option_values[index]
            correct_value = value if np.isfinite(value) else None
            break

    result = {
        "ranking_metric": metric,
        "ranking_direction": "descending_highest_is_correct",
        "correct_ranking_value": correct_value,
        "valid_numeric_option_count": len(valid),
    }

    for index, option in enumerate(options, start=1):
        value = option_values[index - 1]
        rank = rank_by_index.get(index - 1)

        result[f"option_{index}_rank_among_four"] = rank

        if correct_value is not None and np.isfinite(value):
            result[f"option_{index}_absolute_difference_from_correct"] = abs(
                value - correct_value
            )
            result[f"option_{index}_relative_difference_from_correct"] = (
                abs(value - correct_value) / abs(correct_value)
                if correct_value != 0
                else None
            )
            result[f"option_{index}_log_distance_from_correct"] = (
                abs(np.log(value) - np.log(correct_value))
                if value > 0 and correct_value > 0
                else None
            )
        else:
            result[f"option_{index}_absolute_difference_from_correct"] = None
            result[f"option_{index}_relative_difference_from_correct"] = None
            result[f"option_{index}_log_distance_from_correct"] = None

    return result


# ---------------------------------------------------------------------
# QUESTION-LEVEL RECORD
# ---------------------------------------------------------------------

def build_question_record(
    df: pd.DataFrame,
    question: dict,
    question_type: str,
    requested_difficulty: str,
    rng_seed: int,
    attempt_number: int,
    experiment_question_id: int,
    run_seed: int,
) -> dict:
    options = list(question.get("options", []))
    correct_answer = question.get("correct_answer")

    if len(options) != 4:
        raise ValueError(
            f"Expected exactly four options; received {len(options)}."
        )

    target_row = extract_target_country(df, question, question_type)

    record = {
        "experiment_question_id": experiment_question_id,
        "generator_question_id": question.get("question_id"),
        "rng_seed": rng_seed,
        "generation_attempt_number": attempt_number,
        "question_type": question_type,
        "requested_difficulty": requested_difficulty,
        "generated_difficulty": question.get("difficulty"),
        "difficulty_label_match": (
            normalize_text(question.get("difficulty"))
            == normalize_text(requested_difficulty)
        ),
        "difficulty_target_similarity": DIFFICULTY_TARGETS[
            requested_difficulty
        ],
        "similarity_calibration_tolerance": (
            SIMILARITY_CALIBRATION_TOLERANCE
        ),
        "prompt": question.get("prompt"),
        "correct_answer": correct_answer,
        "correct_option_number": next(
            (
                index
                for index, option in enumerate(options, start=1)
                if normalize_text(option) == normalize_text(correct_answer)
            ),
            None,
        ),
        "flag_url": (question.get("metadata", {}) or {}).get("flag_url"),
        "metadata_json": json_dump(question.get("metadata", {}) or {}),
        "target_country_resolution_status": (
            "resolved" if target_row is not None else "unresolved"
        ),
        # The generator API used by demo_questions.py does not expose its
        # internal candidate-pool size or calibration mode. Do not invent it.
        "candidate_pool_size": (
            (question.get("metadata", {}) or {}).get("candidate_pool_size")
        ),
        "candidate_pool_size_source": (
            "question_metadata"
            if (question.get("metadata", {}) or {}).get("candidate_pool_size")
            is not None
            else "not_exposed_by_generator"
        ),
        "calibration_method_exposed_by_generator": False,
        "run_seed": run_seed,
    }

    if target_row is not None:
        add_country_fields(record, "target", target_row)
        record["target_country"] = target_row.get("country_name")
        record["target_iso3"] = target_row.get("iso3")
        record["target_capital"] = target_row.get("capital")
        record["target_continent"] = target_row.get("continent")
        record["target_currency_codes"] = target_row.get("currency_codes")
        record["target_languages"] = target_row.get("languages")
        record["target_borders"] = target_row.get("borders")
    else:
        record.update({
            "target_country": None,
            "target_iso3": None,
            "target_capital": None,
            "target_continent": None,
            "target_currency_codes": None,
            "target_languages": None,
            "target_borders": None,
        })

    option_records = []
    distractor_similarities = []

    for index, option in enumerate(options, start=1):
        option_record, similarity = diagnose_option(
            df=df,
            question=question,
            question_type=question_type,
            target_row=target_row,
            option_number=index,
            option=option,
            correct_answer=correct_answer,
        )

        option_records.append(option_record)

        is_correct = (
            normalize_text(option) == normalize_text(correct_answer)
        )
        if not is_correct and similarity is not None:
            distractor_similarities.append(float(similarity))

    # Flatten the option-level records into a wide CSV row.
    for option_record in option_records:
        record.update(option_record)

    # The question, not each distractor, is the observational unit.
    if distractor_similarities:
        record["distractor_similarity_count"] = len(distractor_similarities)
        record["mean_distractor_similarity"] = float(
            np.mean(distractor_similarities)
        )
        record["median_distractor_similarity"] = float(
            np.median(distractor_similarities)
        )
        record["sd_distractor_similarity"] = (
            float(np.std(distractor_similarities, ddof=1))
            if len(distractor_similarities) > 1
            else 0.0
        )
        record["min_distractor_similarity"] = float(
            np.min(distractor_similarities)
        )
        record["max_distractor_similarity"] = float(
            np.max(distractor_similarities)
        )
        record["distractor_similarities_json"] = json_dump(
            distractor_similarities
        )

        calibration_error = abs(
            record["mean_distractor_similarity"]
            - record["difficulty_target_similarity"]
        )
        record["similarity_target_absolute_error"] = calibration_error
        record["similarity_target_achieved"] = (
            calibration_error <= SIMILARITY_CALIBRATION_TOLERANCE
        )
        record["similarity_calibration_status"] = (
            "achieved"
            if record["similarity_target_achieved"]
            else "not_achieved"
        )
    else:
        # Not applicable to categorical-continent and ranking question types.
        record.update({
            "distractor_similarity_count": 0,
            "mean_distractor_similarity": None,
            "median_distractor_similarity": None,
            "sd_distractor_similarity": None,
            "min_distractor_similarity": None,
            "max_distractor_similarity": None,
            "distractor_similarities_json": "[]",
            "similarity_target_absolute_error": None,
            "similarity_target_achieved": None,
            "similarity_calibration_status": "not_applicable",
        })

    if question_type in NUMERIC_COLUMNS:
        record.update(
            add_numeric_ranking_diagnostics(
                df=df,
                question_type=question_type,
                options=options,
                correct_answer=correct_answer,
                option_records=option_records,
            )
        )

    # For country_to_continent, there is no country-feature similarity.
    if question_type == "country_to_continent":
        record["similarity_measure_note"] = (
            "Categorical continent options; country-feature similarity "
            "is not applicable."
        )
    elif question_type in NUMERIC_COLUMNS:
        record["similarity_measure_note"] = (
            "Numeric ranking question; ranking-distance diagnostics are "
            "recorded separately from country-feature similarity."
        )
    else:
        record["similarity_measure_note"] = (
            "Mean similarity is calculated across the three incorrect "
            "options only."
        )

    return record


# ---------------------------------------------------------------------
# GENERATION AND SUMMARY
# ---------------------------------------------------------------------

def add_repeated_target_information(dataset: pd.DataFrame) -> pd.DataFrame:
    """Add repetition counts so later analysis can account for clustering."""
    if dataset.empty or "target_country" not in dataset.columns:
        return dataset

    dataset["target_country_occurrences_overall"] = (
        dataset.groupby("target_country", dropna=False)["target_country"]
        .transform("size")
    )

    dataset["target_country_occurrences_in_cell"] = (
        dataset.groupby(
            ["question_type", "requested_difficulty", "target_country"],
            dropna=False,
        )["target_country"]
        .transform("size")
    )

    return dataset


def build_generation_summary(dataset: pd.DataFrame) -> pd.DataFrame:
    if dataset.empty:
        return pd.DataFrame()

    summary = (
        dataset.groupby(
            ["question_type", "requested_difficulty"],
            dropna=False,
        )
        .agg(
            generated_questions=("experiment_question_id", "count"),
            unique_target_countries=("target_country", "nunique"),
            difficulty_label_match_rate=("difficulty_label_match", "mean"),
            mean_distractor_similarity=("mean_distractor_similarity", "mean"),
            sd_distractor_similarity=("mean_distractor_similarity", "std"),
            similarity_target_achievement_rate=("similarity_target_achieved", "mean"),
            unresolved_target_count=(
                "target_country_resolution_status",
                lambda values: int((values != "resolved").sum()),
            ),
        )
        .reset_index()
    )

    return summary


def generate_dataset(
        base_seed: int | None = BASE_SEED,
        log_callback: Callable[[str], None] | None = None,
        progress_callback: Callable[[int, int], None] | None = None,
    ) -> dict:
    
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    run_seed = (
        secrets.randbits(32)
        if base_seed is None
        else int(base_seed)
    )

    total_expected = (
        len(QUESTION_TYPES)
        * len(DIFFICULTIES)
        * QUESTIONS_PER_CELL
    )

    def log(message: str) -> None:
        """Print a message and forward it to the UI, if provided."""
        print(message)

        if log_callback is not None:
            log_callback(message)

    def update_progress() -> None:
        """Send the current successful-question count to the UI."""
        if progress_callback is not None:
            progress_callback(len(records), total_expected)

    log("=" * 72)
    log("STATISTICAL QUESTION DATASET GENERATION")
    log("=" * 72)
    log(f"Run seed: {run_seed}")
    log(
        "Generation mode: "
        f"{'Random' if base_seed is None else 'Reproducible'}"
    )
    log(f"Master dataset: {DATA_PATH}")
    log(f"Question types: {len(QUESTION_TYPES)}")
    log(f"Difficulty levels: {len(DIFFICULTIES)}")
    log(f"Questions per type/difficulty: {QUESTIONS_PER_CELL}")
    log(f"Expected successful questions: {total_expected:,}")

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Master dataset not found: {DATA_PATH}"
        )

    df = pd.read_csv(DATA_PATH)

    required_columns = {
        "country_name",
        "iso3",
        "continent",
        "capital",
        "currency_codes",
        "languages",
        "borders",
    }

    missing = sorted(required_columns - set(df.columns))

    if missing:
        raise ValueError(
            "Master dataset is missing required columns: "
            + ", ".join(missing)
        )

    print("=" * 72)
    print("AROUND THE GLOBE QUIZ")
    print("STATISTICAL QUESTION DATASET GENERATION")
    print("=" * 72)
    print(f"Master dataset: {DATA_PATH}")
    print(f"Question types: {len(QUESTION_TYPES)}")
    print(f"Difficulty levels: {len(DIFFICULTIES)}")
    print(f"Questions per type/difficulty: {QUESTIONS_PER_CELL}")
    print(
        "Target successful questions: "
        f"{len(QUESTION_TYPES) * len(DIFFICULTIES) * QUESTIONS_PER_CELL:,}"
    )
    print(f"Base random seed: {BASE_SEED}")
    print()

    records: list[dict] = []
    failures: list[dict] = []

    experiment_question_id = 1
    generation_cell_counts = Counter()
    global_attempt_counter = 0

    update_progress()

    for question_type in QUESTION_TYPES:
        for difficulty_index, difficulty in enumerate(DIFFICULTIES):
            cell_key = (question_type, difficulty)
            successful_in_cell = 0
            attempts_in_cell = 0
            consecutive_failures = 0

            print(
                f"[{question_type} | {difficulty}] "
                f"Generating {QUESTIONS_PER_CELL} questions..."
            )

            log(
                f"[{question_type} | {difficulty}] "
                f"Generating {QUESTIONS_PER_CELL} questions..."
            )

            while (
                successful_in_cell < QUESTIONS_PER_CELL
                and attempts_in_cell < MAX_ATTEMPTS_PER_CELL
                and consecutive_failures < MAX_CONSECUTIVE_FAILURES
            ):
                attempts_in_cell += 1
                global_attempt_counter += 1

                rng_seed = (
                    run_seed
                    + global_attempt_counter * 1009
                    + difficulty_index * 37
                )

                rng = np.random.default_rng(rng_seed)

                stage = "generate_question"

                try:
                    question = generate_question(
                        df=df,
                        difficulty=difficulty,
                        question_type=question_type,
                        rng=rng,
                        question_id=experiment_question_id,
                    )

                    stage = "build_question_record"

                    row = build_question_record(
                        df=df,
                        question=question,
                        question_type=question_type,
                        requested_difficulty=difficulty,
                        rng_seed=rng_seed,
                        attempt_number=attempts_in_cell,
                        experiment_question_id=experiment_question_id,
                        run_seed=run_seed,
                    )

                    records.append(row)
                    successful_in_cell += 1
                    generation_cell_counts[cell_key] += 1
                    experiment_question_id += 1
                    consecutive_failures = 0

                    # Update the progress bar every 10 successful questions.
                    if len(records) % 10 == 0 or len(records) == total_expected:
                        update_progress()

                except Exception as error:
                    failures.append({
                        "question_type": question_type,
                        "requested_difficulty": difficulty,
                        "attempt_number": attempts_in_cell,
                        "rng_seed": rng_seed,
                        "failure_stage": stage,
                        "error_type": type(error).__name__,
                        "error_message": str(error),
                    })

                    log(
                        f"  Generation failure | "
                        f"{question_type} | {difficulty} | "
                        f"Attempt {attempts_in_cell}: "
                        f"{type(error).__name__}: {error}"
                    )

                    consecutive_failures += 1

            print(
                f"    Generated {successful_in_cell}/{QUESTIONS_PER_CELL} "
                f"after {attempts_in_cell} attempts."
            )

            log(
                f"    Generated {successful_in_cell}/{QUESTIONS_PER_CELL} "
                f"after {attempts_in_cell} attempts."
            )

            update_progress()

            if progress_callback is not None:
                progress_callback(
                    len(records),
                    total_expected,
                )

    dataset = pd.DataFrame(records)
    dataset = add_repeated_target_information(dataset)

    # A stable order makes the CSV easier to inspect and compare across runs.
    if not dataset.empty:
        dataset = dataset.sort_values(
            ["question_type", "requested_difficulty", "experiment_question_id"]
        ).reset_index(drop=True)

    summary = build_generation_summary(dataset)
    failures_df = pd.DataFrame(failures)

    dataset.to_csv(OUTPUT_PATH, index=False, encoding="utf-8")
    summary.to_csv(SUMMARY_PATH, index=False, encoding="utf-8")
    failures_df.to_csv(FAILURE_PATH, index=False, encoding="utf-8")

    expected_total = (
        len(QUESTION_TYPES) * len(DIFFICULTIES) * QUESTIONS_PER_CELL
    )
    actual_total = len(dataset)
    complete = actual_total == expected_total

    print()
    print("=" * 72)
    print("GENERATION FINISHED")
    print("=" * 72)
    print(f"Successful questions: {actual_total:,}/{expected_total:,}")
    print(f"Failed attempts: {len(failures_df):,}")
    print(f"Complete dataset: {complete}")
    print()
    print("Generated count by question type and difficulty:")

    log("")
    log("=" * 72)
    log("GENERATION FINISHED")
    log("=" * 72)
    log(f"Run seed: {run_seed}")
    log(f"Successful questions: {actual_total:,}/{total_expected:,}")
    log(f"Failed attempts: {len(failures_df):,}")
    log(f"Complete dataset: {complete}")

    log("")
    log("Generated count by question type and difficulty:")

    if not summary.empty:
        print(
            summary[
                [
                    "question_type",
                    "requested_difficulty",
                    "generated_questions",
                    "unique_target_countries",
                    "mean_distractor_similarity",
                    "similarity_target_achievement_rate",
                ]
            ].to_string(index=False)
        )

    print()
    print("Files written:")
    print(f"  Dataset: {OUTPUT_PATH}")
    print(f"  Summary: {SUMMARY_PATH}")
    print(f"  Failures: {FAILURE_PATH}")

    log("")
    log("Files written:")
    log(f"  Dataset: {OUTPUT_PATH}")
    log(f"  Summary: {SUMMARY_PATH}")
    log(f"  Failures: {FAILURE_PATH}")

    if not complete:
        print()
        print(
            "WARNING: The dataset is incomplete. Check the failures CSV "
            "before using it for inferential statistical tests."
        )

        log("")
        log(
            "WARNING: The dataset is incomplete. Check the failures CSV "
            "before using it for inferential statistical tests."
        )
    
    return {
        "run_seed": run_seed,
        "generation_mode": (
            "random" if base_seed is None else "reproducible"
        ),
        "generated_questions": actual_total,
        "expected_questions": total_expected,
        "failed_attempts": len(failures_df),
        "complete": complete,
    }


if __name__ == "__main__":
    generate_dataset(base_seed=20261106)
