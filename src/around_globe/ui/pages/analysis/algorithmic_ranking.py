"""
Ranking-based algorithmic difficulty analysis.
"""

from __future__ import annotations

import math

import pandas as pd
import streamlit as st

from around_globe.analysis import (
    get_ranking_descriptive_statistics,
    get_ranking_omnibus_results,
    get_ranking_ordering,
    get_ranking_posthoc_results,
    load_statistical_dataset,
)
from around_globe.ui.components.charts import (
    COLORS,
    DIFFICULTY_COLORS,
    display_bar_chart,
    display_box_plot,
    display_difficulty_bar_chart,
    display_heatmap,
)
from around_globe.ui.components.tables import display_dataframe


def render() -> None:
    """Render ranking-based difficulty analysis."""

    st.title("Algorithmic Difficulty — Ranking")

    st.markdown(
        """
        Ranking questions use a different difficulty construct from
        similarity-based questions.

        The metric is the **nearest-distractor log-distance** from
        the correct numerical value.

        Therefore:

        **larger distance → easier question**

        and the intended ordering is:

        **Easy > Medium > Hard**
        """
    )

    try:
        df = load_statistical_dataset()
    except FileNotFoundError as exc:
        st.error(str(exc))
        return

    descriptive = get_ranking_descriptive_statistics(df)
    omnibus = get_ranking_omnibus_results(df)
    ordering = get_ranking_ordering(df)
    posthoc = get_ranking_posthoc_results(df)

    # ------------------------------------------------------------------
    # Observed ordering
    # ------------------------------------------------------------------

    st.subheader("Observed difficulty ordering")

    display_dataframe(
        ordering,
        hide_index=True,
        column_config={
            "easy_mean": st.column_config.NumberColumn(
                "Easy mean",
                format="%.3f",
            ),
            "medium_mean": st.column_config.NumberColumn(
                "Medium mean",
                format="%.3f",
            ),
            "hard_mean": st.column_config.NumberColumn(
                "Hard mean",
                format="%.3f",
            ),
            "monotonic_easy_medium_hard": (
                st.column_config.CheckboxColumn(
                    "Easy > Medium > Hard",
                )
            ),
        },
    )

    successful = int(
        ordering[
            "monotonic_easy_medium_hard"
        ].sum()
    )

    st.success(
        f"{successful} of {len(ordering)} ranking question types "
        "follow the intended difficulty ordering."
    )

    # ------------------------------------------------------------------
    # Chart 1: difficulty ordering
    # ------------------------------------------------------------------

    ordering_chart = ordering.melt(
        id_vars=["question_type"],
        value_vars=[
            "easy_mean",
            "medium_mean",
            "hard_mean",
        ],
        var_name="difficulty",
        value_name="mean_log_distance",
    )

    ordering_chart["requested_difficulty"] = (
        ordering_chart["difficulty"]
        .str.replace(
            "_mean",
            "",
            regex=False,
        )
    )

    display_difficulty_bar_chart(
        ordering_chart,
        x="question_type",
        y="mean_log_distance",
        title="Observed ranking distance by difficulty",
        y_label="Mean nearest-distractor log-distance",
        color_map=DIFFICULTY_COLORS,
        hover_data=[
            "question_type",
            "requested_difficulty",
            "mean_log_distance",
        ],
        height=560,
    )

    st.caption(
        """
        For ranking questions, higher log-distance indicates greater
        separation between the correct value and the nearest distractor,
        which corresponds to an easier question.
        """
    )

    # ------------------------------------------------------------------
    # Chart 2: heatmap
    # ------------------------------------------------------------------

    ranking_heatmap = ordering_chart[
        [
            "question_type",
            "requested_difficulty",
            "mean_log_distance",
        ]
    ]

    display_heatmap(
        ranking_heatmap,
        x="requested_difficulty",
        y="question_type",
        value="mean_log_distance",
        title="Ranking-distance heatmap",
        x_label="Difficulty",
        y_label="Question type",
        value_format=".3f",
        height=560,
    )

    # ------------------------------------------------------------------
    # Descriptive statistics
    # ------------------------------------------------------------------

    st.subheader("Descriptive statistics")

    display_dataframe(
        descriptive,
        hide_index=True,
        column_config={
            "mean": st.column_config.NumberColumn(
                "Mean log-distance",
                format="%.3f",
            ),
            "median": st.column_config.NumberColumn(
                "Median",
                format="%.3f",
            ),
            "sd": st.column_config.NumberColumn(
                "SD",
                format="%.3f",
            ),
        },
    )

    # ------------------------------------------------------------------
    # Chart 3: distributions
    # ------------------------------------------------------------------

    ranking_distribution = df[
        [
            "question_type",
            "requested_difficulty",
        ]
    ].copy()

    # Locate the ranking metric from the descriptive-analysis
    # convention without changing the underlying dataset.
    ranking_metric_candidates = [
        column
        for column in df.columns
        if "log_distance" in column
        and "nearest" in column
    ]

    if ranking_metric_candidates:

        ranking_metric = ranking_metric_candidates[0]

        ranking_distribution[
            "ranking_metric"
        ] = df[ranking_metric]

        ranking_distribution = (
            ranking_distribution.dropna()
        )

        display_box_plot(
            ranking_distribution,
            x="requested_difficulty",
            y="ranking_metric",
            color="requested_difficulty",
            color_map=DIFFICULTY_COLORS,
            title="Distribution of ranking distance",
            x_label="Difficulty",
            y_label="Nearest-distractor log-distance",
            height=520,
        )

        display_box_plot(
            ranking_distribution,
            x="question_type",
            y="ranking_metric",
            color="requested_difficulty",
            color_map=DIFFICULTY_COLORS,
            title="Ranking-distance distributions by question type",
            x_label="Question type",
            y_label="Nearest-distractor log-distance",
            height=620,
        )

    # ------------------------------------------------------------------
    # Omnibus tests
    # ------------------------------------------------------------------

    st.subheader("Omnibus tests")

    display_dataframe(
        omnibus[
            [
                "question_type",
                "primary_test",
                "primary_p_value",
                "p_value_fdr",
                "significant_fdr",
                "kruskal_p_value",
                "omega_squared",
            ]
        ],
        hide_index=True,
        column_config={
            "primary_p_value": st.column_config.NumberColumn(
                "Primary p-value",
                format="%.2e",
            ),
            "p_value_fdr": st.column_config.NumberColumn(
                "FDR-adjusted p-value",
                format="%.2e",
            ),
            "omega_squared": st.column_config.NumberColumn(
                "ω²",
                format="%.3f",
            ),
        },
    )

    # ------------------------------------------------------------------
    # Chart 4: statistical evidence
    # ------------------------------------------------------------------

    pvalue_plot = omnibus[
        [
            "question_type",
            "p_value_fdr",
        ]
    ].copy()

    pvalue_plot["minus_log10_p"] = (
        -pvalue_plot["p_value_fdr"]
        .clip(lower=1e-300)
        .apply(math.log10)
    )

    display_bar_chart(
        pvalue_plot,
        x="question_type",
        y="minus_log10_p",
        title="Evidence against the null hypothesis",
        x_label="Question type",
        y_label="−log₁₀(FDR-adjusted p-value)",
        hover_data=[
            "question_type",
            "p_value_fdr",
        ],
        height=540,
    )

    # ------------------------------------------------------------------
    # Post-hoc comparisons
    # ------------------------------------------------------------------

    st.subheader("Post-hoc comparisons")

    display_dataframe(
        posthoc[
            [
                "question_type",
                "comparison",
                "p_value_holm",
                "significant_holm",
            ]
        ],
        hide_index=True,
        column_config={
            "p_value_holm": st.column_config.NumberColumn(
                "Holm-adjusted p-value",
                format="%.3e",
            ),
        },
    )

    # ------------------------------------------------------------------
    # Effect sizes
    # ------------------------------------------------------------------

    st.subheader("Effect sizes")

    effect_size_table = omnibus[
        [
            "question_type",
            "eta_squared",
            "omega_squared",
            "epsilon_squared",
        ]
    ]

    display_dataframe(
        effect_size_table,
        hide_index=True,
        column_config={
            "eta_squared": st.column_config.NumberColumn(
                "η²",
                format="%.3f",
            ),
            "omega_squared": st.column_config.NumberColumn(
                "ω²",
                format="%.3f",
            ),
            "epsilon_squared": st.column_config.NumberColumn(
                "ε²",
                format="%.3f",
            ),
        },
    )

    # ------------------------------------------------------------------
    # Chart 5: effect sizes
    # ------------------------------------------------------------------

    effect_sizes = effect_size_table.melt(
        id_vars="question_type",
        var_name="effect_size",
        value_name="value",
    )

    effect_sizes["effect_size"] = (
        effect_sizes["effect_size"]
        .map(
            {
                "eta_squared": "η²",
                "omega_squared": "ω²",
                "epsilon_squared": "ε²",
            }
        )
    )

    display_bar_chart(
        effect_sizes,
        x="question_type",
        y="value",
        color="effect_size",
        title="Effect sizes of ranking-difficulty differences",
        x_label="Question type",
        y_label="Effect size",
        color_map={
            "η²": COLORS["blue"],
            "ω²": COLORS["orange"],
            "ε²": COLORS["green"],
        },
        hover_data=[
            "question_type",
            "effect_size",
            "value",
        ],
        height=560,
    )

    # ------------------------------------------------------------------
    # Interpretation
    # ------------------------------------------------------------------

    st.warning(
        """
        `life_expectancy_ranking` is the important exception.

        Its primary ANOVA is not statistically significant, its
        Holm-adjusted pairwise comparisons are not significant, its
        effect size is negligible, and its observed means do not follow
        the intended Easy > Medium > Hard ordering.

        The Kruskal–Wallis test is significant, but this is treated as
        a sensitivity finding rather than overriding the pre-specified
        primary analysis.
        """
    )