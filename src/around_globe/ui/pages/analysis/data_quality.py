"""Generated-dataset quality analysis page."""

from __future__ import annotations

import streamlit as st
import pandas as pd

from around_globe.analysis import (
    get_cell_counts,
    get_data_quality_summary,
    load_statistical_dataset,
)
from around_globe.ui.components.metrics import display_metric_row
from around_globe.ui.components.tables import display_dataframe

from around_globe.ui.components.charts import (
    COLORS,
    display_bar_chart,
    display_donut_chart,
    display_heatmap,
)

def render() -> None:
    """Render generated dataset quality diagnostics."""

    st.title("Data Quality")

    st.markdown(
        """
        This page validates the statistical question dataset before
        interpreting any difficulty results.
        """
    )

    try:
        df = load_statistical_dataset()
    except FileNotFoundError as exc:
        st.error(str(exc))
        return

    summary = get_data_quality_summary(df)

    display_metric_row(
        [
            ("Rows", summary["rows"]),
            ("Columns", summary["columns"]),
            ("Question types", summary["question_types"]),
            ("Unique target countries", summary["unique_target_countries"]),
        ]
    )

    st.subheader("Structural validation")

    checks = [
        (
            "Expected dataset size",
            summary["rows"] == 7800,
            f"{summary['rows']} rows",
        ),
        (
            "All question-type × difficulty cells contain 200 questions",
            summary["all_cells_have_200"],
            "200 per cell",
        ),
        (
            "Difficulty labels match",
            summary["difficulty_label_match_rate"] == 1.0,
            f"{summary['difficulty_label_match_rate']:.1%}",
        ),
        (
            "Experiment question IDs are unique",
            summary["duplicate_question_ids"] == 0,
            f"{summary['duplicate_question_ids']} duplicates",
        ),
        (
            "Generator question IDs are unique",
            summary["duplicate_generator_ids"] == 0,
            f"{summary['duplicate_generator_ids']} duplicates",
        ),
    ]

    display_dataframe(
        pd.DataFrame(
            [
                {
                    "Check": name,
                    "Status": "PASS" if passed else "CHECK",
                    "Observed": observed,
                }
                for name, passed, observed in checks
            ]
        ),
        hide_index=True,
    )

    st.subheader("Question counts")

    display_dataframe(
        get_cell_counts(df)
        .pivot(
            index="question_type",
            columns="requested_difficulty",
            values="n",
        )
        .reindex(columns=["easy", "medium", "hard"])
        .reset_index(),
        hide_index=True,
    )

    st.subheader("Question distribution")

    cell_counts = get_cell_counts(df)

    display_heatmap(
        cell_counts,
        x="requested_difficulty",
        y="question_type",
        value="n",
        title="Questions per question-type × difficulty cell",
        x_label="Requested difficulty",
        y_label="Question type",
        value_format=".0f",
        height=600,
    )

    st.subheader("Target-country resolution")

    display_metric_row(
        [
            (
                "Resolved",
                summary["resolved_targets"],
            ),
            (
                "Unresolved",
                summary["unresolved_targets"],
            ),
            (
                "Resolution rate",
                f"{summary['target_resolution_rate']:.2%}",
            ),
        ]
    )

    resolution_chart = pd.DataFrame(
        {
            "Status": [
                "Resolved",
                "Unresolved",
            ],
            "Questions": [
                summary["resolved_targets"],
                summary["unresolved_targets"],
            ],
        }
    )

    display_donut_chart(
        resolution_chart,
        names="Status",
        values="Questions",
        title="Target-country resolution",
        color_map={
            "Resolved": COLORS["green"],
            "Unresolved": COLORS["vermillion"],
        },
    )

    if summary["unresolved_targets"] > 0:
        st.warning(
            """
            Eight generated questions currently have unresolved
            target-country identities. They remain in the dataset,
            but target-country-dependent diagnostics should exclude
            or explicitly account for these observations.
            """
        )

    st.subheader("Similarity data availability")

    display_metric_row(
        [
            (
                "Similarity observations",
                summary["valid_similarity_questions"],
            ),
            (
                "Target achieved",
                summary["similarity_target_achieved"],
            ),
            (
                "Target not achieved",
                summary["similarity_target_not_achieved"],
            ),
        ]
    )