"""
Empirical statistical analysis for the Around the Globe Quiz.

This module uses ONLY the live empirical response dataset:

    data/empirical/quiz_responses.csv

The module supports two separate analytical families:

1. Similarity-based question difficulty
   - 7 question types
   - Easy / Medium / Hard
   - descriptive statistics
   - Shapiro-Wilk
   - Levene / Brown-Forsythe
   - classical ANOVA or Welch ANOVA
   - Kruskal-Wallis
   - Holm-adjusted pairwise Welch tests
   - Benjamini-Hochberg FDR
   - omega-squared
   - epsilon-squared
   - monotonic difficulty ordering
   - target calibration
   - target-country sensitivity

2. Ranking-question difficulty
   - 5 ranking question types
   - nearest-distractor log-distance
   - descriptive statistics
   - Shapiro-Wilk
   - Levene / Brown-Forsythe
   - classical ANOVA or Welch ANOVA
   - Kruskal-Wallis
   - Holm-adjusted pairwise Welch tests
   - Benjamini-Hochberg FDR
   - omega-squared
   - monotonic difficulty ordering

Human-response analysis is kept separate from algorithmic difficulty
validation.

Important:
    The unit of observation is ONE QUESTION RESPONSE.
    The three distractors inside a question are not treated as
    independent observations.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.oneway import anova_oneway


# ============================================================
# 1. Configuration
# ============================================================

SIMILARITY_QUESTION_TYPES = [
    "country_to_capital",
    "capital_to_country",
    "continent_to_country",
    "country_to_currency",
    "country_to_languages",
    "flag_to_country",
    "country_to_borders",
]

RANKING_QUESTION_TYPES = [
    "population_ranking",
    "area_ranking",
    "gdp_ranking",
    "gdp_per_capita_ranking",
    "life_expectancy_ranking",
]

DIFFICULTY_ORDER = [
    "easy",
    "medium",
    "hard",
]

PRIMARY_ALPHA = 0.05


# ============================================================
# 2. General helpers
# ============================================================

def _valid_numeric_series(
    dataframe: pd.DataFrame,
    column: str,
) -> pd.Series:
    """Return a finite numeric Series."""

    if column not in dataframe.columns:
        return pd.Series(dtype=float)

    values = pd.to_numeric(
        dataframe[column],
        errors="coerce",
    )

    values = values.replace(
        [np.inf, -np.inf],
        np.nan,
    )

    return values.dropna()


def _safe_shapiro(
    values: pd.Series,
) -> tuple[float, float]:
    """Run Shapiro-Wilk safely."""

    values = _valid_numeric_series(
        pd.DataFrame({"value": values}),
        "value",
    )

    if len(values) < 3:
        return np.nan, np.nan

    statistic, p_value = stats.shapiro(values)

    return float(statistic), float(p_value)


def _confidence_interval_mean(
    values: pd.Series,
    confidence: float = 0.95,
) -> tuple[float, float]:
    """Calculate a t-based confidence interval for the mean."""

    values = _valid_numeric_series(
        pd.DataFrame({"value": values}),
        "value",
    )

    n = len(values)

    if n < 2:
        return np.nan, np.nan

    mean = values.mean()
    standard_error = stats.sem(values)

    interval = stats.t.interval(
        confidence,
        df=n - 1,
        loc=mean,
        scale=standard_error,
    )

    return float(interval[0]), float(interval[1])


def _descriptive_statistics(
    values: pd.Series,
) -> dict[str, Any]:
    """Return descriptive statistics for one group."""

    values = _valid_numeric_series(
        pd.DataFrame({"value": values}),
        "value",
    )

    if values.empty:
        return {
            "n": 0,
            "mean": np.nan,
            "median": np.nan,
            "sd": np.nan,
            "q1": np.nan,
            "q3": np.nan,
            "ci95_lower": np.nan,
            "ci95_upper": np.nan,
        }

    ci_lower, ci_upper = _confidence_interval_mean(
        values
    )

    return {
        "n": int(values.size),
        "mean": float(values.mean()),
        "median": float(values.median()),
        "sd": float(values.std(ddof=1)),
        "q1": float(values.quantile(0.25)),
        "q3": float(values.quantile(0.75)),
        "ci95_lower": ci_lower,
        "ci95_upper": ci_upper,
    }


# ============================================================
# 3. Prepare similarity data
# ============================================================

def prepare_similarity_data(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """
    Prepare the similarity-analysis subset.

    Only question responses with a valid question-level
    mean distractor similarity are retained.
    """

    required_columns = [
        "question_type",
        "difficulty",
        "mean_distractor_similarity",
    ]

    missing = [
        column
        for column in required_columns
        if column not in dataframe.columns
    ]

    if missing:
        raise ValueError(
            "Missing required similarity-analysis columns: "
            + ", ".join(missing)
        )

    result = dataframe.loc[
        dataframe["question_type"].isin(
            SIMILARITY_QUESTION_TYPES
        )
    ].copy()

    result["mean_distractor_similarity"] = pd.to_numeric(
        result["mean_distractor_similarity"],
        errors="coerce",
    )

    result = result.dropna(
        subset=[
            "difficulty",
            "mean_distractor_similarity",
        ]
    )

    result = result.loc[
        result["difficulty"].isin(
            DIFFICULTY_ORDER
        )
    ].copy()

    return result


# ============================================================
# 4. Similarity descriptive statistics
# ============================================================

def similarity_descriptive_statistics(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """Return descriptive statistics by question type and difficulty."""

    data = prepare_similarity_data(
        dataframe
    )

    rows = []

    for question_type in SIMILARITY_QUESTION_TYPES:
        for difficulty in DIFFICULTY_ORDER:

            values = data.loc[
                (
                    data["question_type"]
                    == question_type
                )
                & (
                    data["difficulty"]
                    == difficulty
                ),
                "mean_distractor_similarity",
            ]

            row = {
                "question_type": question_type,
                "difficulty": difficulty,
            }

            row.update(
                _descriptive_statistics(values)
            )

            rows.append(row)

    return pd.DataFrame(rows)


# ============================================================
# 5. Distribution diagnostics
# ============================================================

def similarity_normality_tests(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """Run Shapiro-Wilk tests for every similarity group."""

    data = prepare_similarity_data(
        dataframe
    )

    rows = []

    for question_type in SIMILARITY_QUESTION_TYPES:
        for difficulty in DIFFICULTY_ORDER:

            values = data.loc[
                (
                    data["question_type"]
                    == question_type
                )
                & (
                    data["difficulty"]
                    == difficulty
                ),
                "mean_distractor_similarity",
            ]

            statistic, p_value = _safe_shapiro(
                values
            )

            rows.append(
                {
                    "question_type": question_type,
                    "difficulty": difficulty,
                    "n": int(values.notna().sum()),
                    "shapiro_w": statistic,
                    "p_value": p_value,
                    "normality_rejected": (
                        bool(p_value < PRIMARY_ALPHA)
                        if not np.isnan(p_value)
                        else np.nan
                    ),
                }
            )

    return pd.DataFrame(rows)


# ============================================================
# 6. Levene / Brown-Forsythe
# ============================================================

def similarity_variance_tests(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """
    Run median-centered Levene tests.

    Centering on the median gives the Brown-Forsythe
    version, which is appropriate for skewed data.
    """

    data = prepare_similarity_data(
        dataframe
    )

    rows = []

    for question_type in SIMILARITY_QUESTION_TYPES:

        groups = []

        for difficulty in DIFFICULTY_ORDER:
            values = data.loc[
                (
                    data["question_type"]
                    == question_type
                )
                & (
                    data["difficulty"]
                    == difficulty
                ),
                "mean_distractor_similarity",
            ].dropna()

            groups.append(values)

        if any(len(group) < 2 for group in groups):
            statistic = np.nan
            p_value = np.nan
        else:
            statistic, p_value = stats.levene(
                *groups,
                center="median",
            )

        rows.append(
            {
                "question_type": question_type,
                "levene_statistic": statistic,
                "p_value": p_value,
                "equal_variance_not_rejected": (
                    bool(p_value >= PRIMARY_ALPHA)
                    if not np.isnan(p_value)
                    else np.nan
                ),
            }
        )

    return pd.DataFrame(rows)


# ============================================================
# 7. Effect sizes
# ============================================================

def _omega_squared(
    groups: list[pd.Series],
) -> float:
    """Calculate omega-squared for a one-way design."""

    groups = [
        group.dropna()
        for group in groups
    ]

    groups = [
        group
        for group in groups
        if len(group) > 0
    ]

    if len(groups) < 2:
        return np.nan

    all_values = pd.concat(
        groups,
        ignore_index=True,
    )

    grand_mean = all_values.mean()

    between_ss = sum(
        len(group)
        * (group.mean() - grand_mean) ** 2
        for group in groups
    )

    within_ss = sum(
        ((group - group.mean()) ** 2).sum()
        for group in groups
    )

    k = len(groups)
    n = len(all_values)

    ms_within = within_ss / (n - k)

    total_ss = between_ss + within_ss

    if total_ss == 0:
        return 0.0

    omega_squared = (
        between_ss
        - (k - 1) * ms_within
    ) / (
        total_ss + ms_within
    )

    return float(
        max(0.0, omega_squared)
    )


def _epsilon_squared(
    statistic: float,
    n: int,
    k: int,
) -> float:
    """Calculate epsilon-squared for Kruskal-Wallis."""

    if n <= k:
        return np.nan

    return float(
        max(
            0.0,
            (
                statistic
                - k
                + 1
            )
            / (
                n - k
            ),
        )
    )


# ============================================================
# 8. Primary similarity tests
# ============================================================

def similarity_omnibus_tests(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """
    Run the primary omnibus tests.

    Decision rule:
        - equal variances -> classical ANOVA
        - unequal variances -> Welch ANOVA

    Kruskal-Wallis is also reported as a
    nonparametric sensitivity analysis.
    """

    data = prepare_similarity_data(
        dataframe
    )

    variance_results = similarity_variance_tests(
        data
    )

    rows = []

    for question_type in SIMILARITY_QUESTION_TYPES:

        groups = []

        for difficulty in DIFFICULTY_ORDER:
            values = data.loc[
                (
                    data["question_type"]
                    == question_type
                )
                & (
                    data["difficulty"]
                    == difficulty
                ),
                "mean_distractor_similarity",
            ].dropna()

            groups.append(values)

        variance_row = variance_results.loc[
            variance_results["question_type"]
            == question_type
        ].iloc[0]

        equal_variance = bool(
            variance_row[
                "equal_variance_not_rejected"
            ]
        )

        if equal_variance:
            anova_result = anova_oneway(
                groups,
                use_var="equal",
            )

            primary_test = "One-way ANOVA"

        else:
            anova_result = anova_oneway(
                groups,
                use_var="unequal",
            )

            primary_test = "Welch ANOVA"

        kw_statistic, kw_p_value = (
            stats.kruskal(*groups)
        )

        omega_squared = _omega_squared(
            groups
        )

        total_n = sum(
            len(group)
            for group in groups
        )

        epsilon_squared = _epsilon_squared(
            kw_statistic,
            total_n,
            len(groups),
        )

        means = [
            group.mean()
            if not group.empty
            else np.nan
            for group in groups
        ]

        rows.append(
            {
                "question_type": question_type,
                "primary_test": primary_test,
                "primary_statistic": float(
                    anova_result.statistic
                ),
                "primary_p_value": float(
                    anova_result.pvalue
                ),
                "p_value_kruskal": float(
                    kw_p_value
                ),
                "kruskal_statistic": float(
                    kw_statistic
                ),
                "omega_squared": omega_squared,
                "epsilon_squared": epsilon_squared,
                "easy_mean": means[0],
                "medium_mean": means[1],
                "hard_mean": means[2],
                "monotonic_easy_medium_hard": (
                    means[0]
                    < means[1]
                    < means[2]
                ),
            }
        )

    result = pd.DataFrame(rows)

    if not result.empty:
        result["p_value_fdr"] = multipletests(
            result["primary_p_value"],
            method="fdr_bh",
        )[1]

        result["significant_fdr"] = (
            result["p_value_fdr"]
            < PRIMARY_ALPHA
        )

    return result


# ============================================================
# 9. Pairwise post-hoc tests
# ============================================================

def similarity_pairwise_posthoc(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """
    Run pairwise Welch t-tests with Holm correction.
    """

    data = prepare_similarity_data(
        dataframe
    )

    pairs = [
        ("easy", "medium"),
        ("easy", "hard"),
        ("medium", "hard"),
    ]

    rows = []

    for question_type in SIMILARITY_QUESTION_TYPES:

        raw_p_values = []

        temporary_rows = []

        for difficulty_a, difficulty_b in pairs:

            group_a = data.loc[
                (
                    data["question_type"]
                    == question_type
                )
                & (
                    data["difficulty"]
                    == difficulty_a
                ),
                "mean_distractor_similarity",
            ].dropna()

            group_b = data.loc[
                (
                    data["question_type"]
                    == question_type
                )
                & (
                    data["difficulty"]
                    == difficulty_b
                ),
                "mean_distractor_similarity",
            ].dropna()

            if (
                len(group_a) < 2
                or len(group_b) < 2
            ):
                statistic = np.nan
                p_value = np.nan
            else:
                statistic, p_value = (
                    stats.ttest_ind(
                        group_a,
                        group_b,
                        equal_var=False,
                    )
                )

            raw_p_values.append(
                p_value
            )

            temporary_rows.append(
                {
                    "question_type": question_type,
                    "comparison": (
                        f"{difficulty_a} vs {difficulty_b}"
                    ),
                    "difficulty_a": difficulty_a,
                    "difficulty_b": difficulty_b,
                    "t_statistic": statistic,
                    "raw_p_value": p_value,
                }
            )

        valid_indices = [
            index
            for index, value
            in enumerate(raw_p_values)
            if not np.isnan(value)
        ]

        adjusted_values = np.full(
            len(raw_p_values),
            np.nan,
        )

        if valid_indices:
            adjusted_values[
                valid_indices
            ] = multipletests(
                [
                    raw_p_values[index]
                    for index in valid_indices
                ],
                method="holm",
            )[1]

        for index, row in enumerate(
            temporary_rows
        ):
            row["p_value_holm"] = (
                adjusted_values[index]
            )

            row["significant_holm"] = (
                bool(
                    adjusted_values[index]
                    < PRIMARY_ALPHA
                )
                if not np.isnan(
                    adjusted_values[index]
                )
                else np.nan
            )

            rows.append(row)

    return pd.DataFrame(rows)


# ============================================================
# 10. Similarity calibration
# ============================================================

def similarity_calibration_analysis(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """
    Compare observed mean similarity with intended
    similarity targets.
    """

    data = prepare_similarity_data(
        dataframe
    )

    target_column = (
        "difficulty_target_similarity"
    )

    if target_column not in data.columns:
        return pd.DataFrame()

    rows = []

    for question_type in SIMILARITY_QUESTION_TYPES:
        for difficulty in DIFFICULTY_ORDER:

            subset = data.loc[
                (
                    data["question_type"]
                    == question_type
                )
                & (
                    data["difficulty"]
                    == difficulty
                )
            ].copy()

            if subset.empty:
                continue

            target = pd.to_numeric(
                subset[
                    target_column
                ],
                errors="coerce",
            ).dropna()

            observed = pd.to_numeric(
                subset[
                    "mean_distractor_similarity"
                ],
                errors="coerce",
            )

            valid = pd.concat(
                [
                    target.reset_index(drop=True),
                    observed.reset_index(drop=True),
                ],
                axis=1,
            ).dropna()

            if valid.empty:
                continue

            target_mean = valid.iloc[:, 0].mean()
            observed_mean = valid.iloc[:, 1].mean()

            mean_error = (
                observed_mean
                - target_mean
            )

            absolute_error = abs(
                mean_error
            )

            if (
                "similarity_calibration_tolerance"
                in subset.columns
            ):
                tolerance = pd.to_numeric(
                    subset[
                        "similarity_calibration_tolerance"
                    ],
                    errors="coerce",
                ).dropna()

                tolerance_value = (
                    tolerance.mean()
                    if not tolerance.empty
                    else np.nan
                )
            else:
                tolerance_value = np.nan

            rows.append(
                {
                    "question_type": question_type,
                    "difficulty": difficulty,
                    "n": len(valid),
                    "observed_mean": observed_mean,
                    "target_similarity": target_mean,
                    "mean_error": mean_error,
                    "absolute_mean_error": absolute_error,
                    "within_tolerance": (
                        absolute_error
                        <= tolerance_value
                        if not np.isnan(
                            tolerance_value
                        )
                        else np.nan
                    ),
                    "tolerance": tolerance_value,
                }
            )

    return pd.DataFrame(rows)


# ============================================================
# 11. Target-country sensitivity
# ============================================================

def similarity_country_sensitivity(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """
    Repeat the primary similarity analysis after first
    aggregating each country equally.

    This addresses repeated target-country appearances.

    The country-level mean is the unit entering the
    sensitivity test.
    """

    data = prepare_similarity_data(
        dataframe
    )

    if "target_country" not in data.columns:
        return pd.DataFrame()

    data = data.dropna(
        subset=["target_country"]
    )

    country_means = (
        data.groupby(
            [
                "question_type",
                "difficulty",
                "target_country",
            ],
            as_index=False,
        )[
            "mean_distractor_similarity"
        ]
        .mean()
    )

    rows = []

    for question_type in SIMILARITY_QUESTION_TYPES:

        groups = []

        for difficulty in DIFFICULTY_ORDER:

            values = country_means.loc[
                (
                    country_means[
                        "question_type"
                    ]
                    == question_type
                )
                & (
                    country_means[
                        "difficulty"
                    ]
                    == difficulty
                ),
                "mean_distractor_similarity",
            ].dropna()

            groups.append(values)

        if any(
            len(group) < 2
            for group in groups
        ):
            continue

        result = anova_oneway(
            groups,
            use_var="unequal",
        )

        rows.append(
            {
                "question_type": question_type,
                "test": "Country-level Welch ANOVA",
                "statistic": float(
                    result.statistic
                ),
                "p_value": float(
                    result.pvalue
                ),
                "easy_n": len(groups[0]),
                "medium_n": len(groups[1]),
                "hard_n": len(groups[2]),
            }
        )

    return pd.DataFrame(rows)


# ============================================================
# 12. Ranking preparation
# ============================================================

def prepare_ranking_data(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """
    Prepare ranking-question data.

    The primary ranking difficulty metric is the nearest
    distractor log-distance from the correct numerical value.

    Larger distance = easier.
    Smaller distance = harder.
    """

    result = dataframe.loc[
        dataframe["question_type"].isin(
            RANKING_QUESTION_TYPES
        )
    ].copy()

    log_distance_columns = [
        f"option_{i}_log_distance_from_correct"
        for i in range(1, 5)
    ]

    missing = [
        column
        for column in log_distance_columns
        if column not in result.columns
    ]

    if missing:
        raise ValueError(
            "Missing ranking diagnostic columns: "
            + ", ".join(missing)
        )

    for column in log_distance_columns:
        result[column] = pd.to_numeric(
            result[column],
            errors="coerce",
        )

    # Correct option must not be used as a distractor.
    # Therefore only incorrect options contribute to the
    # nearest-distractor metric.
    def nearest_distractor(row: pd.Series) -> float:
        distances = []

        correct_option = row.get(
            "correct_option_number"
        )

        for option_number in range(1, 5):

            if (
                pd.notna(correct_option)
                and int(correct_option)
                == option_number
            ):
                continue

            value = row[
                f"option_{option_number}_log_distance_from_correct"
            ]

            if pd.notna(value):
                distances.append(
                    float(value)
                )

        if not distances:
            return np.nan

        return min(distances)

    result[
        "nearest_distractor_log_distance"
    ] = result.apply(
        nearest_distractor,
        axis=1,
    )

    result = result.dropna(
        subset=[
            "difficulty",
            "nearest_distractor_log_distance",
        ]
    )

    result = result.loc[
        result["difficulty"].isin(
            DIFFICULTY_ORDER
        )
    ].copy()

    return result


# ============================================================
# 13. Ranking descriptive statistics
# ============================================================

def ranking_descriptive_statistics(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """Return ranking descriptive statistics."""

    data = prepare_ranking_data(
        dataframe
    )

    rows = []

    for question_type in RANKING_QUESTION_TYPES:
        for difficulty in DIFFICULTY_ORDER:

            values = data.loc[
                (
                    data["question_type"]
                    == question_type
                )
                & (
                    data["difficulty"]
                    == difficulty
                ),
                "nearest_distractor_log_distance",
            ]

            row = {
                "question_type": question_type,
                "difficulty": difficulty,
            }

            row.update(
                _descriptive_statistics(values)
            )

            rows.append(row)

    return pd.DataFrame(rows)


# ============================================================
# 14. Ranking normality
# ============================================================

def ranking_normality_tests(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """Run Shapiro-Wilk tests for ranking groups."""

    data = prepare_ranking_data(
        dataframe
    )

    rows = []

    for question_type in RANKING_QUESTION_TYPES:
        for difficulty in DIFFICULTY_ORDER:

            values = data.loc[
                (
                    data["question_type"]
                    == question_type
                )
                & (
                    data["difficulty"]
                    == difficulty
                ),
                "nearest_distractor_log_distance",
            ]

            statistic, p_value = _safe_shapiro(
                values
            )

            rows.append(
                {
                    "question_type": question_type,
                    "difficulty": difficulty,
                    "n": len(values),
                    "shapiro_w": statistic,
                    "p_value": p_value,
                    "normality_rejected": (
                        bool(
                            p_value
                            < PRIMARY_ALPHA
                        )
                        if not np.isnan(
                            p_value
                        )
                        else np.nan
                    ),
                }
            )

    return pd.DataFrame(rows)


# ============================================================
# 15. Ranking variance tests
# ============================================================

def ranking_variance_tests(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """Run median-centered Levene tests for ranking metrics."""

    data = prepare_ranking_data(
        dataframe
    )

    rows = []

    for question_type in RANKING_QUESTION_TYPES:

        groups = []

        for difficulty in DIFFICULTY_ORDER:

            values = data.loc[
                (
                    data["question_type"]
                    == question_type
                )
                & (
                    data["difficulty"]
                    == difficulty
                ),
                "nearest_distractor_log_distance",
            ].dropna()

            groups.append(values)

        if any(
            len(group) < 2
            for group in groups
        ):
            statistic = np.nan
            p_value = np.nan
        else:
            statistic, p_value = stats.levene(
                *groups,
                center="median",
            )

        rows.append(
            {
                "question_type": question_type,
                "levene_statistic": statistic,
                "p_value": p_value,
                "equal_variance_not_rejected": (
                    bool(
                        p_value
                        >= PRIMARY_ALPHA
                    )
                    if not np.isnan(
                        p_value
                    )
                    else np.nan
                ),
            }
        )

    return pd.DataFrame(rows)


# ============================================================
# 16. Ranking omnibus tests
# ============================================================

def ranking_omnibus_tests(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """
    Run primary ranking omnibus tests.

    Equal variance:
        classical ANOVA

    Unequal variance:
        Welch ANOVA

    Kruskal-Wallis:
        sensitivity analysis
    """

    data = prepare_ranking_data(
        dataframe
    )

    variance_results = ranking_variance_tests(
        data
    )

    rows = []

    for question_type in RANKING_QUESTION_TYPES:

        groups = []

        for difficulty in DIFFICULTY_ORDER:

            values = data.loc[
                (
                    data["question_type"]
                    == question_type
                )
                & (
                    data["difficulty"]
                    == difficulty
                ),
                "nearest_distractor_log_distance",
            ].dropna()

            groups.append(values)

        variance_row = variance_results.loc[
            variance_results[
                "question_type"
            ]
            == question_type
        ].iloc[0]

        equal_variance = bool(
            variance_row[
                "equal_variance_not_rejected"
            ]
        )

        if equal_variance:
            result = anova_oneway(
                groups,
                use_var="equal",
            )

            primary_test = "One-way ANOVA"

        else:
            result = anova_oneway(
                groups,
                use_var="unequal",
            )

            primary_test = "Welch ANOVA"

        kw_statistic, kw_p_value = (
            stats.kruskal(*groups)
        )

        omega_squared = _omega_squared(
            groups
        )

        total_n = sum(
            len(group)
            for group in groups
        )

        epsilon_squared = _epsilon_squared(
            kw_statistic,
            total_n,
            len(groups),
        )

        means = [
            group.mean()
            if not group.empty
            else np.nan
            for group in groups
        ]

        rows.append(
            {
                "question_type": question_type,
                "primary_test": primary_test,
                "primary_statistic": float(
                    result.statistic
                ),
                "primary_p_value": float(
                    result.pvalue
                ),
                "kruskal_statistic": float(
                    kw_statistic
                ),
                "p_value_kruskal": float(
                    kw_p_value
                ),
                "omega_squared": omega_squared,
                "epsilon_squared": epsilon_squared,
                "easy_mean": means[0],
                "medium_mean": means[1],
                "hard_mean": means[2],
                "monotonic_easy_medium_hard": (
                    means[0]
                    > means[1]
                    > means[2]
                ),
            }
        )

    result = pd.DataFrame(rows)

    if not result.empty:
        result["p_value_fdr"] = multipletests(
            result["primary_p_value"],
            method="fdr_bh",
        )[1]

        result["significant_fdr"] = (
            result["p_value_fdr"]
            < PRIMARY_ALPHA
        )

    return result


# ============================================================
# 17. Ranking post-hoc
# ============================================================

def ranking_pairwise_posthoc(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """Run Holm-adjusted pairwise Welch t-tests."""

    data = prepare_ranking_data(
        dataframe
    )

    pairs = [
        ("easy", "medium"),
        ("easy", "hard"),
        ("medium", "hard"),
    ]

    rows = []

    for question_type in RANKING_QUESTION_TYPES:

        temporary_rows = []
        raw_p_values = []

        for difficulty_a, difficulty_b in pairs:

            group_a = data.loc[
                (
                    data["question_type"]
                    == question_type
                )
                & (
                    data["difficulty"]
                    == difficulty_a
                ),
                "nearest_distractor_log_distance",
            ].dropna()

            group_b = data.loc[
                (
                    data["question_type"]
                    == question_type
                )
                & (
                    data["difficulty"]
                    == difficulty_b
                ),
                "nearest_distractor_log_distance",
            ].dropna()

            if (
                len(group_a) < 2
                or len(group_b) < 2
            ):
                statistic = np.nan
                p_value = np.nan
            else:
                statistic, p_value = (
                    stats.ttest_ind(
                        group_a,
                        group_b,
                        equal_var=False,
                    )
                )

            raw_p_values.append(
                p_value
            )

            temporary_rows.append(
                {
                    "question_type": question_type,
                    "comparison": (
                        f"{difficulty_a} vs {difficulty_b}"
                    ),
                    "t_statistic": statistic,
                    "raw_p_value": p_value,
                }
            )

        valid_indices = [
            index
            for index, value
            in enumerate(raw_p_values)
            if not np.isnan(value)
        ]

        adjusted = np.full(
            len(raw_p_values),
            np.nan,
        )

        if valid_indices:
            adjusted[
                valid_indices
            ] = multipletests(
                [
                    raw_p_values[index]
                    for index in valid_indices
                ],
                method="holm",
            )[1]

        for index, row in enumerate(
            temporary_rows
        ):
            row["p_value_holm"] = (
                adjusted[index]
            )

            row["significant_holm"] = (
                bool(
                    adjusted[index]
                    < PRIMARY_ALPHA
                )
                if not np.isnan(
                    adjusted[index]
                )
                else np.nan
            )

            rows.append(row)

    return pd.DataFrame(rows)


# ============================================================
# 18. Human-response analysis
# ============================================================

def human_response_summary(
    dataframe: pd.DataFrame,
) -> dict[str, Any]:
    """
    Summarize actual player performance.

    This is deliberately separate from algorithmic difficulty
    validation.
    """

    if dataframe.empty:
        return {
            "answered_questions": 0,
            "unique_sessions": 0,
            "unique_players": 0,
            "accuracy_percentage": np.nan,
            "mean_response_time_seconds": np.nan,
            "median_response_time_seconds": np.nan,
            "weighted_percentage": np.nan,
        }

    accuracy = pd.to_numeric(
        dataframe["is_correct"],
        errors="coerce",
    )

    response_times = pd.to_numeric(
        dataframe["response_time_seconds"],
        errors="coerce",
    )

    weighted_points = pd.to_numeric(
        dataframe["weighted_points"],
        errors="coerce",
    )

    maximum_weight = pd.to_numeric(
        dataframe["difficulty_weight"],
        errors="coerce",
    )

    maximum_weight_sum = (
        maximum_weight.sum()
    )

    weighted_percentage = (
        100.0
        * weighted_points.sum()
        / maximum_weight_sum
        if maximum_weight_sum > 0
        else np.nan
    )

    return {
        "answered_questions": len(dataframe),
        "unique_sessions": (
            dataframe["session_id"]
            .nunique()
            if "session_id"
            in dataframe.columns
            else 0
        ),
        "unique_players": (
            dataframe["player_name"]
            .nunique()
            if "player_name"
            in dataframe.columns
            else 0
        ),
        "accuracy_percentage": (
            100.0 * accuracy.mean()
            if accuracy.notna().any()
            else np.nan
        ),
        "mean_response_time_seconds": (
            response_times.mean()
            if response_times.notna().any()
            else np.nan
        ),
        "median_response_time_seconds": (
            response_times.median()
            if response_times.notna().any()
            else np.nan
        ),
        "weighted_percentage": weighted_percentage,
    }


def human_performance_by_difficulty(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate human accuracy and response time by difficulty."""

    rows = []

    for difficulty in DIFFICULTY_ORDER:

        subset = dataframe.loc[
            dataframe["difficulty"]
            == difficulty
        ]

        if subset.empty:
            continue

        accuracy = pd.to_numeric(
            subset["is_correct"],
            errors="coerce",
        )

        response_time = pd.to_numeric(
            subset["response_time_seconds"],
            errors="coerce",
        )

        rows.append(
            {
                "difficulty": difficulty,
                "n": len(subset),
                "accuracy_percentage": (
                    100.0
                    * accuracy.mean()
                ),
                "mean_response_time_seconds": (
                    response_time.mean()
                ),
                "median_response_time_seconds": (
                    response_time.median()
                ),
            }
        )

    return pd.DataFrame(rows)


