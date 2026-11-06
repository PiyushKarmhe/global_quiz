"""
Around the Globe Quiz
=====================

Diagnostic/demo script for the question-generation system.

This script generates EASY, MEDIUM, and HARD versions of every
supported question type, records detailed diagnostics, writes TXT/CSV/HTML
reports, and runs a small end-to-end QuizSession test.

Important diagnostic rules:
- country_to_capital options are CAPITALS, so each option is resolved
  back to its country before similarity is calculated.
- capital_to_country options are COUNTRY NAMES, while the target country
  is resolved from the capital in the prompt.
- country_to_continent options are CONTINENTS, so they are diagnosed as
  categorical answer values rather than looked up as country names.
- continent_to_country uses the correct country as the diagnostic target,
  because the prompt continent alone does not identify one country.
- country_to_borders compares ISO3 codes because the dataset's `borders`
  field stores ISO3 neighbour codes.

Outputs:
    reports/question_generation_analysis.txt
    reports/question_generation_summary.csv
    reports/question_generation_report.html
"""

import html
import json
import re
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd

from around_globe.question_generator import (
    generate_question,
    generate_questions,
)
from around_globe.quiz_engine import QuizSession

from around_globe.config import (
    REPORTS_DIR,
    TEXT_REPORT_PATH,
    CSV_REPORT_PATH,
    HTML_REPORT_PATH,
    PROCESSED_DATA_DIR,
    MASTER_DATASET_FILENAME
)

from around_globe.distractors import (
    calculate_country_similarity, 
    get_question_feature_exclusions
)

# ============================================================
# CONFIGURATION
# ============================================================

DATA_PATH = PROCESSED_DATA_DIR / MASTER_DATASET_FILENAME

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
BASE_SEED = 42

FEATURE_WEIGHTS = {
    "continent": 0.13,
    "region": 0.13,
    "border": 0.17,
    "currency": 0.09,
    "language": 0.09,
    "capital": 0.08,
    "population": 0.07,
    "area": 0.07,
    "gdp": 0.07,
    "gdp_per_capita": 0.06,
    "life_expectancy": 0.04,
}

DIFFICULTY_TARGETS = {
    "easy": 0.15,
    "medium": 0.50,
    "hard": 0.85,
}


df = pd.read_csv(DATA_PATH)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# BASIC DATA HELPERS
# ============================================================

def is_missing(value):
    """Return True when a value is missing or empty."""
    if value is None:
        return True
    if isinstance(value, float) and np.isnan(value):
        return True
    try:
        if pd.isna(value):
            return True
    except (TypeError, ValueError):
        pass
    return isinstance(value, str) and not value.strip()


def normalize_text(value):
    """Normalize text for comparisons."""
    if is_missing(value):
        return ""
    return str(value).strip().casefold()


def split_values(value):
    """Convert a semicolon-separated value into a normalized set."""
    if is_missing(value):
        return set()
    return {
        normalize_text(item)
        for item in str(value).split(";")
        if normalize_text(item)
    }


def find_country_row(country_name):
    """Find a country row by country_name."""
    if is_missing(country_name):
        return None
    target = normalize_text(country_name)
    matches = df[
        df["country_name"].astype(str).str.strip().str.casefold() == target
    ]
    return matches.iloc[0] if not matches.empty else None


def find_country_row_by_capital(capital):
    """Find a country row by capital name."""
    if is_missing(capital) or "capital" not in df.columns:
        return None
    target = normalize_text(capital)
    valid = df["capital"].notna()
    matches = df.loc[
        valid
        & df["capital"].astype(str).str.strip().str.casefold().eq(target)
    ]
    return matches.iloc[0] if not matches.empty else None


def find_country_row_by_iso3(iso3):
    """Find a country row by ISO3 code."""
    if is_missing(iso3) or "iso3" not in df.columns:
        return None
    target = normalize_text(iso3)
    matches = df[
        df["iso3"].astype(str).str.strip().str.casefold() == target
    ]
    return matches.iloc[0] if not matches.empty else None


# ============================================================
# QUESTION-TYPE HELPERS
# ============================================================

def get_answer_column(question_type):
    mapping = {
        "country_to_capital": "capital",
        "capital_to_country": "country_name",
        "country_to_continent": "continent",
        "continent_to_country": "country_name",
        "country_to_currency": "currency_codes",
        "country_to_languages": "languages",
        "flag_to_country": "country_name",
        "country_to_borders": "country_name",
        "population_ranking": "population",
        "area_ranking": "area",
        "gdp_ranking": "gdp_usd",
        "gdp_per_capita_ranking": "gdp_per_capita_usd",
        "life_expectancy_ranking": "life_expectancy",
    }
    return mapping.get(question_type)


def get_numeric_column(question_type):
    mapping = {
        "population_ranking": "population",
        "area_ranking": "area",
        "gdp_ranking": "gdp_usd",
        "gdp_per_capita_ranking": "gdp_per_capita_usd",
        "life_expectancy_ranking": "life_expectancy",
    }
    return mapping.get(question_type)


