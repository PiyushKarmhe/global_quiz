"""
Interactive chart components for Around the Globe Quiz.

Presentation-only helpers: statistical calculations happen elsewhere,
these functions only turn already-computed results into themed,
interactive Plotly figures.

Design notes
------------
* Transparent figure backgrounds so the glass panel shows through; each
  chart sits in a rounded card styled in ui/styles.py.
* Colour-blind-safe Okabe-Ito hues, brightened for a dark background.
  Colour is never the only cue: scatter plots keep distinct marker
  symbols, tables prefix PASS/CHECK with symbols, and legends are shown.
* Every public function keeps its original signature; new options are
  optional keyword arguments added at the end.
"""

from __future__ import annotations

import re
from typing import Anyc

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


# ---------------------------------------------------------------------
# Palette (Okabe-Ito hues, lightened for dark backgrounds)
# ---------------------------------------------------------------------

COLORS = {
    "blue": "#4AA8E8",
    "orange": "#F0A818",
    "green": "#18B488",
    "vermillion": "#E8691B",
    "purple": "#E08FBC",
    "sky": "#9AD8F5",
    "yellow": "#F0E442",
    "black": "#E6EDF5",   # "black" is light text on this theme
    "grey": "#9AA7B6",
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

# Used when a chart has many unlabelled categories.
CATEGORICAL = [
    COLORS["blue"], COLORS["orange"], COLORS["green"], COLORS["vermillion"],
    COLORS["purple"], COLORS["sky"], COLORS["yellow"], COLORS["grey"],
    "#B7A6F6", "#7BD389", "#F6B58B", "#6FD6D6",
]

SEQUENTIAL = [[0.0, "#12466E"], [0.5, "#1E86BF"], [1.0, "#83E4FF"]]
HEATMAP_SCALE = ["#0B2A47", "#124E7C", "#1773AB", "#1E8BCB"]

THEME = {
    "font": "#E6EDF5",
    "muted": "#B4C2D3",
    "grid": "rgba(170,190,215,.14)",
    "axis": "rgba(170,190,215,.38)",
    "zero": "rgba(255,255,255,.45)",
    "panel": "#0D2038",
    "accent": "#19A7E0",
}

FONT = "Inter, system-ui, -apple-system, 'Segoe UI', sans-serif"

_LEVELS = {"easy": "Easy", "medium": "Medium", "hard": "Hard"}


# ---------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------

def _slug(text: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "chart").lower()).strip("-")


def _wants_percent(column: Any, y_format: str | None) -> bool:
    if y_format is not None:
        return y_format == "percent"
    return isinstance(column, str) and (
        "accuracy" in column.lower() or column.lower().endswith("_rate")
    )


def _numeric_values(figure: go.Figure, axis: str) -> list[float]:
    values: list[float] = []
    for trace in figure.data:
        data = getattr(trace, axis, None)
        if data is None:
            continue
        try:
            values.extend(float(v) for v in data if v is not None)
        except (TypeError, ValueError):
            continue
    return values


def _prettify_categories(figure: go.Figure, axis: str) -> None:
    """
    Display category labels without underscores ("life_expectancy_ranking"
    -> "life expectancy ranking") and Title-case difficulty levels.
    Underlying data and hover text are not changed.
    """

    seen: list[str] = []
    for trace in figure.data:
        data = getattr(trace, axis, None)
        if data is None:
            continue
        for value in data:
            if isinstance(value, str) and value not in seen:
                seen.append(value)

    if not seen:
        return

    def pretty(value: str) -> str:
        if value in _LEVELS:
            return _LEVELS[value]
        return value.replace("_", " ")

    labels = [pretty(v) for v in seen]
    if labels == seen:
        return

    update = figure.update_xaxes if axis == "x" else figure.update_yaxes
    update(tickmode="array", tickvals=seen, ticktext=labels)


def _title_case_levels(figure: go.Figure) -> None:
    """Legend entries: easy -> Easy (hover keeps the raw value)."""
    for trace in figure.data:
        if getattr(trace, "name", None) in _LEVELS:
            trace.name = _LEVELS[trace.name]


