"""
Difficulty modelling and probabilistic question selection.

This module:
1. Defines supported question templates.
2. Checks whether templates are eligible for the dataset.
3. Selects a target difficulty using softmax.
4. Selects a question template based on its baseline difficulty.
"""

import logging

import numpy as np
import pandas as pd


logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# 1. Question template configuration
# ---------------------------------------------------------

QUESTION_TYPES = {
    "country_to_capital": {
        "prompt_column": "country_name",
        "answer_column": "capital",
        "required_columns": (
            "country_name",
            "capital",
        ),
        "base_difficulty": 0.25,
        "min_unique_answers": 4,
        "min_valid_rows": 4,
        "format": "multiple_choice",
    },

    "capital_to_country": {
        "prompt_column": "capital",
        "answer_column": "country_name",
        "required_columns": (
            "capital",
            "country_name",
        ),
        "base_difficulty": 0.30,
        "min_unique_answers": 4,
        "min_valid_rows": 4,
        "format": "multiple_choice",
    },

    "country_to_continent": {
        "prompt_column": "country_name",
        "answer_column": "continent",
        "required_columns": (
            "country_name",
            "continent",
        ),
        "base_difficulty": 0.20,
        "min_unique_answers": 3,
        "min_valid_rows": 4,
        "format": "multiple_choice",
    },

    "continent_to_country": {
        "prompt_column": "continent",
        "answer_column": "country_name",
        "required_columns": (
            "continent",
            "country_name",
        ),
        "base_difficulty": 0.50,
        "min_unique_answers": 4,
        "min_valid_rows": 4,
        "format": "multiple_choice",
    },

    "country_to_currency": {
        "prompt_column": "country_name",
        "answer_column": "currency_codes",
        "required_columns": (
            "country_name",
            "currency_codes",
        ),
        "base_difficulty": 0.45,
        "min_unique_answers": 4,
        "min_valid_rows": 4,
        "multi_value": True,
        "format": "multiple_choice",
    },

    "country_to_languages": {
        "prompt_column": "country_name",
        "answer_column": "languages",
        "required_columns": (
            "country_name",
            "languages",
        ),
        "base_difficulty": 0.50,
        "min_unique_answers": 4,
        "min_valid_rows": 4,
        "multi_value": True,
        "format": "multiple_choice",
    },

    "flag_to_country": {
        "prompt_column": "flag_url",
        "answer_column": "country_name",
        "required_columns": (
            "flag_url",
            "country_name",
        ),
        "base_difficulty": 0.30,
        "min_unique_answers": 4,
        "min_valid_rows": 4,
        "format": "multiple_choice",
    },

    "country_to_borders": {
        "prompt_column": "country_name",
        "answer_column": "borders",
        "required_columns": (
            "country_name",
            "borders",
        ),
        "base_difficulty": 0.55,
        "min_unique_answers": 4,
        "min_valid_rows": 4,
        "multi_value": True,
        "format": "multiple_choice",
    },

    "population_ranking": {
        "prompt_column": "country_name",
        "answer_column": "population",
        "required_columns": (
            "country_name",
            "population",
        ),
        "base_difficulty": 0.65,
        "min_unique_answers": 4,
        "min_valid_rows": 4,
        "format": "multiple_choice",
    },

    "area_ranking": {
        "prompt_column": "country_name",
        "answer_column": "area",
        "required_columns": (
            "country_name",
            "area",
        ),
        "base_difficulty": 0.65,
        "min_unique_answers": 4,
        "min_valid_rows": 4,
        "format": "multiple_choice",
    },

    "gdp_ranking": {
        "prompt_column": "country_name",
        "answer_column": "gdp_usd",
        "required_columns": (
            "country_name",
            "gdp_usd",
        ),
        "base_difficulty": 0.70,
        "min_unique_answers": 4,
        "min_valid_rows": 4,
        "format": "multiple_choice",
    },

    "gdp_per_capita_ranking": {
        "prompt_column": "country_name",
        "answer_column": "gdp_per_capita_usd",
        "required_columns": (
            "country_name",
            "gdp_per_capita_usd",
        ),
        "base_difficulty": 0.75,
        "min_unique_answers": 4,
        "min_valid_rows": 4,
        "format": "multiple_choice",
    },

    "life_expectancy_ranking": {
        "prompt_column": "country_name",
        "answer_column": "life_expectancy",
        "required_columns": (
            "country_name",
            "life_expectancy",
        ),
        "base_difficulty": 0.65,
        "min_unique_answers": 4,
        "min_valid_rows": 4,
        "format": "multiple_choice",
    },
}