def is_numeric_question(question_type):
    return question_type in {
        "population_ranking",
        "area_ranking",
        "gdp_ranking",
        "gdp_per_capita_ranking",
        "life_expectancy_ranking",
    }


def is_value_question(question_type):
    return question_type in {
        "country_to_currency",
        "country_to_languages",
    }


# ============================================================
# TARGET COUNTRY RESOLUTION
# ============================================================

def extract_target_country_from_prompt(question, question_type=None):
    """
    Resolve the actual country row used to construct a question.

    Resolution order:
    1. Explicit country metadata.
    2. Question-type-specific prompt interpretation.
    3. Flag URL metadata.
    4. For continent_to_country, the correct answer is the target country.
    """
    metadata = question.get("metadata", {}) or {}

    # --------------------------------------------------------
    # 1. Explicit country metadata
    # --------------------------------------------------------
    for key in (
        "target_country",
        "source_country",
        "country_name",
        "correct_country",
    ):
        value = metadata.get(key)

        if not is_missing(value):
            row = find_country_row(value)

            if row is not None:
                return row

    # --------------------------------------------------------
    # 2. ISO3 metadata
    # --------------------------------------------------------
    for key in (
        "target_iso3",
        "source_iso3",
        "iso3",
    ):
        value = metadata.get(key)

        if not is_missing(value):
            row = find_country_row_by_iso3(value)

            if row is not None:
                return row

    # --------------------------------------------------------
    # 3. continent_to_country
    # --------------------------------------------------------
    #
    # The prompt contains only the continent, which is not
    # enough to identify one country. The correct answer,
    # however, is the country selected by the generator.
    #
    if question_type == "continent_to_country":
        row = find_country_row(
            question.get("correct_answer")
        )

        if row is not None:
            return row

    prompt = str(
        question.get("prompt", "")
    ).strip()

    # --------------------------------------------------------
    # 4. Country -> Capital
    # --------------------------------------------------------
    if question_type == "country_to_capital":

        patterns = [
            # Example:
            # "What is the capital of Botswana?"
            r"What is the capital of (.+?)\?",

            # More general fallback.
            r"capital of (.+?)\?",
        ]

        for pattern in patterns:
            match = re.search(
                pattern,
                prompt,
                flags=re.IGNORECASE,
            )

            if match:
                country_name = match.group(1).strip()

                row = find_country_row(
                    country_name
                )

                if row is not None:
                    return row

    # --------------------------------------------------------
    # 5. Country -> Continent
    # --------------------------------------------------------
    elif question_type == "country_to_continent":

        patterns = [
            # Exact generator format:
            #
            # "Which continent is Botswana located in?"
            r"Which continent is (.+?) located in\?",

            # General fallback:
            r"continent is (.+?) located in\?",

            # Additional fallback:
            r"located in (.+?)\?",
        ]

        for pattern in patterns:
            match = re.search(
                pattern,
                prompt,
                flags=re.IGNORECASE,
            )

            if match:
                country_name = (
                    match.group(1).strip()
                )

                row = find_country_row(
                    country_name
                )

                if row is not None:
                    return row

    # --------------------------------------------------------
    # 6. Capital -> Country
    # --------------------------------------------------------
    elif question_type == "capital_to_country":

        match = re.search(
            r"has (.+?) as its capital\?",
            prompt,
            flags=re.IGNORECASE,
        )

        if match:
            capital = match.group(1).strip()

            row = find_country_row_by_capital(
                capital
            )

            if row is not None:
                return row

    # --------------------------------------------------------
    # 7. Country -> Borders
    # --------------------------------------------------------
    elif question_type == "country_to_borders":

        for pattern in (
            r"border(?:s|ing)? with (.+?)\?",
            r"border(?:s|ing)? (.+?)\?",
            r"land border with (.+?)\?",
        ):
            match = re.search(
                pattern,
                prompt,
                flags=re.IGNORECASE,
            )

            if match:
                country_name = (
                    match.group(1).strip()
                )

                row = find_country_row(
                    country_name
                )

                if row is not None:
                    return row

    # --------------------------------------------------------
    # 8. Country -> Currency / Languages
    # --------------------------------------------------------
    if question_type in {
        "country_to_currency",
        "country_to_languages",
    }:

        for pattern in (
            r"associated with (.+?)\?",
            r"listed for (.+?)\?",
        ):
            match = re.search(
                pattern,
                prompt,
                flags=re.IGNORECASE,
            )

            if match:
                country_name = (
                    match.group(1).strip()
                )

                row = find_country_row(
                    country_name
                )

                if row is not None:
                    return row

    # --------------------------------------------------------
    # 9. Flag -> Country fallback
    # --------------------------------------------------------
    flag_url = metadata.get("flag_url")

    if (
        not is_missing(flag_url)
        and "flag_url" in df.columns
    ):
        matches = df[
            df["flag_url"]
            .astype(str)
            .str.strip()
            .eq(str(flag_url).strip())
        ]

        if not matches.empty:
            return matches.iloc[0]

    return None

# ============================================================
# SIMILARITY FUNCTIONS
# ============================================================