def _apply_layout(
    figure: go.Figure,
    *,
    title: str | None = None,
    x_title: str | None = None,
    y_title: str | None = None,
    height: int = 480,
) -> go.Figure:
    """Apply the standard dark-glass visual layout."""

    has_legend = len(figure.data) > 1 or any(
        getattr(t, "showlegend", None) for t in figure.data
    )

    figure.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        colorway=CATEGORICAL,
        height=height,
        font={"family": FONT, "size": 13, "color": THEME["font"]},
        title={
            "text": title or "",
            "x": 0.02,
            "xanchor": "left",
            "y": 0.97,
            "yanchor": "top",
            "font": {"size": 19, "color": "#FFFFFF"},
        },
        margin={"l": 70, "r": 30, "t": 96 if has_legend else 72, "b": 70},
        hoverlabel={
            "bgcolor": THEME["panel"],
            "bordercolor": THEME["accent"],
            "font": {"family": FONT, "size": 13, "color": "#FFFFFF"},
        },
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.0,
            "xanchor": "left",
            "x": 0,
            "bgcolor": "rgba(0,0,0,0)",
            "font": {"size": 12, "color": THEME["font"]},
            "title": {"font": {"size": 12, "color": THEME["muted"]}},
        },
        modebar={
            "bgcolor": "rgba(0,0,0,0)",
            "color": THEME["muted"],
            "activecolor": "#83E4FF",
        },
    )

    figure.update_xaxes(
        showgrid=False,
        linecolor=THEME["axis"],
        tickcolor=THEME["axis"],
        ticks="outside",
        tickfont={"size": 12, "color": THEME["muted"]},
        title_font={"size": 13, "color": THEME["font"]},
        automargin=True,
    )
    figure.update_yaxes(
        showgrid=True,
        gridcolor=THEME["grid"],
        zeroline=False,
        linecolor="rgba(0,0,0,0)",
        tickfont={"size": 12, "color": THEME["muted"]},
        title_font={"size": 13, "color": THEME["font"]},
        automargin=True,
    )

    if x_title:
        figure.update_xaxes(title_text=x_title)
    if y_title:
        figure.update_yaxes(title_text=y_title)

    # Rounded bars where the installed Plotly supports it.
    try:
        figure.update_layout(barcornerradius=7)
    except (ValueError, TypeError):
        pass

    # A visible zero line whenever data go negative (e.g. calibration error).
    negatives = [v for v in _numeric_values(figure, "y") if v < 0]
    if negatives:
        figure.update_yaxes(
            zeroline=True,
            zerolinewidth=1.5,
            zerolinecolor=THEME["zero"],
        )

    return figure


def _show(figure: go.Figure, title: str | None = None) -> None:
    """Render a figure. theme=None stops Streamlit overriding our colours."""

    st.plotly_chart(
        figure,
        width="stretch",
        theme=None,
        config={
            "displaylogo": False,
            "responsive": True,
            "modeBarButtonsToRemove": ["lasso2d", "select2d"],
            "toImageButtonOptions": {
                "format": "png",
                "scale": 2,
                "filename": _slug(title),
            },
        },
    )