# ============================================================
# 19. Full analysis runner
# ============================================================

def run_full_empirical_analysis(
    dataframe: pd.DataFrame,
) -> dict[str, pd.DataFrame | dict[str, Any]]:
    """
    Run all empirical analyses supported by the current
    dataset.

    The returned dictionary is intended to be consumed by
    the Streamlit Analysis tab.
    """

    return {
        # Human performance
        "human_summary": human_response_summary(
            dataframe
        ),
        "human_by_difficulty": (
            human_performance_by_difficulty(
                dataframe
            )
        ),

        # Similarity analysis
        "similarity_descriptive": (
            similarity_descriptive_statistics(
                dataframe
            )
        ),
        "similarity_normality": (
            similarity_normality_tests(
                dataframe
            )
        ),
        "similarity_variance": (
            similarity_variance_tests(
                dataframe
            )
        ),
        "similarity_omnibus": (
            similarity_omnibus_tests(
                dataframe
            )
        ),
        "similarity_posthoc": (
            similarity_pairwise_posthoc(
                dataframe
            )
        ),
        "similarity_calibration": (
            similarity_calibration_analysis(
                dataframe
            )
        ),
        "similarity_country_sensitivity": (
            similarity_country_sensitivity(
                dataframe
            )
        ),

        # Ranking analysis
        "ranking_descriptive": (
            ranking_descriptive_statistics(
                dataframe
            )
        ),
        "ranking_normality": (
            ranking_normality_tests(
                dataframe
            )
        ),
        "ranking_variance": (
            ranking_variance_tests(
                dataframe
            )
        ),
        "ranking_omnibus": (
            ranking_omnibus_tests(
                dataframe
            )
        ),
        "ranking_posthoc": (
            ranking_pairwise_posthoc(
                dataframe
            )
        ),
    }