def categorical_similarity(value_a, value_b):
    a = normalize_text(value_a)
    b = normalize_text(value_b)
    if not a or not b:
        return 0.0
    return 1.0 if a == b else 0.0


def jaccard_similarity(value_a, value_b):
    set_a = split_values(value_a)
    set_b = split_values(value_b)
    if not set_a or not set_b:
        return 0.0
    union = set_a | set_b
    return len(set_a & set_b) / len(union) if union else 0.0


def numeric_similarity(value_a, value_b):
    try:
        a = float(value_a)
        b = float(value_b)
    except (TypeError, ValueError):
        return 0.0
    if not np.isfinite(a) or not np.isfinite(b) or a <= 0 or b <= 0:
        return 0.0
    distance = abs(np.log(a) - np.log(b))
    return float(np.exp(-distance))


def border_similarity(row_a, row_b):
    """Compare border sets. Dataset border values are ISO3 codes."""
    borders_a = split_values(row_a.get("borders"))
    borders_b = split_values(row_b.get("borders"))
    if not borders_a or not borders_b:
        return 0.0
    union = borders_a | borders_b
    return len(borders_a & borders_b) / len(union) if union else 0.0


def country_similarity_breakdown(row_a, row_b):
    result = {
        "continent": categorical_similarity(row_a.get("continent"), row_b.get("continent")),
        "region": categorical_similarity(row_a.get("region"), row_b.get("region")),
        "border": border_similarity(row_a, row_b),
        "currency": jaccard_similarity(row_a.get("currency_codes"), row_b.get("currency_codes")),
        "language": jaccard_similarity(row_a.get("languages"), row_b.get("languages")),
        "capital": categorical_similarity(row_a.get("capital"), row_b.get("capital")),
        "population": numeric_similarity(row_a.get("population"), row_b.get("population")),
        "area": numeric_similarity(row_a.get("area"), row_b.get("area")),
        "gdp": numeric_similarity(row_a.get("gdp_usd"), row_b.get("gdp_usd")),
        "gdp_per_capita": numeric_similarity(
            row_a.get("gdp_per_capita_usd"), row_b.get("gdp_per_capita_usd")
        ),
        "life_expectancy": numeric_similarity(
            row_a.get("life_expectancy"), row_b.get("life_expectancy")
        ),
    }
    return result


def weighted_similarity(breakdown, excluded_features=None):
    excluded_features = excluded_features or set()
    numerator = 0.0
    denominator = 0.0
    for feature, weight in FEATURE_WEIGHTS.items():
        if feature in excluded_features:
            continue
        numerator += weight * breakdown.get(feature, 0.0)
        denominator += weight
    return numerator / denominator if denominator else 0.0


# ============================================================
# QUESTION-SPECIFIC EXCLUSIONS
# ============================================================

def get_excluded_features(question_type):
    return {
        "country_to_capital": {"capital"},
        "capital_to_country": {"capital"},
        "flag_to_country": set(),
        "continent_to_country": {"continent"},
    }.get(question_type, set())


# ============================================================
# ELIGIBILITY DIAGNOSTIC
# ============================================================

def print_continent_to_country_eligibility_diagnostic():
    """
    Explain why continent_to_country can be rejected.

    The data itself satisfies the configured minimums in the current
    master CSV. If generation still reports 'not eligible', the next
    filtering layer is the question_generator's SUPPORTED_QUESTION_TYPES
    set. This diagnostic makes that distinction explicit without hiding
    the underlying generator issue.
    """
    question_type = "continent_to_country"

    print("\n  CONTINENT_TO_COUNTRY ELIGIBILITY DIAGNOSTIC")
    print("  " + "-" * 61)

    required_columns = ["continent", "country_name"]
    missing_columns = [column for column in required_columns if column not in df.columns]

    print(f"  Required columns: {', '.join(required_columns)}")
    print(f"  Missing columns: {', '.join(missing_columns) if missing_columns else 'none'}")

    if missing_columns:
        print("  Data-level eligibility: FAILED")
        return

    valid_data = df[required_columns].dropna()
    unique_continents = valid_data["continent"].astype(str).str.strip().str.casefold().nunique()
    unique_countries = valid_data["country_name"].astype(str).str.strip().str.casefold().nunique()

    print(f"  Valid rows: {len(valid_data)}")
    print(f"  Unique prompt values (continents): {unique_continents}")
    print(f"  Unique answer values (countries): {unique_countries}")
    print("  Configured minimum valid rows: 4")
    print("  Configured minimum unique answers: 4")

    data_passes = len(valid_data) >= 4 and unique_continents >= 2 and unique_countries >= 4
    print(f"  Data-level eligibility: {'PASSED' if data_passes else 'FAILED'}")

    # Keep this diagnostic independent of the generator implementation.
    # The current question_generator.py versions used in this project have
    # a second allow-list named SUPPORTED_QUESTION_TYPES.
    try:
        import around_globe.question_generator as qg
        supported = getattr(qg, "SUPPORTED_QUESTION_TYPES", None)
        if supported is not None:
            print(
                "  question_generator.SUPPORTED_QUESTION_TYPES: "
                f"{'PRESENT' if question_type in supported else 'MISSING'}"
            )
            if question_type not in supported:
                print(
                    "  ROOT CAUSE: continent_to_country is missing from "
                    "SUPPORTED_QUESTION_TYPES."
                )
                print(
                    "  Required generator fix: add 'continent_to_country' "
                    "to that set."
                )
    except Exception as error:
        print(f"  Could not inspect question_generator allow-list: {error}")


