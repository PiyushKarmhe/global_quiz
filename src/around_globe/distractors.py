"""
Similarity-based distractor selection.

This module decides which *wrong answers* appear in a question, and
therefore how hard it is. The idea:

1. Score how similar every candidate is to the correct answer
   (:func:`calculate_country_similarity`, built from 11 weighted
   features: border, continent, region, currency, language, capital,
   population, area, GDP, GDP per capita and life expectancy).
2. Convert the difficulty into a target similarity
   (:func:`get_calibrated_target`): a percentile of the candidate pool
   (easy 25th, medium 60th, hard 90th).
3. Turn similarities into sampling probabilities with a Gaussian-shaped
   preference centred on the target (:func:`similarity_probabilities`).
4. Sample distractors without replacement.

Three selectors are provided: :func:`select_distractors` (country-name
options), :func:`select_value_distractors` (currency / language values
from similar countries) and a numeric ranking selector.

Similarity measures
-------------------
categorical : 1 if equal, else 0.
Jaccard     : ``|A ∩ B| / |A ∪ B|`` for multi-valued fields.
numeric     : ``exp(-|log10 a - log10 b| / sigma)`` (compares ratios).
border      : 1 if either country lists the other as a neighbour.
Missing or excluded features are dropped and the remaining weights are
renormalised.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd


logger = logging.getLogger(__name__)


# --------------------------------------------------
# 1. Configuration
# --------------------------------------------------

# Weights sum to 1.0.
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

# Percentiles used to adapt difficulty to the candidate pool.
DIFFICULTY_PERCENTILES = {
    "easy": 0.25,
    "medium": 0.60,
    "hard": 0.90,
}

DEFAULT_TEMPERATURE = 0.20
DEFAULT_N_DISTRACTORS = 3


# Exclude features that directly reveal the answer.
#
# These exclusions are applied when the distractor options
# themselves are country names.
QUESTION_FEATURE_EXCLUSIONS = {
    # The answer is a capital, so capital similarity should
    # not influence country distractor selection.
    "country_to_capital": {"capital"},

    # The answer is a country, but the capital is part of
    # the question. Therefore capital similarity must be
    # excluded.
    "capital_to_country": {"capital"},

    # The flag itself is the question stimulus, so no
    # country feature needs to be excluded here.
    "flag_to_country": set(),

    # The continent is effectively given by the question
    # context, so it must not be used to select country
    # distractors.
    "continent_to_country": {"continent"},
}


# --------------------------------------------------
# 2. Data preparation
# --------------------------------------------------

def is_missing(value: Any) -> bool:
    """Check whether a scalar value is missing."""

    if value is None:
        return True

    try:
        result = pd.isna(value)

        if isinstance(result, (bool, np.bool_)):
            return bool(result)

    except (TypeError, ValueError):
        pass

    return False


def normalize_text(value: Any) -> str:
    """Normalize a value for comparisons."""

    if is_missing(value):
        return ""

    return str(value).strip().casefold()


def split_values(value: Any) -> set[str]:
    """Convert semicolon-separated values into a normalized set."""

    if is_missing(value):
        return set()

    return {
        item.strip().casefold()
        for item in str(value).split(";")
        if item.strip()
    }


# --------------------------------------------------
# 3. Individual similarity functions
# --------------------------------------------------

def categorical_similarity(
    value_a: Any,
    value_b: Any,
) -> float | None:
    """
    Compare two categorical values.

    Parameters
    ----------
    value_a, value_b : Any
        Values to compare (e.g. two continents).

    Returns
    -------
    float or None
        ``1.0`` if the normalised values are equal, ``0.0`` if they
        differ, ``None`` if either value is missing.
    """

    if is_missing(value_a) or is_missing(value_b):
        return None

    return float(
        normalize_text(value_a) == normalize_text(value_b)
    )


def jaccard_similarity(
    value_a: Any,
    value_b: Any,
) -> float | None:
    r"""
    Jaccard similarity of two multi-valued fields.

    .. math:: J(A, B) = |A \cap B| / |A \cup B|

    Parameters
    ----------
    value_a, value_b : Any
        Semicolon-separated fields (e.g. languages or currencies).

    Returns
    -------
    float or None
        Similarity in [0, 1]; ``None`` if either set is empty.

    Examples
    --------
    ``"German;French"`` vs ``"French;Italian"`` gives 1/3.
    """

    set_a = split_values(value_a)
    set_b = split_values(value_b)

    if not set_a or not set_b:
        return None

    return len(set_a & set_b) / len(set_a | set_b)


def numeric_similarity(
    value_a: Any,
    value_b: Any,
    sigma: float = 1.0,
) -> float | None:
    r"""
    Similarity of two positive numbers on a logarithmic scale.

    .. math:: S(a, b) = \exp(-|\log_{10} a - \log_{10} b| / \sigma)

    The measure compares **ratios**, so 1 M vs 2 M is as similar as
    100 M vs 200 M (about 0.74 with ``sigma=1``).

    Parameters
    ----------
    value_a, value_b : Any
        Numbers to compare. Must be positive and finite.
    sigma : float, default=1.0
        Decay scale. Larger values make differences matter less.

    Returns
    -------
    float or None
        Similarity in (0, 1]. ``None`` if either value is missing,
        non-numeric, non-positive or non-finite.

    Raises
    ------
    ValueError
        If ``sigma`` is not positive.
    """

    if is_missing(value_a) or is_missing(value_b):
        return None

    if sigma <= 0:
        raise ValueError("Sigma must be positive.")

    try:
        a = float(value_a)
        b = float(value_b)
    except (TypeError, ValueError):
        return None

    if not np.isfinite(a) or not np.isfinite(b):
        return None

    if a <= 0 or b <= 0:
        return None

    distance = abs(np.log10(a) - np.log10(b))

    return float(np.exp(-distance / sigma))


def border_similarity(
    country_a: pd.Series,
    country_b: pd.Series,
) -> float | None:
    """
    Check whether two countries share a land border.

    Parameters
    ----------
    country_a, country_b : pandas.Series
        Country rows with ``iso3`` and ``borders`` (ISO3 codes
        separated by ``;``).

    Returns
    -------
    float or None
        ``1.0`` if either country lists the other's ISO3 code,
        ``0.0`` otherwise, ``None`` if an ISO3 code is missing or
        neither country has border data.
    """

    borders_a = split_values(country_a.get("borders"))
    borders_b = split_values(country_b.get("borders"))

    iso3_a = country_a.get("iso3")
    iso3_b = country_b.get("iso3")

    if is_missing(iso3_a) or is_missing(iso3_b):
        return None

    if not borders_a and not borders_b:
        return None

    iso3_a = normalize_text(iso3_a)
    iso3_b = normalize_text(iso3_b)

    return float(
        iso3_b in borders_a or iso3_a in borders_b
    )


# --------------------------------------------------
# 4. Feature similarity breakdown
# --------------------------------------------------

def country_similarity_breakdown(
    country_a: pd.Series,
    country_b: pd.Series,
) -> dict[str, float | None]:
    """
    Compute the similarity of every feature for two countries.

    Parameters
    ----------
    country_a, country_b : pandas.Series
        Country rows from the master dataset.

    Returns
    -------
    dict[str, float or None]
        Keys: ``continent``, ``region``, ``border``, ``currency``,
        ``language``, ``capital``, ``population``, ``area``, ``gdp``,
        ``gdp_per_capita``, ``life_expectancy``. Each value is in
        [0, 1] or ``None`` if it cannot be computed.
    """

    return {
        "continent": categorical_similarity(
            country_a.get("continent"),
            country_b.get("continent"),
        ),
        "region": categorical_similarity(
            country_a.get("region"),
            country_b.get("region"),
        ),
        "border": border_similarity(
            country_a,
            country_b,
        ),
        "currency": jaccard_similarity(
            country_a.get("currency_codes"),
            country_b.get("currency_codes"),
        ),
        "language": jaccard_similarity(
            country_a.get("languages"),
            country_b.get("languages"),
        ),
        "capital": categorical_similarity(
            country_a.get("capital"),
            country_b.get("capital"),
        ),
        "population": numeric_similarity(
            country_a.get("population"),
            country_b.get("population"),
        ),
        "area": numeric_similarity(
            country_a.get("area"),
            country_b.get("area"),
        ),
        "gdp": numeric_similarity(
            country_a.get("gdp_usd"),
            country_b.get("gdp_usd"),
        ),
        "gdp_per_capita": numeric_similarity(
            country_a.get("gdp_per_capita_usd"),
            country_b.get("gdp_per_capita_usd"),
        ),
        "life_expectancy": numeric_similarity(
            country_a.get("life_expectancy"),
            country_b.get("life_expectancy"),
        ),
    }


# --------------------------------------------------
# 5. Question-type-aware feature exclusions
# --------------------------------------------------

def get_question_feature_exclusions(
    question_type: str | None,
    additional_exclusions: set[str] | None = None,
) -> set[str]:
    """
    Return the features excluded from similarity for a question type.

    Features that define or reveal the answer are excluded so they do
    not influence which distractors are chosen.

    Parameters
    ----------
    question_type : str or None
        Question type (a key of ``QUESTION_FEATURE_EXCLUSIONS``), or
        ``None`` to apply only ``additional_exclusions``.
    additional_exclusions : set[str], optional
        Extra features to exclude, e.g. ``{"border"}``.

    Returns
    -------
    set[str]
        The combined set of excluded feature names.

    Raises
    ------
    ValueError
        If an excluded feature is not in ``FEATURE_WEIGHTS``, or the
        question type has no exclusion configuration.
    """

    exclusions = set()

    if question_type is not None:

        if question_type not in QUESTION_FEATURE_EXCLUSIONS:
            raise ValueError(
                f"No country-name exclusion configuration "
                f"for question type: {question_type}"
            )

        exclusions.update(
            QUESTION_FEATURE_EXCLUSIONS[question_type]
        )

    if additional_exclusions:
        exclusions.update(additional_exclusions)

    unknown = exclusions - set(FEATURE_WEIGHTS)

    if unknown:
        raise ValueError(
            f"Unknown features in exclusions: {unknown}"
        )

    return exclusions


# --------------------------------------------------
# 6. Overall country similarity
# --------------------------------------------------

def calculate_country_similarity(
    country_a: pd.Series,
    country_b: pd.Series,
    exclude_features: set[str] | None = None,
) -> float:
    r"""
    Weighted similarity between two countries.

    .. math::
        S(A, B) = \frac{\sum_{f \in F} w_f s_f}{\sum_{f \in F} w_f}

    where ``F`` is the set of features that are neither missing nor
    excluded, ``w_f`` comes from ``FEATURE_WEIGHTS`` and ``s_f`` from
    :func:`country_similarity_breakdown`. Dropping features and
    renormalising means missing data removes evidence instead of
    counting as "dissimilar".

    Parameters
    ----------
    country_a, country_b : pandas.Series
        Country rows from the master dataset.
    exclude_features : set[str], optional
        Features to ignore (see :func:`get_question_feature_exclusions`).

    Returns
    -------
    float
        Similarity in [0, 1]. Exactly ``1.0`` if both rows have the
        same ISO3 code; ``0.0`` if no feature is usable.

    Raises
    ------
    ValueError
        If ``exclude_features`` contains an unknown feature.
    """

    exclude_features = exclude_features or set()

    unknown_features = (
        exclude_features
        - set(FEATURE_WEIGHTS)
    )

    if unknown_features:
        raise ValueError(
            f"Unknown features: {unknown_features}"
        )

    # --------------------------------------------------
    # Same-country identity check
    # --------------------------------------------------
    #
    # A country compared with itself must have similarity
    # exactly equal to 1.0, regardless of missing features.
    #
    iso3_a = normalize_text(
        country_a.get("iso3")
    )

    iso3_b = normalize_text(
        country_b.get("iso3")
    )

    if (
        iso3_a
        and iso3_b
        and iso3_a == iso3_b
    ):
        return 1.0

    # --------------------------------------------------
    # Feature-level similarity
    # --------------------------------------------------
    breakdown = country_similarity_breakdown(
        country_a,
        country_b,
    )

    active = {
        name: score
        for name, score in breakdown.items()
        if (
            score is not None
            and name not in exclude_features
        )
    }

    if not active:
        return 0.0

    # --------------------------------------------------
    # Renormalize weights over available features
    # --------------------------------------------------
    total_weight = sum(
        FEATURE_WEIGHTS[name]
        for name in active
    )

    weighted_score = sum(
        FEATURE_WEIGHTS[name] * score
        for name, score in active.items()
    )

    return float(
        weighted_score / total_weight
    )

# --------------------------------------------------
# 7. Difficulty calibration
# --------------------------------------------------

def get_calibrated_target(
    similarities: dict[str, float],
    difficulty: str,
) -> float:
    """
    Convert a difficulty level into a target similarity for this pool.

    The target is a percentile of the actual candidate similarities,
    so it always lies inside the available range:
    easy = 25th, medium = 60th, hard = 90th percentile.

    Parameters
    ----------
    similarities : dict[str, float]
        Candidate name -> similarity to the correct answer (in [0, 1]).
    difficulty : {"easy", "medium", "hard"}
        Requested difficulty.

    Returns
    -------
    float
        Target similarity (``numpy.quantile`` with linear
        interpolation).

    Raises
    ------
    ValueError
        If the difficulty is unknown, ``similarities`` is empty, or any
        score is non-finite or outside [0, 1].
    """

    if difficulty not in DIFFICULTY_PERCENTILES:
        raise ValueError(
            f"Unknown difficulty: {difficulty}"
        )

    if not similarities:
        raise ValueError(
            "Cannot calibrate difficulty without candidates."
        )

    scores = np.asarray(
        list(similarities.values()),
        dtype=float,
    )

    if not np.isfinite(scores).all():
        raise ValueError("Similarity scores must be finite.")

    if np.any((scores < 0) | (scores > 1)):
        raise ValueError(
            "Similarity scores must be between 0 and 1."
        )

    percentile = DIFFICULTY_PERCENTILES[difficulty]

    return float(
        np.quantile(scores, percentile)
    )


# --------------------------------------------------
# 8. Similarity-based softmax
# --------------------------------------------------

def similarity_probabilities(
    similarities: dict[str, float],
    difficulty: str,
    temperature: float = DEFAULT_TEMPERATURE,
    target: float | None = None,
) -> dict[str, float]:
    r"""
    Turn candidate similarities into selection probabilities.

    .. math::
        P_i = \frac{\exp(-(s_i - t)^2 / (2T^2))}
                   {\sum_j \exp(-(s_j - t)^2 / (2T^2))}

    Candidates whose similarity ``s_i`` is close to the target ``t``
    receive the highest probability; ``T`` controls how sharply.

    Parameters
    ----------
    similarities : dict[str, float]
        Candidate name -> similarity in [0, 1].
    difficulty : {"easy", "medium", "hard"}
        Requested difficulty. Used to look up the fixed target when
        ``target`` is not given.
    temperature : float, default=DEFAULT_TEMPERATURE
        Gaussian width ``T`` (0.20). Smaller = more concentrated.
    target : float, optional
        Target similarity in [0, 1]. Pass the value from
        :func:`get_calibrated_target` for pool-adaptive difficulty;
        otherwise ``DIFFICULTY_TARGETS[difficulty]`` is used.

    Returns
    -------
    dict[str, float]
        Candidate name -> probability (sums to 1). Empty dict if there
        are no candidates.

    Raises
    ------
    ValueError
        If the difficulty is unknown, ``temperature <= 0``, scores are
        non-finite or outside [0, 1], or ``target`` is outside [0, 1].
    """

    if difficulty not in DIFFICULTY_TARGETS:
        raise ValueError(
            f"Unknown difficulty: {difficulty}"
        )

    if temperature <= 0:
        raise ValueError("Temperature must be positive.")

    if not similarities:
        return {}

    names = list(similarities.keys())

    scores = np.asarray(
        [similarities[name] for name in names],
        dtype=float,
    )

    if not np.isfinite(scores).all():
        raise ValueError("Similarity scores must be finite.")

    if np.any((scores < 0) | (scores > 1)):
        raise ValueError(
            "Similarity scores must be between 0 and 1."
        )

    if target is None:
        target = DIFFICULTY_TARGETS[difficulty]

    if not 0 <= target <= 1:
        raise ValueError("Target must be between 0 and 1.")

    logits = -(
        (scores - target) ** 2
    ) / (2 * temperature ** 2)

    # Stable softmax.
    logits -= np.max(logits)

    exp_logits = np.exp(logits)
    probabilities = exp_logits / exp_logits.sum()

    return {
        name: float(probability)
        for name, probability in zip(names, probabilities)
    }


# --------------------------------------------------
# 9. Candidate validation
# --------------------------------------------------

def validate_candidate_pool(
    df: pd.DataFrame,
    correct_country: pd.Series,
    candidate_filter: Callable[[pd.Series], bool] | None = None,
) -> pd.DataFrame:
    """
    Build the pool of valid country-name candidates.

    Removes rows with a missing name, the correct country itself,
    duplicate names (ignoring case and whitespace) and any row rejected
    by ``candidate_filter``.

    Parameters
    ----------
    df : pandas.DataFrame
        Country dataset with a ``country_name`` column.
    correct_country : pandas.Series
        Row of the correct country.
    candidate_filter : callable, optional
        Function ``row -> bool``; only rows returning ``True`` are kept
        (e.g. "not a neighbour", "different continent").

    Returns
    -------
    pandas.DataFrame
        The remaining candidate rows.

    Raises
    ------
    ValueError
        If ``df`` has no ``country_name`` column, or the correct
        country has no (or a missing) name.
    """

    if "country_name" not in df.columns:
        raise ValueError(
            "Dataset must contain country_name."
        )

    if "country_name" not in correct_country.index:
        raise ValueError(
            "Correct country must contain country_name."
        )

    correct_name = normalize_text(
        correct_country["country_name"]
    )

    if not correct_name:
        raise ValueError("Correct country name is missing.")

    candidates = df.copy()

    candidates = candidates.loc[
        candidates["country_name"].notna()
    ].copy()

    candidates["_normalized_name"] = (
        candidates["country_name"].map(normalize_text)
    )

    candidates = candidates.loc[
        candidates["_normalized_name"] != correct_name
    ]

    candidates = candidates.loc[
        candidates["_normalized_name"] != ""
    ]

    # Deduplicate case-insensitively.
    candidates = candidates.drop_duplicates(
        subset="_normalized_name"
    )

    if candidate_filter is not None:
        mask = candidates.apply(
            candidate_filter,
            axis=1,
        )

        candidates = candidates.loc[mask]

    return candidates.drop(
        columns="_normalized_name"
    )


# --------------------------------------------------
# 10. Select country-name distractors
# --------------------------------------------------

def select_distractors(
    df: pd.DataFrame,
    correct_country: pd.Series,
    difficulty: str,
    n_distractors: int = DEFAULT_N_DISTRACTORS,
    exclude_features: set[str] | None = None,
    temperature: float = DEFAULT_TEMPERATURE,
    rng: np.random.Generator | None = None,
    candidate_filter: Callable[[pd.Series], bool] | None = None,
    question_type: str | None = None,
    calibrate_difficulty: bool = True,
) -> dict[str, Any]:
    """
    Select country-name distractors by similarity.

    Pipeline: validate the candidate pool -> similarity of every
    candidate to the correct country (features excluded per
    ``question_type``/``exclude_features``) -> calibrated target ->
    probabilities -> sample ``n_distractors`` without replacement.

    Parameters
    ----------
    df : pandas.DataFrame
        Country dataset.
    correct_country : pandas.Series
        Row of the correct country.
    difficulty : {"easy", "medium", "hard"}
        Requested difficulty.
    n_distractors : int, default=3
        Number of distractors to select.
    exclude_features : set[str], optional
        Extra similarity features to ignore.
    temperature : float, default=0.20
        Gaussian width used in :func:`similarity_probabilities`.
    rng : numpy.random.Generator, optional
        Random generator. A new unseeded one is created if ``None``.
    candidate_filter : callable, optional
        ``row -> bool`` filter applied to the candidate pool.
    question_type : str, optional
        Question type; supplies the default feature exclusions.
    calibrate_difficulty : bool, default=True
        If ``True`` use percentile-calibrated targets, otherwise the
        fixed ``DIFFICULTY_TARGETS``.

    Returns
    -------
    dict[str, Any]
        ``distractors`` (names), ``similarity_scores`` and
        ``selection_probabilities`` of the chosen names,
        ``target_similarity`` (the target actually used),
        ``fixed_target``, ``excluded_features`` and
        ``candidate_count``.

    Raises
    ------
    ValueError
        If the difficulty is unknown, ``n_distractors < 1``,
        ``temperature <= 0``, or too few valid candidates exist.
    RuntimeError
        If the correct answer or a duplicate was selected (internal
        consistency check).
    """

    if difficulty not in DIFFICULTY_TARGETS:
        raise ValueError(
            f"Unknown difficulty: {difficulty}"
        )

    if n_distractors < 1:
        raise ValueError(
            "n_distractors must be at least 1."
        )

    if temperature <= 0:
        raise ValueError("Temperature must be positive.")

    if rng is None:
        rng = np.random.default_rng()

    # Resolve feature exclusions for this question.
    exclusions = get_question_feature_exclusions(
        question_type=question_type,
        additional_exclusions=exclude_features,
    )

    # Validate the candidate pool.
    candidates = validate_candidate_pool(
        df=df,
        correct_country=correct_country,
        candidate_filter=candidate_filter,
    )

    if len(candidates) < n_distractors:
        raise ValueError(
            f"Only {len(candidates)} valid candidates available; "
            f"{n_distractors} required."
        )

    # Calculate similarity scores.
    similarities = {}

    for _, candidate in candidates.iterrows():

        name = str(candidate["country_name"])

        score = calculate_country_similarity(
            correct_country,
            candidate,
            exclude_features=exclusions,
        )

        similarities[name] = score

    # Calibrate difficulty using the actual candidate pool.
    fixed_target = DIFFICULTY_TARGETS[difficulty]

    if calibrate_difficulty:
        target = get_calibrated_target(
            similarities=similarities,
            difficulty=difficulty,
        )
    else:
        target = fixed_target

    probabilities = similarity_probabilities(
        similarities=similarities,
        difficulty=difficulty,
        temperature=temperature,
        target=target,
    )

    candidate_names = list(probabilities.keys())

    candidate_probabilities = np.asarray(
        list(probabilities.values()),
        dtype=float,
    )

    # Sample without replacement.
    selected_names = rng.choice(
        candidate_names,
        size=n_distractors,
        replace=False,
        p=candidate_probabilities,
    ).tolist()

    # Final defensive validation.
    normalized_selected = [
        normalize_text(name)
        for name in selected_names
    ]

    correct_name = normalize_text(
        correct_country["country_name"]
    )

    if correct_name in normalized_selected:
        raise RuntimeError(
            "Correct answer was selected as a distractor."
        )

    if len(set(normalized_selected)) != len(selected_names):
        raise RuntimeError(
            "Duplicate distractors were selected."
        )

    return {
        "distractors": selected_names,
        "similarity_scores": {
            name: similarities[name]
            for name in selected_names
        },
        "selection_probabilities": {
            name: probabilities[name]
            for name in selected_names
        },
        "target_similarity": target,
        "fixed_target": fixed_target,
        "excluded_features": exclusions,
        "candidate_count": len(candidates),
    }

# --------------------------------------------------
# 11. Select value distractors using country context
# --------------------------------------------------

def select_value_distractors(
    df: pd.DataFrame,
    correct_country: pd.Series,
    answer_column: str,
    difficulty: str,
    n_distractors: int = DEFAULT_N_DISTRACTORS,
    question_type: str | None = None,
    exclude_features: set[str] | None = None,
    temperature: float = DEFAULT_TEMPERATURE,
    rng: np.random.Generator | None = None,
    multi_value: bool = False,
) -> dict[str, Any]:
    r"""
    Select non-country distractors (currencies, languages) by similarity.

    Every distinct value in ``answer_column`` is a candidate, except the
    values the correct country already has. A value's score is the
    **highest similarity** between the correct country and any country
    that has that value:

    .. math:: s(v) = \max_{c \in \text{countries with } v} S(\text{target}, c)

    The scores are then calibrated and sampled as in
    :func:`select_distractors`.

    Parameters
    ----------
    df : pandas.DataFrame
        Country dataset.
    correct_country : pandas.Series
        Row of the correct country.
    answer_column : str
        Column that contains the values (e.g. ``"currency_codes"``).
    difficulty : {"easy", "medium", "hard"}
        Requested difficulty.
    n_distractors : int, default=3
        Number of values to select.
    question_type : str, optional
        Question type for feature exclusions (may be ``None``).
    exclude_features : set[str], optional
        Extra similarity features to ignore.
    temperature : float, default=0.20
        Gaussian width used in :func:`similarity_probabilities`.
    rng : numpy.random.Generator, optional
        Random generator. A new unseeded one is created if ``None``.
    multi_value : bool, default=False
        ``True`` if the column holds several values separated by ``;``.

    Returns
    -------
    dict[str, Any]
        ``distractors`` (values as displayed), ``similarity_scores``,
        ``selection_probabilities``, ``target_similarity``,
        ``fixed_target`` and ``candidate_count``.

    Raises
    ------
    ValueError
        If the difficulty is unknown, ``n_distractors < 1``, the column
        does not exist, or too few distinct values are available.
    """

    if difficulty not in DIFFICULTY_TARGETS:
        raise ValueError(
            f"Unknown difficulty: {difficulty}"
        )

    if n_distractors < 1:
        raise ValueError(
            "n_distractors must be at least 1."
        )

    if rng is None:
        rng = np.random.default_rng()

    if answer_column not in df.columns:
        raise ValueError(
            f"Answer column '{answer_column}' "
            f"does not exist."
        )

    # Value-answer questions do not use the country-name
    # question-type exclusion configuration.
    #
    # For example, country_to_currency and
    # country_to_languages have answer options such as
    # "EUR" or "French", not country names.
    #
    # Therefore, only explicit feature exclusions supplied
    # by the caller should be applied here.
    exclusions = get_question_feature_exclusions(
        question_type=None,
        additional_exclusions=exclude_features,
    )

    # Collect all valid answer values and the country
    # from which each value originates.
    value_to_countries: dict[str, list[pd.Series]] = {}

    correct_values = set()

    raw_correct_value = correct_country.get(answer_column)

    if multi_value:
        correct_values = {
            normalize_text(value)
            for value in split_values(raw_correct_value)
        }

    elif not is_missing(raw_correct_value):
        correct_values = {
            normalize_text(raw_correct_value)
        }

    for _, candidate in df.iterrows():

        candidate_value = candidate.get(answer_column)

        if is_missing(candidate_value):
            continue

        if multi_value:
            values = split_values(candidate_value)
        else:
            values = [str(candidate_value).strip()]

        for value in values:

            normalized = normalize_text(value)

            if not normalized:
                continue

            # Never use an answer that is already valid
            # for the target country.
            if normalized in correct_values:
                continue

            value_to_countries.setdefault(
                normalized,
                [],
            ).append(candidate)

    if len(value_to_countries) < n_distractors:
        raise ValueError(
            f"Only {len(value_to_countries)} unique "
            f"distractor values available for "
            f"'{answer_column}'."
        )

    # Calculate similarity between the target country
    # and every country capable of providing an answer.
    value_scores: dict[str, float] = {}

    for value, source_countries in value_to_countries.items():

        country_scores = []

        for source_country in source_countries:

            score = calculate_country_similarity(
                correct_country,
                source_country,
                exclude_features=exclusions,
            )

            country_scores.append(score)

        # If multiple countries share the same answer,
        # use the most plausible source country.
        value_scores[value] = max(country_scores)

    fixed_target = DIFFICULTY_TARGETS[difficulty]

    target = get_calibrated_target(
        similarities=value_scores,
        difficulty=difficulty,
    )

    probabilities = similarity_probabilities(
        similarities=value_scores,
        difficulty=difficulty,
        temperature=temperature,
        target=target,
    )

    candidate_values = list(probabilities.keys())

    candidate_probabilities = np.asarray(
        list(probabilities.values()),
        dtype=float,
    )

    selected = rng.choice(
        candidate_values,
        size=n_distractors,
        replace=False,
        p=candidate_probabilities,
    ).tolist()

    # Recover display values from original data.
    display_values = {}

    for _, row in df.iterrows():

        raw_value = row.get(answer_column)

        if is_missing(raw_value):
            continue

        if multi_value:
            values = [
                item.strip()
                for item in str(raw_value).split(";")
                if item.strip()
            ]
        else:
            values = [str(raw_value).strip()]

        for value in values:

            normalized = normalize_text(value)

            if normalized not in display_values:
                display_values[normalized] = value

    selected_display = [
        display_values[value]
        for value in selected
    ]

    return {
        "distractors": selected_display,
        "similarity_scores": {
            display_values[value]: value_scores[value]
            for value in selected
        },
        "selection_probabilities": {
            display_values[value]: probabilities[value]
            for value in selected
        },
        "target_similarity": target,
        "fixed_target": fixed_target,
        "candidate_count": len(value_scores),
        "excluded_features": exclusions,
    }

# --------------------------------------------------
# 12. Select numeric-ranking country options
# --------------------------------------------------

def select_numeric_ranking_candidates(
    df: pd.DataFrame,
    correct_country: pd.Series,
    numeric_column: str,
    difficulty: str,
    n_options: int = 4,
    rng: np.random.Generator | None = None,
    temperature: float = DEFAULT_TEMPERATURE,
) -> dict[str, Any]:
    """
    Select countries whose numeric values are close to a reference.

    Unused legacy variant; the maintained implementation is
    ``question_generator.select_numeric_ranking_candidates``.

    Parameters
    ----------
    df : pandas.DataFrame
        Country dataset.
    correct_country : pandas.Series
        Reference country.
    numeric_column : str
        Column that holds the compared values.
    difficulty : {"easy", "medium", "hard"}
        Requested difficulty.
    n_options : int, default=4
        Number of countries to return (reference included).
    rng : numpy.random.Generator, optional
        Random generator.
    temperature : float, default=0.20
        Gaussian width used in :func:`similarity_probabilities`.

    Returns
    -------
    dict[str, Any]
        ``options``, ``target_similarity``, ``fixed_target``,
        ``similarity_scores`` and ``selection_probabilities``.

    Raises
    ------
    ValueError
        If the difficulty is unknown, the column is missing, the
        reference has no valid value, or too few candidates exist.
    """

    if rng is None:
        rng = np.random.default_rng()

    if difficulty not in DIFFICULTY_TARGETS:
        raise ValueError(
            f"Unknown difficulty: {difficulty}"
        )

    if numeric_column not in df.columns:
        raise ValueError(
            f"Numeric column '{numeric_column}' "
            f"does not exist."
        )

    if not is_valid_value(
        correct_country.get(numeric_column)
    ):
        raise ValueError(
            f"Correct country has no valid "
            f"{numeric_column} value."
        )

    candidates = df.loc[
        df["country_name"].notna()
        & df[numeric_column].notna()
    ].copy()

    candidates = candidates.loc[
        candidates["country_name"]
        .map(normalize_text)
        != normalize_text(
            correct_country["country_name"]
        )
    ]

    if len(candidates) < n_options - 1:
        raise ValueError(
            "Not enough numeric candidates."
        )

    similarities = {}

    for _, candidate in candidates.iterrows():

        similarity = numeric_similarity(
            correct_country[numeric_column],
            candidate[numeric_column],
        )

        if similarity is not None:
            similarities[
                candidate["country_name"]
            ] = similarity

    if len(similarities) < n_options - 1:
        raise ValueError(
            "Not enough valid numeric candidates."
        )

    target = get_calibrated_target(
        similarities,
        difficulty,
    )

    probabilities = similarity_probabilities(
        similarities=similarities,
        difficulty=difficulty,
        temperature=temperature,
        target=target,
    )

    names = list(probabilities.keys())

    selected = rng.choice(
        names,
        size=n_options - 1,
        replace=False,
        p=list(probabilities.values()),
    ).tolist()

    correct_name = str(
        correct_country["country_name"]
    ).strip()

    options = selected + [correct_name]

    rng.shuffle(options)

    return {
        "options": options,
        "target_similarity": target,
        "fixed_target": DIFFICULTY_TARGETS[
            difficulty
        ],
        "similarity_scores": {
            name: similarities[name]
            for name in selected
        },
        "selection_probabilities": {
            name: probabilities[name]
            for name in selected
        },
    }