def display_figure(
    figure: go.Figure,
    *,
    title: str | None = None,
    caption: str | None = None,
    height: int = 480,
) -> None:
    """Display any Plotly figure with the standard layout."""

    figure = _apply_layout(figure, title=title, height=height)
    _show(figure, title)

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
    y_format: str | None = None,
) -> None:
    """
    Interactive bar chart.

    Accuracy-like columns are shown as percentages automatically
    (override with y_format="percent" or y_format="raw").
    """

    if dataframe is None or dataframe.empty:
        st.info("No chart data is available.")
        return

    continuous_color = (
        color is not None
        and color in dataframe.columns
        and pd.api.types.is_numeric_dtype(dataframe[color])
    )

    kwargs: dict[str, Any] = {}
    if continuous_color:
        kwargs["color_continuous_scale"] = SEQUENTIAL
    else:
        kwargs["color_discrete_map"] = color_map
        kwargs["color_discrete_sequence"] = CATEGORICAL

    figure = px.bar(
        dataframe,
        x=x,
        y=y,
        color=color,
        text=text,
        hover_data=hover_data,
        barmode="group",
        **kwargs,
    )

    figure.update_traces(marker_line_width=0, opacity=0.96)
    if text:
        figure.update_traces(textposition="outside", cliponaxis=False)

    _apply_layout(
        figure,
        title=title,
        x_title=x_label,
        y_title=y_label,
        height=height,
    )

    figure.update_yaxes(rangemode="tozero")

    if _wants_percent(y, y_format):
        figure.update_yaxes(tickformat=".0%", hoverformat=".1%")

    if continuous_color:
        figure.update_layout(
            coloraxis_colorbar={
                "thickness": 12,
                "outlinewidth": 0,
                "tickfont": {"color": THEME["muted"]},
                "title": {"text": ""},
                "tickformat": ".0%" if _wants_percent(color, None) else None,
            }
        )

    _prettify_categories(figure, "x")
    _title_case_levels(figure)

    if dataframe[x].astype(str).nunique() > 5:
        figure.update_xaxes(tickangle=-30)

    _show(figure, title)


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
    Grouped Easy / Medium / Hard bar chart with consistent colours.
    """

    if dataframe is None or dataframe.empty:
        st.info("No chart data is available.")
        return

    figure = px.bar(
        dataframe,
        x=x,
        y=y,
        color="requested_difficulty",
        color_discrete_map=(color_map or DIFFICULTY_COLORS),
        category_orders={
            "requested_difficulty": ["easy", "medium", "hard"]
        },
        error_y=error_y,
        hover_data=hover_data,
        barmode="group",
    )

    figure.update_traces(marker_line_width=0, opacity=0.96)

    _apply_layout(
        figure,
        title=title,
        x_title="Question type",
        y_title=y_label,
        height=height,
    )

    figure.update_yaxes(rangemode="tozero")
    figure.update_layout(legend_title_text="Difficulty")
    figure.update_xaxes(tickangle=-30)

    _prettify_categories(figure, "x")
    _title_case_levels(figure)

    _show(figure, title)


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
    """Interactive line chart with markers."""

    if dataframe is None or dataframe.empty:
        st.info("No chart data is available.")
        return

    figure = px.line(
        dataframe,
        x=x,
        y=y,
        color=color,
        color_discrete_map=color_map,
        color_discrete_sequence=CATEGORICAL,
        markers=True,
        hover_data=hover_data,
    )

    figure.update_traces(
        marker={"size": 10, "line": {"width": 2, "color": THEME["panel"]}},
        line={"width": 3},
    )

    # Distinct dash styles so lines are separable without colour.
    for index, trace in enumerate(figure.data):
        trace.line.dash = ["solid", "dash", "dot", "dashdot"][index % 4]

    _apply_layout(
        figure,
        title=title,
        x_title=x_label,
        y_title=y_label,
        height=height,
    )

    _prettify_categories(figure, "x")
    _title_case_levels(figure)

    _show(figure, title)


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
    """Interactive heatmap with separated cells and printed values."""

    if dataframe is None or dataframe.empty:
        st.info("No chart data is available.")
        return

    figure = px.density_heatmap(
        dataframe,
        x=x,
        y=y,
        z=value,
        text_auto=value_format,
        color_continuous_scale=(color_scale or HEATMAP_SCALE),
        category_orders=(
            {x: ["easy", "medium", "hard"]}
            if set(dataframe[x].astype(str).unique())
            <= {"easy", "medium", "hard"}
            else None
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
        xgap=4,
        ygap=4,
        textfont={"color": "#FFFFFF", "size": 13},
        hovertemplate=(
            "<b>%{y}</b><br>"
            "%{x}<br>"
            f"{value}: %{{z:{value_format}}}"
            "<extra></extra>"
        ),
    )

    figure.update_xaxes(ticks="")
    figure.update_yaxes(showgrid=False, autorange="reversed")
    figure.update_layout(
        coloraxis_colorbar={
            "thickness": 12,
            "outlinewidth": 0,
            "tickfont": {"color": THEME["muted"]},
            "title": {"text": value.replace("_", " ").title(),
                      "font": {"color": THEME["muted"], "size": 12}},
        }
    )

    _prettify_categories(figure, "x")
    _prettify_categories(figure, "y")

    _show(figure, title)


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
    Interactive box plot: median, quartiles, outliers and the mean
    (dashed line) are all shown.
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
        color_discrete_sequence=CATEGORICAL,
        category_orders=(
            {color: ["easy", "medium", "hard"]}
            if color == "requested_difficulty" else None
        ),
        points="outliers",
        hover_data=hover_data,
    )

    figure.update_traces(
        boxmean=True,
        marker={"size": 4, "opacity": 0.65},
        line={"width": 1.6},
        opacity=0.92,
    )

    _apply_layout(
        figure,
        title=title,
        x_title=x_label,
        y_title=y_label,
        height=height,
    )

    if color == "requested_difficulty":
        figure.update_layout(legend_title_text="Difficulty")

    if dataframe[x].astype(str).nunique() > 5:
        figure.update_xaxes(tickangle=-30)

    _prettify_categories(figure, "x")
    _title_case_levels(figure)

    _show(figure, title)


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
    """Interactive violin plot showing the full distribution."""

    if dataframe is None or dataframe.empty:
        st.info("No chart data is available.")
        return

    figure = px.violin(
        dataframe,
        x=x,
        y=y,
        color=color,
        color_discrete_map=color_map,
        color_discrete_sequence=CATEGORICAL,
        box=True,
        points=False,
    )

    figure.update_traces(meanline_visible=True, opacity=0.9)

    _apply_layout(figure, title=title, height=height)

    _prettify_categories(figure, "x")
    _title_case_levels(figure)

    _show(figure, title)


# ---------------------------------------------------------------------
# Donut chart
# ---------------------------------------------------------------------

def display_donut_chart(
    dataframe: pd.DataFrame,
    *,
    names: str,
    values: str,
    title: str,
    color_map: dict[str, str] | None = None,
    hole: float = 0.58,
    height: int = 430,
) -> None:
    """
    Donut chart for composition data, with the total in the centre.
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
        color_discrete_sequence=CATEGORICAL,
    )

    figure.update_traces(
        sort=False,
        direction="clockwise",
        textposition="auto",
        textinfo="percent+label",
        insidetextorientation="horizontal",
        textfont={"size": 13, "color": "#FFFFFF"},
        marker={"line": {"color": THEME["panel"], "width": 3}},
        hovertemplate=(
            "<b>%{label}</b><br>"
            "Count: %{value:,}<br>"
            "Share: %{percent}<extra></extra>"
        ),
    )

    _apply_layout(figure, title=title, height=height)

    total = pd.to_numeric(dataframe[values], errors="coerce").sum()

    figure.add_annotation(
        text=(
            f"<b style='font-size:26px'>{total:,.0f}</b><br>"
            f"<span style='font-size:12px;color:{THEME['muted']}'>total</span>"
        ),
        x=0.5,
        y=0.5,
        showarrow=False,
        font={"color": "#FFFFFF"},
    )

    figure.update_layout(
        showlegend=True,
        legend={
            "orientation": "h",
            "yanchor": "top",
            "y": -0.02,
            "xanchor": "center",
            "x": 0.5,
        },
        margin={"l": 30, "r": 30, "t": 72, "b": 50},
    )

    _show(figure, title)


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
    diagonal: bool = False,
    diagonal_tolerance: float | None = None,
    y_format: str | None = None,
) -> None:
    """
    Interactive scatter plot.

    Optional
    --------
    diagonal:
        Draw the y = x reference line (e.g. perfect calibration) and
        use the same range on both axes so it is a true 45 degrees.
    diagonal_tolerance:
        With diagonal=True, shade a +/- tolerance band around it.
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
        color_discrete_sequence=CATEGORICAL,
        category_orders=(
            {color: ["easy", "medium", "hard"]}
            if color == "requested_difficulty" else None
        ),
        hover_data=hover_data,
    )

    figure.update_traces(
        marker={
            "size": 12,
            "opacity": 0.92,
            "line": {"width": 1.5, "color": THEME["panel"]},
        }
    )

    _apply_layout(
        figure,
        title=title,
        x_title=x_label,
        y_title=y_label,
        height=height,
    )

    if diagonal:
        xs = pd.to_numeric(dataframe[x], errors="coerce").dropna()
        ys = pd.to_numeric(dataframe[y], errors="coerce").dropna()
        low = float(min(xs.min(), ys.min()))
        high = float(max(xs.max(), ys.max()))
        pad = (high - low) * 0.06 or 0.05
        low, high = low - pad, high + pad

        traces = []
        if diagonal_tolerance:
            t = diagonal_tolerance
            traces.append(
                go.Scatter(
                    x=[low, high, high, low],
                    y=[low + t, high + t, high - t, low - t],
                    fill="toself",
                    fillcolor="rgba(131,228,255,.10)",
                    line={"width": 0},
                    mode="lines",
                    name=f"±{t:.2f} tolerance",
                    hoverinfo="skip",
                )
            )
        traces.append(
            go.Scatter(
                x=[low, high],
                y=[low, high],
                mode="lines",
                line={"color": "rgba(255,255,255,.6)", "dash": "dash", "width": 1.6},
                name="Ideal (observed = target)",
                hoverinfo="skip",
            )
        )
        # Draw reference marks underneath the data.
        original_count = len(figure.data)
        figure.add_traces(traces)
        ordered = list(figure.data)
        figure.data = tuple(ordered[original_count:]) + tuple(ordered[:original_count])
        figure.update_xaxes(range=[low, high])
        figure.update_yaxes(range=[low, high])
        figure.update_layout(margin={"t": 110})

    if _wants_percent(y, y_format):
        figure.update_yaxes(tickformat=".0%", hoverformat=".1%")

    _prettify_categories(figure, "x")
    _title_case_levels(figure)
    if color == "requested_difficulty":
        figure.update_layout(legend_title_text="Difficulty")

    _show(figure, title)