# ============================================================
# COUNTRY OPTION DIAGNOSTICS
# ============================================================

def print_country_option_diagnostics(question, question_type, target_row):
    if target_row is None:
        print("\n  Diagnostic target country: unavailable")
        return

    target_name = target_row["country_name"]
    print(f"\n  Target country: {target_name}")
    print(
        "  Target data:"
        f" continent={target_row.get('continent')},"
        f" region={target_row.get('region')},"
        f" population={target_row.get('population')},"
        f" area={target_row.get('area')},"
        f" GDP={target_row.get('gdp_usd')},"
        f" GDP/capita={target_row.get('gdp_per_capita_usd')},"
        f" life_expectancy={target_row.get('life_expectancy')}"
    )

    print("\n  OPTION DIAGNOSTICS")
    print("  " + "-" * 61)
    exclusions = get_excluded_features(question_type)

    for index, option in enumerate(question["options"], start=1):
        option_row = find_country_row(option)
        if option_row is None:
            print(f"  {index}. {option} -> country data not found")
            continue

        exclusions = get_question_feature_exclusions(
            question_type=question_type
        )

        similarity = calculate_country_similarity(
            target_row,
            option_row,
            exclude_features=exclusions,
        )

        breakdown = country_similarity_breakdown(
            target_row,
            option_row,
        )

        print(f"  {index}. {option}")
        print(f"     similarity={similarity:.3f}")
        print(
            f"     iso3={option_row.get('iso3')}, "
            f"continent={option_row.get('continent')}, "
            f"region={option_row.get('region')}"
        )
        print(
            f"     population={option_row.get('population')}, "
            f"area={option_row.get('area')}"
        )
        print(
            f"     GDP={option_row.get('gdp_usd')}, "
            f"GDP/capita={option_row.get('gdp_per_capita_usd')}"
        )
        print(
            f"     currency={option_row.get('currency_codes')}, "
            f"languages={option_row.get('languages')}"
        )
        print(
            "     feature similarity: "
            + ", ".join(
                f"{feature}={value:.2f}" for feature, value in breakdown.items()
            )
        )

    print(
        "\n  Expected difficulty target: "
        f"{DIFFICULTY_TARGETS[question['difficulty']]:.2f}"
    )


# ============================================================
# CAPITAL OPTION DIAGNOSTICS
# ============================================================

def print_capital_option_diagnostics(question, target_row):
    """Diagnose capital answers by resolving each capital to its country."""

    if target_row is None:
        print("\n  Diagnostic target country: unavailable")
        return

    print(f"\n  Target country: {target_row['country_name']}")
    print(f"  Target capital: {target_row.get('capital')}")
    print("\n  OPTION DIAGNOSTICS")
    print("  " + "-" * 61)

    exclusions = get_question_feature_exclusions(
        question_type="country_to_capital"
    )

    for index, option in enumerate(
        question["options"],
        start=1,
    ):
        option_row = find_country_row_by_capital(option)

        if option_row is None:
            print(
                f"  {index}. {option} -> "
                "capital not found in dataset"
            )
            continue

        # Canonical overall similarity.
        #
        # This is intentionally NOT calculated manually
        # from the feature breakdown because the canonical
        # function contains the same-country ISO3 identity rule.
        similarity = calculate_country_similarity(
            target_row,
            option_row,
            exclude_features=exclusions,
        )

        # Feature-level values are still displayed separately
        # for diagnostic purposes.
        breakdown = country_similarity_breakdown(
            target_row,
            option_row,
        )

        print(f"  {index}. {option}")
        print(
            f"     resolves to country="
            f"{option_row['country_name']}"
        )
        print(
            f"     iso3={option_row.get('iso3')}"
        )
        print(
            f"     similarity={similarity:.3f}"
        )

        print(
            "     feature similarity: "
            + ", ".join(
                f"{feature}={value:.2f}"
                for feature, value in breakdown.items()
                if value is not None
            )
        )

    print(
        "\n  Expected difficulty target: "
        f"{DIFFICULTY_TARGETS[question['difficulty']]:.2f}"
    )

# ============================================================
# CONTINENT OPTION DIAGNOSTICS
# ============================================================

