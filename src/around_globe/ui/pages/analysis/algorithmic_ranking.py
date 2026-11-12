"""Ranking-based algorithmic difficulty analysis."""

from __future__ import annotations

import streamlit as st

from around_globe.analysis import (
    get_ranking_descriptive_statistics,
    get_ranking_omnibus_results,
    get_ranking_ordering,
    get_ranking_posthoc_results,
    load_statistical_dataset,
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
                "Easy > Medium > Hard",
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