# ---------------------------------------------------------
# 2. Difficulty levels and default distribution
# ---------------------------------------------------------

DIFFICULTY_LEVELS = {
    "easy": 0.25,
    "medium": 0.50,
    "hard": 0.85,
}


DEFAULT_DIFFICULTY_PRIORS = {
    "easy": 0.40,
    "medium": 0.40,
    "hard": 0.20,
}


# ---------------------------------------------------------
# 3. Softmax probability function
# ---------------------------------------------------------

def softmax(
    logits: list[float],
    temperature: float = 1.0,
) -> np.ndarray:
    """
    Convert logits into a probability distribution.

    Lower temperature:
        More concentrated probabilities.

    Higher temperature:
        More evenly distributed probabilities.
    """

    if temperature <= 0:
        raise ValueError(
            "Temperature must be positive."
        )

    values = np.asarray(
        logits,
        dtype=float,
    )

    if values.size == 0:
        raise ValueError(
            "Logits cannot be empty."
        )

    if not np.isfinite(values).all():
        raise ValueError(
            "Logits must contain finite values."
        )

    scaled_values = values / temperature

    # Numerical stability.
    scaled_values -= np.max(
        scaled_values
    )

    exp_values = np.exp(
        scaled_values
    )

    return (
        exp_values
        / exp_values.sum()
    )


# ---------------------------------------------------------
# 4. Difficulty selection
# ---------------------------------------------------------

def get_difficulty_probabilities(
    priors: dict[str, float] | None = None,
    temperature: float = 1.0,
) -> dict[str, float]:
    """
    Calculate the probability of selecting each
    difficulty level using softmax.
    """

    if priors is None:
        priors = DEFAULT_DIFFICULTY_PRIORS

    if not priors:
        raise ValueError(
            "Difficulty priors cannot be empty."
        )

    if any(
        value <= 0
        for value in priors.values()
    ):
        raise ValueError(
            "All difficulty priors must be positive."
        )

    levels = list(
        priors.keys()
    )

    logits = np.log(
        [
            priors[level]
            for level in levels
        ]
    )

    probabilities = softmax(
        logits,
        temperature=temperature,
    )

    return dict(
        zip(
            levels,
            probabilities,
        )
    )


def select_difficulty(
    rng: np.random.Generator,
    priors: dict[str, float] | None = None,
    temperature: float = 1.0,
) -> str:
    """
    Randomly select a difficulty level.
    """

    probabilities = (
        get_difficulty_probabilities(
            priors=priors,
            temperature=temperature,
        )
    )

    levels = list(
        probabilities.keys()
    )

    return str(
        rng.choice(
            levels,
            p=list(
                probabilities.values()
            ),
        )
    )


# ---------------------------------------------------------
# 5. Question-type eligibility
# ---------------------------------------------------------

