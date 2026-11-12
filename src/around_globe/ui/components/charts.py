"""
Interactive chart components for Around the Globe Quiz.

This module contains presentation-only chart helpers.

Statistical calculations are performed elsewhere. These functions
only transform already-computed results into interactive Plotly
visualisations.

The colour palette is based on the Okabe-Ito colour-blind-friendly
palette and is used consistently throughout the analysis pages.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


# ---------------------------------------------------------------------
# Colour-blind-friendly palette
# ---------------------------------------------------------------------

COLORS = {
    "blue": "#0072B2",
    "orange": "#E69F00",
    "green": "#009E73",
    "vermillion": "#D55E00",
    "purple": "#CC79A7",
    "sky": "#56B4E9",
    "yellow": "#F0E442",
    "black": "#000000",
    "grey": "#7F7F7F",
}

DIFFICULTY_COLORS = {
    "easy": COLORS["blue"],
    "medium": COLORS["orange"],
    "hard": COLORS["vermillion"],
}

DIFFICULTY_SYMBOLS = {
    "easy": "circle",
    "medium": "diamond",
    "hard": "square",
}


# ---------------------------------------------------------------------
# Shared Plotly layout
# ---------------------------------------------------------------------

def _apply_layout(
    figure: go.Figure,
    *,
    title: str | None = None,
    x_title: str | None = None,
    y_title: str | None = None,
    height: int = 480,
) -> go.Figure:
    """
    Apply the standard visual layout used throughout the analysis.
    """

    figure.update_layout(
        title={
            "text": title or "",
            "x": 0.02,
            "y": 1,
            "xanchor": "left",
            "font": {
                "size": 20,
            },
        },
        height=height,
        template="plotly_white",
        margin={
            "l": 70,
            "r": 30,
            "t": 70,
            "b": 70,
        },
        hoverlabel={
            "font_size": 13,
        },
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "left",
            "x": 0,
        },
    )

    if x_title:
        figure.update_xaxes(
            title_text=x_title,
            showgrid=False,
        )

    if y_title:
        figure.update_yaxes(
            title_text=y_title,
            gridcolor="#E5E5E5",
            zeroline=False,
        )

    return figure


def display_figure(
    figure: go.Figure,
    *,
    title: str | None = None,
    caption: str | None = None,
    height: int = 480,
) -> None:
    """
    Display a Plotly figure using the application's standard layout.
    """

    figure = _apply_layout(
        figure,
        title=title,
        height=height,
    )

    st.plotly_chart(
        figure,
        width="stretch",
        config={
            "displaylogo": False,
            "responsive": True,
            "modeBarButtonsToRemove": [
                "lasso2d",
                "select2d",
            ],
        },
    )

    if caption:
        st.caption(caption)


# ---------------------------------------------------------------------
# Bar charts
# ---------------------------------------------------------------------

def display_bar_chart(
    dataframe: pd.DataFrame,
    *,
    x: str,
    y: str,
    color: str | None = None,
    title: str | None = None,
    x_label: str | None = None,
    y_label: str | None = None,
    color_map: dict[str, str] | None = None,
    text: str | None = None,
    hover_data: list[str] | None = None,
    height: int = 480,
) -> None:
    """
    Display an interactive Plotly bar chart.
    """

    if dataframe is None or dataframe.empty:
        st.info("No chart data is available.")
        return

    figure = px.bar(
        dataframe,
        x=x,
        y=y,
        color=color,
        color_discrete_map=color_map,
        text=text,
        hover_data=hover_data,
        barmode="group",
    )

    figure.update_traces(
        marker_line_width=0.7,
        marker_line_color="white",
        textposition="outside",
    )

    _apply_layout(
        figure,
        title=title,
        x_title=x_label,
        y_title=y_label,
        height=height,
    )

    st.plotly_chart(
        figure,
        width="stretch",
        config={
            "displaylogo": False,
            "responsive": True,
        },
    )


# ---------------------------------------------------------------------
# Grouped difficulty chart
# ---------------------------------------------------------------------

def display_difficulty_bar_chart(
    dataframe: pd.DataFrame,
    *,
    x: str,
    y: str,
    title: str,
    y_label: str,
    color_map: dict[str, str] | None = None,
    error_y: str | None = None,
    hover_data: list[str] | None = None,
    height: int = 520,
) -> None:
    """
    Display a grouped Easy/Medium/Hard bar chart.

    Difficulty colours and symbols are kept consistent across
    the application.
    """

    if dataframe is None or dataframe.empty:
        st.info("No chart data is available.")
        return

    figure = px.bar(
        dataframe,
        x=x,
        y=y,
        color="requested_difficulty",
        color_discrete_map=(
            color_map or DIFFICULTY_COLORS
        ),
        category_orders={
            "requested_difficulty": [
                "easy",
                "medium",
                "hard",
            ]
        },
        error_y=error_y,
        hover_data=hover_data,
        barmode="group",
    )

    figure.update_traces(
        marker_line_width=0.7,
        marker_line_color="white",
    )

    _apply_layout(
        figure,
        title=title,
        x_title="Question type",
        y_title=y_label,
        height=height,
    )

    figure.update_xaxes(
        tickangle=-35,
    )

    st.plotly_chart(
        figure,
        width="stretch",
        config={
            "displaylogo": False,
            "responsive": True,
        },
    )


# ---------------------------------------------------------------------
# Line chart
# ---------------------------------------------------------------------

def display_line_chart(
    dataframe: pd.DataFrame,
    *,
    x: str,
    y: str | list[str],
    color: str | None = None,
    title: str | None = None,
    x_label: str | None = None,
    y_label: str | None = None,
    color_map: dict[str, str] | None = None,
    hover_data: list[str] | None = None,
    height: int = 480,
) -> None:
    """
    Display an interactive line chart with markers.
    """

    if dataframe is None or dataframe.empty:
        st.info("No chart data is available.")
        return

    figure = px.line(
        dataframe,
        x=x,
        y=y,
        color=color,
        color_discrete_map=color_map,
        markers=True,
        hover_data=hover_data,
    )

    figure.update_traces(
        marker_size=9,
        line_width=3,
    )

    _apply_layout(
        figure,
        title=title,
        x_title=x_label,
        y_title=y_label,
        height=height,
    )

    st.plotly_chart(
        figure,
        width="stretch",
        config={
            "displaylogo": False,
            "responsive": True,
        },
    )


# ---------------------------------------------------------------------
# Heatmap
# ---------------------------------------------------------------------

def display_heatmap(
    dataframe: pd.DataFrame,
    *,
    x: str,
    y: str,
    value: str,
    title: str,
    x_label: str | None = None,
    y_label: str | None = None,
    color_scale: list[Any] | None = None,
    value_format: str = ".3f",
    height: int = 560,
) -> None:
    """
    Display an interactive heatmap.

    Heatmaps are especially useful for question-type × difficulty
    comparisons.
    """

    if dataframe is None or dataframe.empty:
        st.info("No chart data is available.")
        return

    figure = px.density_heatmap(
        dataframe,
        x=x,
        y=y,
        z=value,
        text_auto=value_format,
        color_continuous_scale=(
            color_scale
            or [
                "#F7FBFF",
                "#C6DBEF",
                "#6BAED6",
                "#2171B5",
            ]
        ),
    )

    _apply_layout(
        figure,
        title=title,
        x_title=x_label,
        y_title=y_label,
        height=height,
    )

    figure.update_traces(
        hovertemplate=(
            "<b>%{y}</b><br>"
            "%{x}<br>"
            f"{value}: %{{z:{value_format}}}"
            "<extra></extra>"
        )
    )

    st.plotly_chart(
        figure,
        width="stretch",
        config={
            "displaylogo": False,
            "responsive": True,
        },
    )


# ---------------------------------------------------------------------
# Box plot
# ---------------------------------------------------------------------

def display_box_plot(
    dataframe: pd.DataFrame,
    *,
    x: str,
    y: str,
    color: str | None = None,
    title: str | None = None,
    x_label: str | None = None,
    y_label: str | None = None,
    color_map: dict[str, str] | None = None,
    hover_data: list[str] | None = None,
    height: int = 520,
) -> None:
    """
    Display an interactive box plot.

    Box plots show distribution, median, quartiles and potential
    outliers rather than only the mean.
    """

    if dataframe is None or dataframe.empty:
        st.info("No chart data is available.")
        return

    figure = px.box(
        dataframe,
        x=x,
        y=y,
        color=color,
        color_discrete_map=color_map,
        points="outliers",
        hover_data=hover_data,
    )

    figure.update_traces(
        marker_size=4,
        line_width=1.5,
    )

    _apply_layout(
        figure,
        title=title,
        x_title=x_label,
        y_title=y_label,
        height=height,
    )

    st.plotly_chart(
        figure,
        width="stretch",
        config={
            "displaylogo": False,
            "responsive": True,
        },
    )


# ---------------------------------------------------------------------
# Violin plot
# ---------------------------------------------------------------------

def display_violin_plot(
    dataframe: pd.DataFrame,
    *,
    x: str,
    y: str,
    color: str | None = None,
    title: str | None = None,
    color_map: dict[str, str] | None = None,
    height: int = 520,
) -> None:
    """
    Display an interactive violin plot showing the full distribution.
    """

    if dataframe is None or dataframe.empty:
        st.info("No chart data is available.")
        return

    figure = px.violin(
        dataframe,
        x=x,
        y=y,
        color=color,
        color_discrete_map=color_map,
        box=True,
        points=False,
    )

    figure.update_traces(
        meanline_visible=True,
    )

    _apply_layout(
        figure,
        title=title,
        height=height,
    )

    st.plotly_chart(
        figure,
        width="stretch",
        config={
            "displaylogo": False,
            "responsive": True,
        },
    )


# ---------------------------------------------------------------------
# Donut / pie chart
# ---------------------------------------------------------------------

def display_donut_chart(
    dataframe: pd.DataFrame,
    *,
    names: str,
    values: str,
    title: str,
    color_map: dict[str, str] | None = None,
    hole: float = 0.55,
    height: int = 430,
) -> None:
    """
    Display an interactive donut chart.

    Donut charts are reserved for composition/proportion data,
    rather than statistical comparisons.
    """

    if dataframe is None or dataframe.empty:
        st.info("No chart data is available.")
        return

    figure = px.pie(
        dataframe,
        names=names,
        values=values,
        hole=hole,
        color=names,
        color_discrete_map=color_map,
    )

    figure.update_traces(
        textposition="inside",
        textinfo="percent+label",
        hovertemplate=(
            "<b>%{label}</b><br>"
            "Count: %{value:,}<br>"
            "Share: %{percent}<extra></extra>"
        ),
    )

    _apply_layout(
        figure,
        title=title,
        height=height,
    )

    st.plotly_chart(
        figure,
        width="stretch",
        config={
            "displaylogo": False,
            "responsive": True,
        },
    )


# ---------------------------------------------------------------------
# Scatter plot
# ---------------------------------------------------------------------

def display_scatter_chart(
    dataframe: pd.DataFrame,
    *,
    x: str,
    y: str,
    color: str | None = None,
    symbol: str | None = None,
    title: str | None = None,
    x_label: str | None = None,
    y_label: str | None = None,
    color_map: dict[str, str] | None = None,
    hover_data: list[str] | None = None,
    height: int = 500,
) -> None:
    """
    Display an interactive scatter plot.
    """

    if dataframe is None or dataframe.empty:
        st.info("No chart data is available.")
        return

    figure = px.scatter(
        dataframe,
        x=x,
        y=y,
        color=color,
        symbol=symbol,
        color_discrete_map=color_map,
        hover_data=hover_data,
    )

    figure.update_traces(
        marker={
            "size": 10,
            "line": {
                "width": 0.8,
                "color": "white",
            },
        }
    )

    _apply_layout(
        figure,
        title=title,
        x_title=x_label,
        y_title=y_label,
        height=height,
    )

    st.plotly_chart(
        figure,
        width="stretch",
        config={
            "displaylogo": False,
            "responsive": True,
        },
    )