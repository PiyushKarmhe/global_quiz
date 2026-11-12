"""
Statistical analysis for the Around the Globe Quiz.

This module contains reusable, UI-independent functions for:

1. Algorithmic question-generation validation
   - data quality
   - similarity-based difficulty
   - ranking-based difficulty
   - calibration
   - effect sizes
   - multiple-testing correction
   - post-hoc comparisons

2. Human-response analysis
   - descriptive performance
   - difficulty performance
   - question-type performance
   - exploratory hypothesis tests
   - item-level analysis

The Streamlit UI should call these functions but should not contain
statistical logic itself.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.formula.api import ols
from statsmodels.stats import multitest
from statsmodels.stats import anova as sm_anova
from statsmodels.stats.proportion import proportion_confint
import statsmodels.stats.oneway as sm_oneway


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = PROJECT_ROOT / "reports"

STATISTICAL_DATASET_PATH = (
    REPORTS_DIR / "statistical_question_dataset.csv"
)

STATISTICAL_SUMMARY_PATH = (
    REPORTS_DIR / "statistical_question_dataset_summary.csv"
)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DIFFICULTIES = ["easy", "medium", "hard"]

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

ALL_QUESTION_TYPES = (
    SIMILARITY_QUESTION_TYPES + RANKING_QUESTION_TYPES
)

SIMILARITY_TARGETS = {
    "easy": 0.15,
    "medium": 0.50,
    "hard": 0.85,
}

CALIBRATION_TOLERANCE = 0.10


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def _numeric(series: pd.Series) -> pd.Series:
    """Convert a pandas Series to numeric values safely."""
    return pd.to_numeric(series, errors="coerce")


def _safe_float(value) -> float | None:
    """Convert a value to float, returning None for invalid values."""
    if value is None or pd.isna(value):
        return None

    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _format_p_value(value: float | None) -> str:
    """Return a readable statistical p-value."""
    if value is None or pd.isna(value):
        return "—"

    value = float(value)

    if value < 0.001:
        return f"{value:.2e}"

    return f"{value:.4f}"


def _group_values(
    df: pd.DataFrame,
    value_column: str,
    question_type: str,
) -> list[pd.Series]:
    """Return Easy, Medium and Hard groups for one question type."""
    groups = []

    for difficulty in DIFFICULTIES:
        values = _numeric(
            df.loc[
                (df["question_type"] == question_type)
                & (df["requested_difficulty"] == difficulty),
                value_column,
            ]
        ).dropna()

        groups.append(values)

    return groups


def _classical_anova_effect_sizes(
    df: pd.DataFrame,
    value_column: str,
    question_type: str,
) -> dict:
    """
    Calculate eta-squared and omega-squared using classical one-way ANOVA.
    """
    subset = df[
        (df["question_type"] == question_type)
        & df[value_column].notna()
    ].copy()

    if len(subset) < 3:
        return {
            "eta_squared": np.nan,
            "omega_squared": np.nan,
        }

    model = ols(
        f"{value_column} ~ C(requested_difficulty)",
        data=subset,
    ).fit()

    table = sm_anova.anova_lm(model, typ=2)

    ss_between = table.loc[
        "C(requested_difficulty)",
        "sum_sq",
    ]

    ss_error = table.loc[
        "Residual",
        "sum_sq",
    ]

    df_between = table.loc[
        "C(requested_difficulty)",
        "df",
    ]

    df_error = table.loc[
        "Residual",
        "df",
    ]

    ms_error = ss_error / df_error
    ss_total = table["sum_sq"].sum()

    eta_squared = ss_between / ss_total

    omega_squared = (
        ss_between - df_between * ms_error
    ) / (
        ss_total + ms_error
    )

    return {
        "eta_squared": eta_squared,
        "omega_squared": omega_squared,
    }


def _epsilon_squared(
    h_statistic: float,
    n: int,
    k: int,
) -> float:
    """Calculate Kruskal-Wallis epsilon squared."""
    if n <= k:
        return np.nan

    return (
        h_statistic - k + 1
    ) / (
        n - k
    )


# ---------------------------------------------------------------------------
# Dataset loading
# ---------------------------------------------------------------------------

def load_statistical_dataset(
    path: Path | None = None,
) -> pd.DataFrame:
    """
    Load the generated statistical question dataset.

    The expected dataset contains 7,800 generated questions.
    """
    dataset_path = path or STATISTICAL_DATASET_PATH

    if not dataset_path.exists():
        raise FileNotFoundError(
            f"Statistical dataset not found: {dataset_path}"
        )

    df = pd.read_csv(
        dataset_path,
        low_memory=False,
    )

    return df


def load_statistical_summary(
    path: Path | None = None,
) -> pd.DataFrame:
    """Load the precomputed statistical dataset summary."""
    summary_path = path or STATISTICAL_SUMMARY_PATH

    if not summary_path.exists():
        return pd.DataFrame()

    return pd.read_csv(summary_path)


# ---------------------------------------------------------------------------
# Data quality
# ---------------------------------------------------------------------------

def get_data_quality_summary(
    df: pd.DataFrame,
) -> dict:
    """Return high-level validation metrics for the generated dataset."""

    cell_counts = (
        df.groupby(
            ["question_type", "requested_difficulty"]
        )
        .size()
    )

    target_country_series = df["target_country_name"]

    resolution_counts = (
        df["target_country_resolution_status"]
        .value_counts(dropna=False)
    )

    duplicate_question_ids = int(
        df["experiment_question_id"].duplicated().sum()
    )

    duplicate_generator_ids = int(
        df["generator_question_id"].duplicated().sum()
    )

    return {
        "rows": int(len(df)),
        "columns": int(len(df.columns)),
        "question_types": int(df["question_type"].nunique()),
        "difficulty_levels": int(
            df["requested_difficulty"].nunique()
        ),
        "expected_cell_count": 200,
        "all_cells_have_200": bool(
            (cell_counts == 200).all()
        ),
        "difficulty_label_match_rate": float(
            df["difficulty_label_match"].mean()
        ),
        "resolved_targets": int(
            (df["target_country_resolution_status"] == "resolved").sum()
        ),
        "unresolved_targets": int(
            (df["target_country_resolution_status"] != "resolved").sum()
        ),
        "target_resolution_rate": float(
            (
                df["target_country_resolution_status"]
                == "resolved"
            ).mean()
        ),
        "unique_target_countries": int(
            target_country_series.dropna().nunique()
        ),
        "missing_target_country": int(
            target_country_series.isna().sum()
        ),
        "duplicate_question_ids": duplicate_question_ids,
        "duplicate_generator_ids": duplicate_generator_ids,
        "valid_similarity_questions": int(
            df["mean_distractor_similarity"].notna().sum()
        ),
        "similarity_target_achieved": int(
            (
                df["similarity_target_achieved"]
                == True
            ).sum()
        ),
        "similarity_target_not_achieved": int(
            (
                df["similarity_target_achieved"]
                == False
            ).sum()
        ),
        "resolution_counts": resolution_counts.to_dict(),
    }


def get_cell_counts(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """Return question counts by question type and difficulty."""
    return (
        df.groupby(
            ["question_type", "requested_difficulty"]
        )
        .size()
        .reset_index(name="n")
    )


# ---------------------------------------------------------------------------
# Similarity-based analysis
# ---------------------------------------------------------------------------

def get_similarity_descriptive_statistics(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate descriptive statistics for similarity-based questions."""

    subset = df[
        df["question_type"].isin(
            SIMILARITY_QUESTION_TYPES
        )
    ].copy()

    subset["mean_distractor_similarity"] = _numeric(
        subset["mean_distractor_similarity"]
    )

    result = (
        subset
        .dropna(
            subset=[
                "mean_distractor_similarity"
            ]
        )
        .groupby(
            [
                "question_type",
                "requested_difficulty",
            ]
        )[
            "mean_distractor_similarity"
        ]
        .agg(
            n="count",
            mean="mean",
            median="median",
            sd="std",
        )
        .reset_index()
    )

    return result


