"""Similarity-based algorithmic difficulty analysis."""

from __future__ import annotations

import streamlit as st

from around_globe.analysis import (
    get_similarity_descriptive_statistics,
    get_similarity_omnibus_results,
    get_similarity_ordering,
    get_similarity_posthoc_results,
    load_statistical_dataset,
)
from around_globe.ui.components.tables import display_dataframe

import pandas as pd

from around_globe.ui.components.charts import (
    COLORS,
    DIFFICULTY_COLORS,
    display_box_plot,
    display_difficulty_bar_chart,
    display_heatmap,
    display_bar_chart,
)

def render() -> None:
    """Render similarity-based difficulty analysis."""

    st.title("Algorithmic Difficulty — Similarity")

    st.markdown(
        """
        Similarity-based question types use the mean similarity of
        the three distractors as the question-level difficulty metric.

        The intended ordering is:

        **Easy < Medium < Hard**

        Higher distractor similarity means that the incorrect options
        are more similar to the target and therefore the question is
        intended to be harder.
        """
    )

    try:
        df = load_statistical_dataset()
    except FileNotFoundError as exc:
        st.error(str(exc))
        return

    descriptive = get_similarity_descriptive_statistics(df)
    omnibus = get_similarity_omnibus_results(df)
    ordering = get_similarity_ordering(df)
    posthoc = get_similarity_posthoc_results(df)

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
            "monotonic_easy_medium_hard": st.column_config.CheckboxColumn(
                "Easy < Medium < Hard",
            ),
        },
    )

    successful = int(
        ordering[
            "monotonic_easy_medium_hard"
        ].sum()
    )

    ordering_chart = ordering.melt(
        id_vars=["question_type"],
        value_vars=[
            "easy_mean",
            "medium_mean",
            "hard_mean",
        ],
        var_name="difficulty",
        value_name="mean_similarity",
    )

    ordering_chart["requested_difficulty"] = (
        ordering_chart["difficulty"]
        .str.replace("_mean", "", regex=False)
    )

    display_difficulty_bar_chart(
        ordering_chart,
        x="question_type",
        y="mean_similarity",
        title="Observed distractor similarity by difficulty",
        y_label="Mean distractor similarity",
        hover_data=[
            "question_type",
            "requested_difficulty",
            "mean_similarity",
        ],
        height=560,
    )

    if successful == len(ordering):
        st.success(
            f"All {successful} similarity-based question types "
            "follow the intended Easy < Medium < Hard ordering."
        )

    st.subheader("Descriptive statistics")

    display_dataframe(
        descriptive,
        hide_index=True,
        column_config={
            "mean": st.column_config.NumberColumn(
                "Mean",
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

    heatmap_data = descriptive[
        [
            "question_type",
            "requested_difficulty",
            "mean",
        ]
    ].copy()

    display_heatmap(
        heatmap_data,
        x="requested_difficulty",
        y="question_type",
        value="mean",
        title="Mean distractor similarity heatmap",
        x_label="Difficulty",
        y_label="Question type",
        value_format=".3f",
        height=560,
    )

    similarity_distribution = df[
        [
            "question_type",
            "requested_difficulty",
            "mean_distractor_similarity",
        ]
    ].dropna()

    display_box_plot(
        similarity_distribution,
        x="requested_difficulty",
        y="mean_distractor_similarity",
        color="requested_difficulty",
        color_map=DIFFICULTY_COLORS,
        title="Distribution of distractor similarity",
        x_label="Difficulty",
        y_label="Mean distractor similarity",
        height=520,
    )

    display_box_plot(
        similarity_distribution,
        x="question_type",
        y="mean_distractor_similarity",
        color="requested_difficulty",
        color_map=DIFFICULTY_COLORS,
        title="Similarity distributions by question type",
        x_label="Question type",
        y_label="Mean distractor similarity",
        height=620,
    )

    st.subheader("Omnibus statistical tests")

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

    pvalue_plot = omnibus[
        [
            "question_type",
            "p_value_fdr",
        ]
    ].copy()

    pvalue_plot["minus_log10_p"] = (
        -pvalue_plot["p_value_fdr"]
        .clip(lower=1e-300)
        .apply(__import__("math").log10)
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
        height=520,
    )

    st.info(
        """
        The Brown–Forsythe-style Levene test is used first to assess
        variance homogeneity. Welch ANOVA is the primary test when
        equal variance is rejected. Kruskal–Wallis is reported as a
        non-parametric robustness check. Benjamini–Hochberg correction
        controls the false discovery rate across the seven primary
        question-type tests.
        """
    )

    st.subheader("Effect sizes")

    display_dataframe(
        omnibus[
            [
                "question_type",
                "eta_squared",
                "omega_squared",
                "epsilon_squared",
            ]
        ],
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
    
    effect_sizes = omnibus[
        [
            "question_type",
            "eta_squared",
            "omega_squared",
            "epsilon_squared",
        ]
    ].melt(
        id_vars="question_type",
        var_name="effect_size",
        value_name="value",
    )

    effect_sizes["effect_size"] = effect_sizes[
        "effect_size"
    ].map(
        {
            "eta_squared": "η²",
            "omega_squared": "ω²",
            "epsilon_squared": "ε²",
        }
    )

    display_bar_chart(
        effect_sizes,
        x="question_type",
        y="value",
        color="effect_size",
        title="Effect sizes of difficulty differences",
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

    st.markdown(
        """
        **Validated interpretation**

        The omnibus evidence supports a statistically significant
        difficulty effect for all seven similarity-based question
        types.

        Most pairwise comparisons are also significant after Holm
        correction. Two exceptions are:

        - `continent_to_country`: Medium vs Hard
        - `country_to_languages`: Easy vs Medium

        These exceptions do not invalidate the overall difficulty
        effect; they indicate weaker separation between specific
        adjacent difficulty levels.
        """
    )