def print_continent_option_diagnostics(
    question,
    target_row,
):
    """
    Diagnose country_to_continent answers.

    The answer options are categorical continent values,
    not country names. Therefore country-level similarity
    is intentionally not calculated.
    """

    if target_row is None:
        print(
            "\n  Diagnostic target country: unavailable"
        )
        return

    target_country = str(
        target_row["country_name"]
    ).strip()

    target_continent = str(
        target_row.get("continent", "")
    ).strip()

    normalized_target_continent = (
        normalize_text(target_continent)
    )

    print(
        f"\n  Target country: {target_country}"
    )

    print(
        f"  Target continent: {target_continent}"
    )

    print("\n  OPTION DIAGNOSTICS")
    print("  " + "-" * 61)

    for index, option in enumerate(
        question["options"],
        start=1,
    ):
        normalized_option = normalize_text(
            option
        )

        matching_count = (
            df["continent"]
            .fillna("")
            .astype(str)
            .str.strip()
            .str.casefold()
            .eq(normalized_option)
            .sum()
        )

        matches_target = (
            normalized_option
            == normalized_target_continent
        )

        marker = (
            " <-- CORRECT"
            if matches_target
            else ""
        )

        print(
            f"  {index}. {option}{marker}"
        )

        print(
            f"     matches target continent="
            f"{matches_target}"
        )

        print(
            f"     countries in this continent="
            f"{matching_count}"
        )

    print(
        "\n  Diagnostic note: continent options are "
        "categorical answer values, not country records."
    )

    print(
        "  Country-feature similarity is therefore "
        "not calculated for this question type."
    )

    print(
        "\n  Expected difficulty target: "
        f"{DIFFICULTY_TARGETS[question['difficulty']]:.2f}"
    )

# ============================================================
# NUMERIC QUESTION DIAGNOSTICS
# ============================================================

def print_numeric_option_diagnostics(question, question_type):
    column = get_numeric_column(question_type)
    if column is None:
        return

    print(f"\n  Ranking metric: {column}")
    values = []

    for option in question["options"]:
        row = find_country_row(option)
        if row is None:
            continue
        try:
            numeric_value = float(row.get(column))
        except (TypeError, ValueError):
            numeric_value = np.nan
        values.append((option, numeric_value))

    valid_values = [item for item in values if np.isfinite(item[1])]
    valid_values.sort(key=lambda item: item[1], reverse=True)
    rank_lookup = {
        option: rank for rank, (option, _) in enumerate(valid_values, start=1)
    }

    print("\n  OPTION VALUES")
    print("  " + "-" * 61)

    for index, option in enumerate(question["options"], start=1):
        row = find_country_row(option)
        if row is None:
            print(f"  {index}. {option} -> country data not found")
            continue
        print(
            f"  {index}. {option}"
            f" -> {row.get(column)}"
            f" | rank={rank_lookup.get(option, 'N/A')}"
        )

    print(
        "\n  Decision rule: the option with the highest valid numeric value "
        "is the correct answer."
    )


# ============================================================
# VALUE QUESTION DIAGNOSTICS
# ============================================================

def print_value_option_diagnostics(question, question_type, target_row):
    if target_row is None:
        print("\n  Diagnostic target country: unavailable")
        return

    column = "currency_codes" if question_type == "country_to_currency" else "languages"
    print(f"\n  Target country: {target_row['country_name']}")
    print(f"  Target {column}: {target_row.get(column)}")
    print("\n  OPTION DIAGNOSTICS")
    print("  " + "-" * 61)

    for index, option in enumerate(question["options"], start=1):
        normalized_option = normalize_text(option)
        matching_rows = [
            row
            for _, row in df.iterrows()
            if normalized_option in split_values(row.get(column))
        ]

        similarities = []
        for row in matching_rows:
            breakdown = country_similarity_breakdown(target_row, row)
            similarity = weighted_similarity(
                breakdown,
                get_excluded_features(question_type),
            )
            similarities.append((similarity, row["country_name"]))

        similarities.sort(reverse=True)
        best_similarity = similarities[0][0] if similarities else 0.0
        matching_country_names = [name for _, name in similarities[:5]]

        print(f"  {index}. {option}")
        print(f"     matching countries={len(matching_rows)}")
        print(f"     best source-country similarity={best_similarity:.3f}")
        print(
            "     closest matching countries="
            + (", ".join(matching_country_names) if matching_country_names else "none")
        )


# ============================================================
# BORDER QUESTION DIAGNOSTICS
# ============================================================

def print_border_option_diagnostics(question, target_row):
    """Inspect borders using ISO3-to-ISO3 comparisons."""
    if target_row is None:
        print("\n  Diagnostic target country: unavailable")
        return

    target_name = target_row["country_name"]
    target_iso3 = normalize_text(target_row.get("iso3"))
    target_borders = split_values(target_row.get("borders"))

    print(f"\n  Target country: {target_name}")
    print(f"  Target ISO3: {target_row.get('iso3')}")
    print(f"  Target borders (ISO3): {target_row.get('borders')}")
    print("\n  BORDER OPTION DIAGNOSTICS")
    print("  " + "-" * 61)

    for index, option in enumerate(question["options"], start=1):
        option_row = find_country_row(option)
        if option_row is None:
            print(f"  {index}. {option} -> country data not found")
            continue

        option_iso3 = normalize_text(option_row.get("iso3"))
        option_borders = split_values(option_row.get("borders"))

        target_lists_option = option_iso3 in target_borders
        option_lists_target = target_iso3 in option_borders

        print(f"  {index}. {option}")
        print(f"     option ISO3={option_row.get('iso3')}")
        print(
            f"     {target_name} lists {option} ({option_iso3}): "
            f"{target_lists_option}"
        )
        print(
            f"     {option} lists {target_name} ({target_iso3}): "
            f"{option_lists_target}"
        )
        print(f"     {option} borders (ISO3)={option_row.get('borders')}")