def get_similarity_omnibus_results(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calculate Levene/Brown-Forsythe, ANOVA/Welch and
    Kruskal-Wallis results for each similarity question type.
    """

    rows = []

    for question_type in SIMILARITY_QUESTION_TYPES:
        groups = _group_values(
            df,
            "mean_distractor_similarity",
            question_type,
        )

        if any(len(group) == 0 for group in groups):
            continue

        levene_stat, levene_p = stats.levene(
            *groups,
            center="median",
        )

        classical_model = ols(
            "mean_distractor_similarity ~ "
            "C(requested_difficulty)",
            data=df[
                (df["question_type"] == question_type)
                & df["mean_distractor_similarity"].notna()
            ],
        ).fit()

        anova_table = sm_anova.anova_lm(
            classical_model,
            typ=2,
        )

        anova_p = float(
            anova_table.loc[
                "C(requested_difficulty)",
                "PR(>F)",
            ]
        )

        welch = sm_oneway.anova_oneway(
            groups,
            use_var="unequal",
        )

        kruskal_h, kruskal_p = stats.kruskal(
            *groups
        )

        primary_test = (
            "One-way ANOVA"
            if levene_p >= 0.05
            else "Welch ANOVA"
        )

        primary_p = (
            anova_p
            if levene_p >= 0.05
            else float(welch.pvalue)
        )

        effect_sizes = _classical_anova_effect_sizes(
            df,
            "mean_distractor_similarity",
            question_type,
        )

        epsilon = _epsilon_squared(
            kruskal_h,
            sum(len(group) for group in groups),
            3,
        )

        rows.append(
            {
                "question_type": question_type,
                "levene_statistic": levene_stat,
                "levene_p_value": levene_p,
                "equal_variance_assumption": (
                    levene_p >= 0.05
                ),
                "anova_p_value": anova_p,
                "welch_statistic": float(
                    welch.statistic
                ),
                "welch_p_value": float(
                    welch.pvalue
                ),
                "kruskal_h": float(
                    kruskal_h
                ),
                "kruskal_p_value": float(
                    kruskal_p
                ),
                "primary_test": primary_test,
                "primary_p_value": primary_p,
                "eta_squared": effect_sizes[
                    "eta_squared"
                ],
                "omega_squared": effect_sizes[
                    "omega_squared"
                ],
                "epsilon_squared": epsilon,
            }
        )

    result = pd.DataFrame(rows)

    if not result.empty:
        rejected, adjusted, _, _ = (
            multitest.multipletests(
                result["primary_p_value"],
                alpha=0.05,
                method="fdr_bh",
            )
        )

        result["p_value_fdr"] = adjusted
        result["significant_fdr"] = rejected

    return result


def get_similarity_posthoc_results(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calculate pairwise Welch t-tests with Holm correction
    within each similarity question type.
    """

    rows = []

    comparisons = [
        ("easy", "medium"),
        ("easy", "hard"),
        ("medium", "hard"),
    ]

    for question_type in SIMILARITY_QUESTION_TYPES:
        subset = df[
            (df["question_type"] == question_type)
            & df["mean_distractor_similarity"].notna()
        ]

        raw_p_values = []

        temporary_rows = []

        for difficulty_a, difficulty_b in comparisons:
            group_a = _numeric(
                subset.loc[
                    subset["requested_difficulty"]
                    == difficulty_a,
                    "mean_distractor_similarity",
                ]
            ).dropna()

            group_b = _numeric(
                subset.loc[
                    subset["requested_difficulty"]
                    == difficulty_b,
                    "mean_distractor_similarity",
                ]
            ).dropna()

            test = stats.ttest_ind(
                group_a,
                group_b,
                equal_var=False,
            )

            raw_p_values.append(
                test.pvalue
            )

            temporary_rows.append(
                {
                    "question_type": question_type,
                    "comparison": (
                        f"{difficulty_a} vs "
                        f"{difficulty_b}"
                    ),
                    "t_statistic": test.statistic,
                    "raw_p_value": test.pvalue,
                }
            )

        _, adjusted, _, _ = multitest.multipletests(
            raw_p_values,
            alpha=0.05,
            method="holm",
        )

        for row, adjusted_p in zip(
            temporary_rows,
            adjusted,
        ):
            row["p_value_holm"] = adjusted_p
            row["significant_holm"] = (
                adjusted_p < 0.05
            )
            rows.append(row)

    return pd.DataFrame(rows)


def get_similarity_ordering(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """Check Easy < Medium < Hard for each similarity type."""

    descriptive = get_similarity_descriptive_statistics(
        df
    )

    pivot = descriptive.pivot(
        index="question_type",
        columns="requested_difficulty",
        values="mean",
    ).reset_index()

    for difficulty in DIFFICULTIES:
        if difficulty not in pivot.columns:
            pivot[difficulty] = np.nan

    pivot["monotonic_easy_medium_hard"] = (
        (pivot["easy"] < pivot["medium"])
        & (pivot["medium"] < pivot["hard"])
    )

    return pivot[
        [
            "question_type",
            "easy",
            "medium",
            "hard",
            "monotonic_easy_medium_hard",
        ]
    ].rename(
        columns={
            "easy": "easy_mean",
            "medium": "medium_mean",
            "hard": "hard_mean",
        }
    )


# ---------------------------------------------------------------------------
# Calibration
# ---------------------------------------------------------------------------

def get_calibration_results(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """Compare observed similarity against intended targets."""

    subset = df[
        df["question_type"].isin(
            SIMILARITY_QUESTION_TYPES
        )
    ].copy()

    subset[
        "mean_distractor_similarity"
    ] = _numeric(
        subset["mean_distractor_similarity"]
    )

    subset["target_similarity"] = (
        subset["requested_difficulty"]
        .map(SIMILARITY_TARGETS)
    )

    subset["absolute_target_error"] = (
        subset["mean_distractor_similarity"]
        - subset["target_similarity"]
    ).abs()

    result = (
        subset
        .dropna(
            subset=[
                "mean_distractor_similarity",
                "target_similarity",
            ]
        )
        .groupby(
            [
                "question_type",
                "requested_difficulty",
            ]
        )
        .agg(
            n=(
                "mean_distractor_similarity",
                "count",
            ),
            observed_mean=(
                "mean_distractor_similarity",
                "mean",
            ),
            observed_median=(
                "mean_distractor_similarity",
                "median",
            ),
            observed_sd=(
                "mean_distractor_similarity",
                "std",
            ),
            target_similarity=(
                "target_similarity",
                "first",
            ),
            mean_absolute_error=(
                "absolute_target_error",
                "mean",
            ),
        )
        .reset_index()
    )

    result["mean_error"] = (
        result["observed_mean"]
        - result["target_similarity"]
    )

    result["within_0_10_tolerance"] = (
        result["mean_absolute_error"]
        <= CALIBRATION_TOLERANCE
    )

    return result


def get_calibration_overall(
    df: pd.DataFrame,
) -> dict:
    """Return overall calibration achievement metrics."""

    similarity = _numeric(
        df["mean_distractor_similarity"]
    )

    target = (
        df["requested_difficulty"]
        .map(SIMILARITY_TARGETS)
    )

    valid = similarity.notna() & target.notna()

    if not valid.any():
        return {
            "valid_questions": 0,
            "achieved_questions": 0,
            "achievement_rate": np.nan,
        }

    absolute_error = (
        similarity[valid]
        - target[valid]
    ).abs()

    achieved = (
        absolute_error
        <= CALIBRATION_TOLERANCE
    )

    return {
        "valid_questions": int(valid.sum()),
        "achieved_questions": int(achieved.sum()),
        "achievement_rate": float(
            achieved.mean()
        ),
    }


# ---------------------------------------------------------------------------
# Ranking analysis
# ---------------------------------------------------------------------------

def _nearest_ranking_log_distance(
    row: pd.Series,
) -> float:
    """Return the nearest distractor log-distance."""

    distances = []

    correct_option = row.get(
        "correct_option_number"
    )

    for option_number in range(1, 5):
        if option_number == correct_option:
            continue

        value = _safe_float(
            row.get(
                f"option_{option_number}"
                "_log_distance_from_correct"
            )
        )

        if value is not None:
            distances.append(value)

    if not distances:
        return np.nan

    return min(distances)


def add_ranking_difficulty_metric(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Add the question-level nearest-distractor
    log-distance metric.
    """

    result = df.copy()

    ranking_mask = result[
        "question_type"
    ].isin(RANKING_QUESTION_TYPES)

    result["nearest_distractor_log_distance"] = np.nan

    result.loc[
        ranking_mask,
        "nearest_distractor_log_distance",
    ] = result.loc[
        ranking_mask
    ].apply(
        _nearest_ranking_log_distance,
        axis=1,
    )

    return result


def get_ranking_descriptive_statistics(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """Return descriptive statistics for ranking questions."""

    ranking_df = add_ranking_difficulty_metric(
        df[
            df["question_type"].isin(
                RANKING_QUESTION_TYPES
            )
        ].copy()
    )

    result = (
        ranking_df
        .dropna(
            subset=[
                "nearest_distractor_log_distance"
            ]
        )
        .groupby(
            [
                "question_type",
                "requested_difficulty",
            ]
        )[
            "nearest_distractor_log_distance"
        ]
        .agg(
            n="count",
            mean="mean",
            median="median",
            sd="std",
        )
        .reset_index()
    )

    return result


def get_ranking_omnibus_results(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calculate Levene, classical ANOVA, Welch ANOVA
    and Kruskal-Wallis tests for ranking questions.

    The primary test follows the same rule as the
    validation report:
    - equal variance -> classical ANOVA
    - unequal variance -> Welch ANOVA
    """

    ranking_df = add_ranking_difficulty_metric(
        df
    )

    rows = []

    for question_type in RANKING_QUESTION_TYPES:
        groups = _group_values(
            ranking_df,
            "nearest_distractor_log_distance",
            question_type,
        )

        if any(len(group) == 0 for group in groups):
            continue

        levene_stat, levene_p = stats.levene(
            *groups,
            center="median",
        )

        subset = ranking_df[
            (ranking_df["question_type"] == question_type)
            & ranking_df[
                "nearest_distractor_log_distance"
            ].notna()
        ]

        model = ols(
            "nearest_distractor_log_distance ~ "
            "C(requested_difficulty)",
            data=subset,
        ).fit()

        anova_table = sm_anova.anova_lm(
            model,
            typ=2,
        )

        anova_p = float(
            anova_table.loc[
                "C(requested_difficulty)",
                "PR(>F)",
            ]
        )

        welch = sm_oneway.anova_oneway(
            groups,
            use_var="unequal",
        )

        kruskal_h, kruskal_p = stats.kruskal(
            *groups
        )

        equal_variance = (
            levene_p >= 0.05
        )

        primary_test = (
            "One-way ANOVA"
            if equal_variance
            else "Welch ANOVA"
        )

        primary_p = (
            anova_p
            if equal_variance
            else float(welch.pvalue)
        )

        effect_sizes = _classical_anova_effect_sizes(
            ranking_df,
            "nearest_distractor_log_distance",
            question_type,
        )

        epsilon = _epsilon_squared(
            kruskal_h,
            sum(len(group) for group in groups),
            3,
        )

        rows.append(
            {
                "question_type": question_type,
                "levene_statistic": levene_stat,
                "levene_p_value": levene_p,
                "equal_variance_assumption": (
                    equal_variance
                ),
                "anova_p_value": anova_p,
                "welch_statistic": float(
                    welch.statistic
                ),
                "welch_p_value": float(
                    welch.pvalue
                ),
                "kruskal_h": float(
                    kruskal_h
                ),
                "kruskal_p_value": float(
                    kruskal_p
                ),
                "primary_test": primary_test,
                "primary_p_value": primary_p,
                "eta_squared": effect_sizes[
                    "eta_squared"
                ],
                "omega_squared": effect_sizes[
                    "omega_squared"
                ],
                "epsilon_squared": epsilon,
            }
        )

    result = pd.DataFrame(rows)

    if not result.empty:
        rejected, adjusted, _, _ = (
            multitest.multipletests(
                result["primary_p_value"],
                alpha=0.05,
                method="fdr_bh",
            )
        )

        result["p_value_fdr"] = adjusted
        result["significant_fdr"] = rejected

    return result


def get_ranking_posthoc_results(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate Holm-adjusted pairwise Welch tests."""

    ranking_df = add_ranking_difficulty_metric(
        df
    )

    comparisons = [
        ("easy", "medium"),
        ("easy", "hard"),
        ("medium", "hard"),
    ]

    rows = []

    for question_type in RANKING_QUESTION_TYPES:
        subset = ranking_df[
            (ranking_df["question_type"] == question_type)
            & ranking_df[
                "nearest_distractor_log_distance"
            ].notna()
        ]

        raw_p_values = []
        temporary = []

        for difficulty_a, difficulty_b in comparisons:
            group_a = subset.loc[
                subset["requested_difficulty"]
                == difficulty_a,
                "nearest_distractor_log_distance",
            ]

            group_b = subset.loc[
                subset["requested_difficulty"]
                == difficulty_b,
                "nearest_distractor_log_distance",
            ]

            test = stats.ttest_ind(
                group_a,
                group_b,
                equal_var=False,
            )

            raw_p_values.append(
                test.pvalue
            )

            temporary.append(
                {
                    "question_type": question_type,
                    "comparison": (
                        f"{difficulty_a} vs "
                        f"{difficulty_b}"
                    ),
                    "t_statistic": test.statistic,
                    "raw_p_value": test.pvalue,
                }
            )

        _, adjusted, _, _ = multitest.multipletests(
            raw_p_values,
            alpha=0.05,
            method="holm",
        )

        for row, adjusted_p in zip(
            temporary,
            adjusted,
        ):
            row["p_value_holm"] = adjusted_p
            row["significant_holm"] = (
                adjusted_p < 0.05
            )
            rows.append(row)

    return pd.DataFrame(rows)


def get_ranking_ordering(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """Check Easy > Medium > Hard for ranking questions."""

    descriptive = get_ranking_descriptive_statistics(
        df
    )

    pivot = descriptive.pivot(
        index="question_type",
        columns="requested_difficulty",
        values="mean",
    ).reset_index()

    for difficulty in DIFFICULTIES:
        if difficulty not in pivot.columns:
            pivot[difficulty] = np.nan

    pivot["monotonic_easy_medium_hard"] = (
        (pivot["easy"] > pivot["medium"])
        & (pivot["medium"] > pivot["hard"])
    )

    return pivot[
        [
            "question_type",
            "easy",
            "medium",
            "hard",
            "monotonic_easy_medium_hard",
        ]
    ].rename(
        columns={
            "easy": "easy_mean",
            "medium": "medium_mean",
            "hard": "hard_mean",
        }
    )


# ---------------------------------------------------------------------------
# Human-response analysis
# ---------------------------------------------------------------------------

def load_human_responses(
    path: Path,
) -> pd.DataFrame:
    """
    Load empirical quiz responses.

    Returns an empty dataframe when the response file does not
    exist yet.
    """

    if not path.exists():
        return pd.DataFrame()

    df = pd.read_csv(
        path,
        low_memory=False,
    )

    if df.empty:
        return df

    if "response_time_seconds" in df.columns:
        df["response_time_seconds"] = _numeric(
            df["response_time_seconds"]
        )

    if "is_correct" in df.columns:
        df["is_correct"] = (
            df["is_correct"]
            .astype(str)
            .str.lower()
            .map(
                {
                    "true": True,
                    "1": True,
                    "yes": True,
                    "false": False,
                    "0": False,
                    "no": False,
                }
            )
        )

    return df


def get_human_performance_by_difficulty(
    responses: pd.DataFrame,
) -> pd.DataFrame:
    """Return accuracy and response-time statistics by difficulty."""

    if responses.empty:
        return pd.DataFrame()

    rows = []

    for difficulty in DIFFICULTIES:
        subset = responses[
            responses["difficulty"] == difficulty
        ].copy()

        if subset.empty:
            continue

        correct = (
            subset["is_correct"]
            .dropna()
            .astype(int)
        )

        n = len(correct)
        successes = int(correct.sum())

        if n > 0:
            ci_low, ci_high = proportion_confint(
                successes,
                n,
                alpha=0.05,
                method="wilson",
            )
        else:
            ci_low = np.nan
            ci_high = np.nan

        response_times = _numeric(
            subset["response_time_seconds"]
        ).dropna()

        rows.append(
            {
                "difficulty": difficulty,
                "n": n,
                "accuracy": (
                    correct.mean()
                    if n
                    else np.nan
                ),
                "accuracy_ci_lower": ci_low,
                "accuracy_ci_upper": ci_high,
                "mean_response_time": (
                    response_times.mean()
                    if not response_times.empty
                    else np.nan
                ),
                "median_response_time": (
                    response_times.median()
                    if not response_times.empty
                    else np.nan
                ),
            }
        )

    return pd.DataFrame(rows)


def get_human_performance_by_question_type(
    responses: pd.DataFrame,
) -> pd.DataFrame:
    """Return accuracy and response time by question type."""

    if responses.empty:
        return pd.DataFrame()

    result = (
        responses
        .groupby("question_type")
        .agg(
            n=("is_correct", "count"),
            accuracy=("is_correct", "mean"),
            mean_response_time=(
                "response_time_seconds",
                "mean",
            ),
            median_response_time=(
                "response_time_seconds",
                "median",
            ),
        )
        .reset_index()
        .sort_values(
            "accuracy",
            ascending=True,
        )
    )

    return result


def get_human_hypothesis_tests(
    responses: pd.DataFrame,
) -> dict:
    """
    Perform exploratory human-performance tests.

    These are intentionally labelled exploratory. The current
    implementation does not claim a mixed-effects model unless
    sufficient repeated-player data is available.
    """

    if responses.empty:
        return {}

    result = {}

    # ---------------------------------------------------------------
    # H1: Accuracy differs across difficulty
    # ---------------------------------------------------------------

    contingency = pd.crosstab(
        responses["difficulty"],
        responses["is_correct"],
    )

    if contingency.shape[0] >= 2:
        chi2, p_value, dof, expected = (
            stats.chi2_contingency(
                contingency
            )
        )

        result["H1_accuracy"] = {
            "test": "Chi-square test of independence",
            "statistic": chi2,
            "p_value": p_value,
            "degrees_of_freedom": dof,
            "hypothesis": (
                "Accuracy differs across difficulty levels."
            ),
        }

    # ---------------------------------------------------------------
    # H2: Response time differs across difficulty
    # ---------------------------------------------------------------

    time_groups = []

    for difficulty in DIFFICULTIES:
        values = _numeric(
            responses.loc[
                responses["difficulty"] == difficulty,
                "response_time_seconds",
            ]
        ).dropna()

        if len(values) > 0:
            time_groups.append(values)

    if len(time_groups) >= 2:
        levene_stat, levene_p = stats.levene(
            *time_groups,
            center="median",
        )

        if levene_p < 0.05:
            welch = sm_oneway.anova_oneway(
                time_groups,
                use_var="unequal",
            )

            result["H2_response_time"] = {
                "test": "Welch ANOVA",
                "statistic": float(
                    welch.statistic
                ),
                "p_value": float(
                    welch.pvalue
                ),
                "levene_p_value": levene_p,
                "hypothesis": (
                    "Response time differs across "
                    "difficulty levels."
                ),
            }

        else:
            statistic, p_value = stats.f_oneway(
                *time_groups
            )

            result["H2_response_time"] = {
                "test": "One-way ANOVA",
                "statistic": statistic,
                "p_value": p_value,
                "levene_p_value": levene_p,
                "hypothesis": (
                    "Response time differs across "
                    "difficulty levels."
                ),
            }

    # ---------------------------------------------------------------
    # H3: Accuracy differs by question type
    # ---------------------------------------------------------------

    type_contingency = pd.crosstab(
        responses["question_type"],
        responses["is_correct"],
    )

    if (
        type_contingency.shape[0] >= 2
        and type_contingency.shape[1] >= 2
    ):
        chi2, p_value, dof, expected = (
            stats.chi2_contingency(
                type_contingency
            )
        )

        result["H3_question_type_accuracy"] = {
            "test": "Chi-square test of independence",
            "statistic": chi2,
            "p_value": p_value,
            "degrees_of_freedom": dof,
            "hypothesis": (
                "Accuracy differs across question types."
            ),
        }

    # ---------------------------------------------------------------
    # H4: Difficulty and correctness association
    # ---------------------------------------------------------------

    difficulty_numeric = (
        responses["difficulty"]
        .map(
            {
                "easy": 1,
                "medium": 2,
                "hard": 3,
            }
        )
    )

    valid_h4 = (
        difficulty_numeric.notna()
        & responses["is_correct"].notna()
    )

    if valid_h4.sum() >= 3:
        rho, p_value = stats.spearmanr(
            difficulty_numeric[valid_h4],
            responses.loc[
                valid_h4,
                "is_correct",
            ].astype(int),
        )

        result["H4_difficulty_correctness"] = {
            "test": "Spearman rank correlation",
            "statistic": rho,
            "p_value": p_value,
            "hypothesis": (
                "Greater difficulty is associated "
                "with lower correctness."
            ),
        }

    # ---------------------------------------------------------------
    # H5: Response time and correctness
    # ---------------------------------------------------------------

    valid_h5 = (
        responses["response_time_seconds"].notna()
        & responses["is_correct"].notna()
    )

    if valid_h5.sum() >= 3:
        rho, p_value = stats.spearmanr(
            responses.loc[
                valid_h5,
                "response_time_seconds",
            ],
            responses.loc[
                valid_h5,
                "is_correct",
            ].astype(int),
        )

        result["H5_response_time_correctness"] = {
            "test": "Spearman rank correlation",
            "statistic": rho,
            "p_value": p_value,
            "hypothesis": (
                "Response time is associated "
                "with correctness."
            ),
        }

    return result


# ---------------------------------------------------------------------------
# Item analysis
# ---------------------------------------------------------------------------

def get_item_analysis(
    responses: pd.DataFrame,
) -> pd.DataFrame:
    """Aggregate empirical performance at question level."""

    if responses.empty:
        return pd.DataFrame()

    required = {
        "question_id",
        "question_type",
        "difficulty",
        "is_correct",
        "response_time_seconds",
    }

    if not required.issubset(
        responses.columns
    ):
        return pd.DataFrame()

    result = (
        responses
        .groupby(
            [
                "question_id",
                "question_type",
                "difficulty",
                "prompt",
            ],
            dropna=False,
        )
        .agg(
            attempts=("is_correct", "count"),
            accuracy=("is_correct", "mean"),
            mean_response_time=(
                "response_time_seconds",
                "mean",
            ),
            median_response_time=(
                "response_time_seconds",
                "median",
            ),
        )
        .reset_index()
    )

    return result.sort_values(
        [
            "accuracy",
            "attempts",
        ],
        ascending=[
            True,
            False,
        ],
    )


# ---------------------------------------------------------------------------
# Interpretation helpers
# ---------------------------------------------------------------------------

def get_algorithmic_overview(
    df: pd.DataFrame,
) -> dict:
    """
    Return a concise set of validated headline findings
    for the Analysis Overview page.
    """

    similarity_order = get_similarity_ordering(
        df
    )

    ranking_order = get_ranking_ordering(
        df
    )

    similarity_omnibus = (
        get_similarity_omnibus_results(df)
    )

    ranking_omnibus = (
        get_ranking_omnibus_results(df)
    )

    calibration = get_calibration_overall(
        df
    )

    return {
        "dataset_size": len(df),
        "similarity_types": len(
            SIMILARITY_QUESTION_TYPES
        ),
        "ranking_types": len(
            RANKING_QUESTION_TYPES
        ),
        "similarity_ordering_success": int(
            similarity_order[
                "monotonic_easy_medium_hard"
            ].sum()
        ),
        "similarity_ordering_total": len(
            similarity_order
        ),
        "similarity_significant_fdr": int(
            similarity_omnibus[
                "significant_fdr"
            ].sum()
        ),
        "similarity_significant_total": len(
            similarity_omnibus
        ),
        "ranking_ordering_success": int(
            ranking_order[
                "monotonic_easy_medium_hard"
            ].sum()
        ),
        "ranking_ordering_total": len(
            ranking_order
        ),
        "ranking_significant_fdr": int(
            ranking_omnibus[
                "significant_fdr"
            ].sum()
        ),
        "ranking_significant_total": len(
            ranking_omnibus
        ),
        "calibration": calibration,
    }