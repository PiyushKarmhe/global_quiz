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