# ============================================================
# GENERAL QUESTION DIAGNOSTICS
# ============================================================

def print_question_diagnostics(question, question_type):
    print("\n  DECISION / DATA DIAGNOSTICS")
    print("  " + "=" * 61)

    if question_type == "continent_to_country":
        # This diagnostic is useful even when generation currently fails.
        print_continent_to_country_eligibility_diagnostic()

    if is_numeric_question(question_type):
        print_numeric_option_diagnostics(question, question_type)
        return

    target_row = extract_target_country_from_prompt(question, question_type)

    if question_type == "country_to_borders":
        print_border_option_diagnostics(question, target_row)
        return

    if question_type == "country_to_capital":
        print_capital_option_diagnostics(question, target_row)
        return

    if question_type == "country_to_continent":
        print_continent_option_diagnostics(question, target_row)
        return

    if is_value_question(question_type):
        print_value_option_diagnostics(question, question_type, target_row)
        return

    print_country_option_diagnostics(question, question_type, target_row)


# ============================================================
# STRUCTURED CSV DATA
# ============================================================

def build_summary_record(question, question_type, requested_difficulty):
    target_row = extract_target_country_from_prompt(question, question_type)
    target_country = target_row["country_name"] if target_row is not None else ""

    numeric_column = get_numeric_column(question_type)
    numeric_values = {}

    if numeric_column is not None:
        for option in question["options"]:
            row = find_country_row(option)
            if row is None:
                continue
            try:
                numeric_values[option] = float(row.get(numeric_column))
            except (TypeError, ValueError):
                numeric_values[option] = None

    return {
        "question_id": question.get("question_id"),
        "question_type": question_type,
        "requested_difficulty": requested_difficulty,
        "generated_difficulty": question.get("difficulty"),
        "difficulty_target": DIFFICULTY_TARGETS.get(requested_difficulty),
        "prompt": question.get("prompt"),
        "correct_answer": question.get("correct_answer"),
        "option_1": question["options"][0],
        "option_2": question["options"][1],
        "option_3": question["options"][2],
        "option_4": question["options"][3],
        "target_country": target_country,
        "numeric_column": numeric_column or "",
        "numeric_values": json.dumps(numeric_values, ensure_ascii=False),
        "flag_url": question.get("metadata", {}).get("flag_url", ""),
    }


# ============================================================
# RANDOM QUIZ SECTION
# ============================================================

def run_random_quiz():
    output = StringIO()

    with redirect_stdout(output):
        print("\n\n")
        print("=" * 80)
        print("RANDOM QUIZ GENERATION")
        print("=" * 80)
        print(
            "\nThis section tests the normal production-style "
            "random question generation process."
        )

        random_quiz_rng = np.random.default_rng(100)
        questions = generate_questions(
            df=df,
            n_questions=5,
            rng=random_quiz_rng,
        )

        for question in questions:
            print(
                f"\n{question['question_id']}. "
                f"[{question['difficulty']}] "
                f"{question['prompt']}"
            )
            for option_number, option in enumerate(question["options"], start=1):
                print(f"   {option_number}. {option}")
            print(f"   Correct answer: {question['correct_answer']}")

        print("\n\n")
        print("=" * 80)
        print("QUIZ ENGINE TEST")
        print("=" * 80)

        quiz = QuizSession(questions)

        while not quiz.is_finished:
            current = quiz.get_current_question()
            print(
                f"\nQuestion {current['question_number']}"
                f"/{current['total_questions']}"
            )
            print(current["prompt"])
            for index, option in enumerate(current["options"], start=1):
                print(f"{index}. {option}")

            correct_answer = questions[quiz.current_index]["correct_answer"]
            result = quiz.submit_answer(correct_answer)
            print(
                "Result:",
                "Correct" if result["is_correct"] else "Incorrect",
            )

        results = quiz.get_results()
        print("\n\n")
        print("=" * 80)
        print("FINAL RESULTS")
        print("=" * 80)
        print(json.dumps(results, indent=4, ensure_ascii=False))

    return questions, results, output.getvalue()


# ============================================================
# HTML REPORT
# ============================================================