def get_eligible_question_types(
    df: pd.DataFrame,
) -> list[str]:
    """
    Return question types with enough usable data.

    Eligibility is checked using both prompt and
    answer columns.

    Multi-value fields such as currencies,
    languages, and borders are split on ';'
    before counting unique answers.
    """

    eligible = []

    for question_type, settings in (
        QUESTION_TYPES.items()
    ):

        required_columns = (
            settings["required_columns"]
        )

        # All required columns must exist.
        if not all(
            column in df.columns
            for column in required_columns
        ):
            continue

        prompt_column = (
            settings["prompt_column"]
        )

        answer_column = (
            settings["answer_column"]
        )

        # Remove rows with missing required data.
        valid_data = df[
            list(required_columns)
        ].dropna()

        minimum_rows = settings.get(
            "min_valid_rows",
            4,
        )

        if len(valid_data) < minimum_rows:
            continue

        # -------------------------------------------------
        # Multi-value answer fields
        # -------------------------------------------------

        if settings.get(
            "multi_value",
            False,
        ):

            unique_answers = set()

            for value in valid_data[
                answer_column
            ]:

                for item in str(
                    value
                ).split(";"):

                    cleaned = (
                        item.strip()
                        .casefold()
                    )

                    if cleaned:
                        unique_answers.add(
                            cleaned
                        )

            unique_count = len(
                unique_answers
            )

        # -------------------------------------------------
        # Numeric answer fields
        # -------------------------------------------------

        elif pd.api.types.is_numeric_dtype(
            valid_data[answer_column]
        ):

            numeric_values = pd.to_numeric(
                valid_data[
                    answer_column
                ],
                errors="coerce",
            ).dropna()

            unique_count = (
                numeric_values.nunique()
            )

        # -------------------------------------------------
        # Normal categorical answer fields
        # -------------------------------------------------

        else:

            normalized_answers = (
                valid_data[
                    answer_column
                ]
                .astype(str)
                .str.strip()
                .str.casefold()
            )

            normalized_answers = (
                normalized_answers[
                    normalized_answers != ""
                ]
            )

            unique_count = (
                normalized_answers.nunique()
            )

        minimum_unique = settings.get(
            "min_unique_answers",
            4,
        )

        if unique_count < minimum_unique:
            continue

        # Prompt must contain enough distinct values.
        normalized_prompts = (
            valid_data[
                prompt_column
            ]
            .astype(str)
            .str.strip()
            .str.casefold()
        )

        normalized_prompts = (
            normalized_prompts[
                normalized_prompts != ""
            ]
        )

        if (
            normalized_prompts.nunique()
            < 2
        ):
            continue

        eligible.append(
            question_type
        )

    return eligible


# ---------------------------------------------------------
# 6. Question-type probability
# ---------------------------------------------------------

def get_question_type_probabilities(
    eligible_types: list[str],
    target_difficulty: float,
    temperature: float = 0.20,
    type_weights: dict[str, float] | None = None,
) -> dict[str, float]:
    """
    Calculate probabilities for eligible question types.

    Question types closer to the requested target
    difficulty receive higher probabilities.
    """

    if not eligible_types:
        raise ValueError(
            "No eligible question types."
        )

    if not 0 <= target_difficulty <= 1:
        raise ValueError(
            "Target difficulty must be between 0 and 1."
        )

    if temperature <= 0:
        raise ValueError(
            "Temperature must be positive."
        )

    if type_weights is None:
        type_weights = {}

    logits = []

    for question_type in (
        eligible_types
    ):

        if question_type not in QUESTION_TYPES:
            raise KeyError(
                f"Unknown question type: "
                f"{question_type}"
            )

        base_difficulty = (
            QUESTION_TYPES[
                question_type
            ]["base_difficulty"]
        )

        weight = type_weights.get(
            question_type,
            1.0,
        )

        if weight <= 0:
            raise ValueError(
                "Question type weights "
                "must be positive."
            )

        # Closer baseline difficulty
        # -> larger logit.
        logit = (
            np.log(weight)
            - abs(
                base_difficulty
                - target_difficulty
            )
            / temperature
        )

        logits.append(
            logit
        )

    probabilities = softmax(
        logits,
        temperature=1.0,
    )

    return dict(
        zip(
            eligible_types,
            probabilities,
        )
    )


def select_question_type(
    rng: np.random.Generator,
    eligible_types: list[str],
    target_difficulty: float,
    temperature: float = 0.20,
    type_weights: dict[str, float] | None = None,
) -> str:
    """
    Select a question template according
    to its probability.
    """

    probabilities = (
        get_question_type_probabilities(
            eligible_types=eligible_types,
            target_difficulty=target_difficulty,
            temperature=temperature,
            type_weights=type_weights,
        )
    )

    question_types = list(
        probabilities.keys()
    )

    return str(
        rng.choice(
            question_types,
            p=list(
                probabilities.values()
            ),
        )
    )


# ---------------------------------------------------------
# 7. Numeric difficulty target
# ---------------------------------------------------------

def get_target_difficulty(
    level: str,
) -> float:
    """
    Convert easy/medium/hard into a
    numeric difficulty target.
    """

    if level not in DIFFICULTY_LEVELS:
        raise ValueError(
            f"Unknown difficulty level: {level}"
        )

    return DIFFICULTY_LEVELS[level]