def create_html_report(summary_df, detailed_text, quiz_results):
    total_questions = len(summary_df)
    successful_questions = (
        summary_df["generated_difficulty"].astype(str).str.strip().ne("").sum()
        if not summary_df.empty
        else 0
    )
    failed_questions = total_questions - successful_questions

    difficulty_counts = (
        summary_df["requested_difficulty"]
        .value_counts()
        .reindex(DIFFICULTIES, fill_value=0)
        if not summary_df.empty
        else pd.Series([0, 0, 0], index=DIFFICULTIES)
    )

    question_type_counts = (
        summary_df["question_type"].value_counts()
        if not summary_df.empty
        else pd.Series(dtype=int)
    )

    difficulty_rows = "\n".join(
        f"""
        <tr>
            <td>{html.escape(str(level).title())}</td>
            <td>{count}</td>
        </tr>
        """
        for level, count in difficulty_counts.items()
    )

    type_rows = "\n".join(
        f"""
        <tr>
            <td>{html.escape(str(question_type))}</td>
            <td>{count}</td>
        </tr>
        """
        for question_type, count in question_type_counts.items()
    )

    table_columns = [
        "question_id",
        "question_type",
        "requested_difficulty",
        "generated_difficulty",
        "difficulty_target",
        "target_country",
        "correct_answer",
        "option_1",
        "option_2",
        "option_3",
        "option_4",
    ]

    table_html = ""
    if not summary_df.empty:
        table_html = summary_df[table_columns].to_html(
            index=False,
            escape=True,
            classes="summary-table",
        )

    escaped_detailed_text = html.escape(detailed_text)
    quiz_json = html.escape(
        json.dumps(quiz_results, indent=2, ensure_ascii=False)
    )

    html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Around the Globe Quiz - Question Generation Report</title>
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<style>
body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    max-width: 1400px;
    margin: 0 auto;
    padding: 32px;
    line-height: 1.5;
    background: #f5f7fa;
    color: #222;
}}
h1 {{ margin-bottom: 5px; }}
h2 {{ margin-top: 40px; }}
.subtitle {{ color: #666; margin-bottom: 30px; }}
.cards {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 15px;
    margin: 25px 0;
}}
.card {{
    background: white;
    border-radius: 10px;
    padding: 20px;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
}}
.card-value {{ font-size: 28px; font-weight: 700; }}
.card-label {{ color: #666; margin-top: 5px; }}
section {{
    background: white;
    border-radius: 10px;
    padding: 25px;
    margin-top: 25px;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
}}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{
    border: 1px solid #ddd;
    padding: 8px;
    text-align: left;
    vertical-align: top;
}}
th {{ background: #f0f2f5; }}
pre {{
    white-space: pre-wrap;
    word-wrap: break-word;
    background: #111;
    color: #eee;
    padding: 20px;
    border-radius: 8px;
    overflow-x: auto;
    font-size: 13px;
    line-height: 1.45;
}}
details {{ margin-top: 20px; }}
summary {{ cursor: pointer; font-weight: 600; padding: 10px; }}
.small {{ color: #666; font-size: 14px; }}
</style>
</head>
<body>
<h1>Around the Globe Quiz</h1>
<div class="subtitle">Question Generation &amp; Difficulty Analysis</div>

<div class="cards">
<div class="card"><div class="card-value">{total_questions}</div><div class="card-label">Questions attempted</div></div>
<div class="card"><div class="card-value">{successful_questions}</div><div class="card-label">Successfully generated</div></div>
<div class="card"><div class="card-value">{failed_questions}</div><div class="card-label">Failed</div></div>
<div class="card"><div class="card-value">{len(QUESTION_TYPES)}</div><div class="card-label">Question types</div></div>
</div>

<section>
<h2>Difficulty Distribution</h2>
<table>
<thead><tr><th>Difficulty</th><th>Questions</th></tr></thead>
<tbody>{difficulty_rows}</tbody>
</table>
</section>

<section>
<h2>Question Type Distribution</h2>
<table>
<thead><tr><th>Question Type</th><th>Questions</th></tr></thead>
<tbody>{type_rows}</tbody>
</table>
</section>

<section>
<h2>Generated Question Summary</h2>
<p class="small">Each row represents one question generated for a specific question type and requested difficulty.</p>
{table_html}
</section>

<section>
<h2>Quiz Engine Test Results</h2>
<pre>{quiz_json}</pre>
</section>

<section>
<h2>Detailed Diagnostic Analysis</h2>
<p class="small">The complete diagnostic output is included below. This is equivalent to the contents of question_generation_analysis.txt.</p>
<details open>
<summary>Show / hide detailed analysis</summary>
<pre>{escaped_detailed_text}</pre>
</details>
</section>
</body>
</html>
"""

    HTML_REPORT_PATH.write_text(html_content, encoding="utf-8")


# ============================================================
# MAIN DEMO
# ============================================================

def main():
    print()
    print("=" * 70)
    print("AROUND THE GLOBE QUIZ")
    print("QUESTION GENERATION ANALYSIS")
    print("=" * 70)
    print("\nGenerating detailed reports...")
    print(f"Question types: {len(QUESTION_TYPES)}")
    print("Difficulty levels: easy, medium, hard")
    print(
        f"Total combinations: "
        f"{len(QUESTION_TYPES) * len(DIFFICULTIES)}"
    )
    print("\nDetailed diagnostics will NOT be printed to the terminal.")
    print("They will be saved to:")
    print(f"  {TEXT_REPORT_PATH}")
    print(f"  {CSV_REPORT_PATH}")
    print(f"  {HTML_REPORT_PATH}")

    detailed_output = StringIO()
    comparison_questions = []
    summary_records = []
    question_counter = 1

    with redirect_stdout(detailed_output):
        print("=" * 80)
        print("AROUND THE GLOBE QUIZ")
        print("QUESTION GENERATION & DIFFICULTY ANALYSIS")
        print("=" * 80)
        print(
            "\nThe following section generates EASY, MEDIUM, and HARD "
            "versions of every supported question type."
        )
        print(
            "\nThe purpose is to compare not only the final options, "
            "but also the underlying data used by the distractor-selection process."
        )

        # Run this before generation so the report explains the special case
        # even if continent_to_country cannot currently be generated.
        print_continent_to_country_eligibility_diagnostic()

        for question_type in QUESTION_TYPES:
            print("\n\n")
            print("#" * 80)
            print(f"QUESTION TYPE: {question_type}")
            print("#" * 80)

            for difficulty in DIFFICULTIES:
                print("\n")
                print("=" * 72)
                print(f"{difficulty.upper()} VERSION")
                print("=" * 72)

                seed = (
                    BASE_SEED
                    + question_counter * 100
                    + DIFFICULTIES.index(difficulty)
                )
                rng = np.random.default_rng(seed)

                try:
                    question = generate_question(
                        df=df,
                        difficulty=difficulty,
                        question_type=question_type,
                        rng=rng,
                        question_id=question_counter,
                    )

                    comparison_questions.append(question)
                    summary_records.append(
                        build_summary_record(
                            question,
                            question_type,
                            difficulty,
                        )
                    )

                    print(f"\nQuestion ID: {question['question_id']}")
                    print(f"Difficulty requested: {difficulty}")
                    print(f"Difficulty generated: {question['difficulty']}")
                    print(f"\n{question['prompt']}")
                    print("\nOPTIONS")

                    for option_number, option in enumerate(
                        question["options"], start=1
                    ):
                        marker = (
                            " <-- CORRECT"
                            if option == question["correct_answer"]
                            else ""
                        )
                        print(f"{option_number}. {option}{marker}")

                    print(f"\nCorrect answer: {question['correct_answer']}")
                    print_question_diagnostics(question, question_type)

                    if question_type == "flag_to_country":
                        flag_url = question.get("metadata", {}).get("flag_url")
                        print("\n  FLAG DATA")
                        print(f"  Flag URL: {flag_url}")

                except Exception as error:
                    print("\nFAILED TO GENERATE QUESTION")
                    print(f"Question type: {question_type}")
                    print(f"Difficulty: {difficulty}")
                    print(f"Error: {error}")

                    # For continent_to_country, repeat the eligibility explanation
                    # at the exact failure point.
                    if question_type == "continent_to_country":
                        print_continent_to_country_eligibility_diagnostic()

                    summary_records.append(
                        {
                            "question_id": question_counter,
                            "question_type": question_type,
                            "requested_difficulty": difficulty,
                            "generated_difficulty": "",
                            "difficulty_target": DIFFICULTY_TARGETS.get(difficulty),
                            "prompt": "",
                            "correct_answer": "",
                            "option_1": "",
                            "option_2": "",
                            "option_3": "",
                            "option_4": "",
                            "target_country": "",
                            "numeric_column": "",
                            "numeric_values": "",
                            "flag_url": "",
                        }
                    )

                question_counter += 1

    detailed_text = detailed_output.getvalue()
    TEXT_REPORT_PATH.write_text(detailed_text, encoding="utf-8")

    summary_df = pd.DataFrame(summary_records)
    summary_df.to_csv(
        CSV_REPORT_PATH,
        index=False,
        encoding="utf-8",
    )

    print("\nRunning random quiz and QuizSession test...")
    random_questions, quiz_results, random_output = run_random_quiz()

    with TEXT_REPORT_PATH.open("a", encoding="utf-8") as report_file:
        report_file.write("\n\n" + "=" * 80 + "\n")
        report_file.write("RANDOM QUIZ / QUIZ ENGINE TEST\n")
        report_file.write("=" * 80 + "\n")
        report_file.write(random_output)

    combined_detailed_text = (
        detailed_text
        + "\n\n"
        + "=" * 80
        + "\nRANDOM QUIZ / QUIZ ENGINE TEST\n"
        + "=" * 80
        + "\n"
        + random_output
    )

    create_html_report(
        summary_df=summary_df,
        detailed_text=combined_detailed_text,
        quiz_results=quiz_results,
    )

    successful_count = sum(
        bool(record.get("generated_difficulty"))
        for record in summary_records
    )
    failed_count = len(summary_records) - successful_count

    print()
    print("=" * 70)
    print("DEMO COMPLETED")
    print("=" * 70)
    print(f"\nQuestions attempted: {len(summary_records)}")
    print(f"Successfully generated: {successful_count}")
    print(f"Failed: {failed_count}")
    print(f"\nQuiz engine accuracy: {quiz_results.get('accuracy', 0):.2%}")
    print(f"Weighted score: {quiz_results.get('weighted_score', 0)}")
    print("\nReports created:")
    print(f"  [TXT]  {TEXT_REPORT_PATH}")
    print(f"  [CSV]  {CSV_REPORT_PATH}")
    print(f"  [HTML] {HTML_REPORT_PATH}")
    print("\nOpen the HTML report in a browser for the easiest way to inspect the results.")
    print()


if __name__ == "__main__":
    main()
