"""Plotly figure builders with one consistent, accessible visual style.

Colour rules:
- Categorical colours follow the entity (a business unit is always the same colour),
  assigned in a fixed, colour-vision-deficiency-checked order - never by rank.
- One series -> one colour. Ordered categories (pipeline stages) -> one-hue ramp.
- Status colours (good / warning / critical) are reserved for status only.
"""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from . import domain
from .metrics import format_inr

CATEGORICAL = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
STAGE_RAMP = ["#84b9f3", "#519ced", "#257de0", "#1b64be", "#0f4a96"]  # light -> dark = early -> late
STATUS = {"good": "#0aac23", "warning": "#fbb315", "critical": "#dc3c3d"}

INK = "#191919"
INK_SECONDARY = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
SURFACE = "#ffffff"
FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'

COLOR_BY_ENTITY = {
    **{bu: CATEGORICAL[i] for i, bu in enumerate(domain.BUSINESS_UNITS)},
    **{region: CATEGORICAL[i] for i, region in enumerate(domain.REGIONS)},
    **{kind: CATEGORICAL[i] for i, kind in enumerate(domain.ACTIVITY_TYPES)},
}


def _base_layout(fig: go.Figure, height: int = 320, legend: bool = False) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=16, t=8, b=8),
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(family=FONT, size=13, color=INK),
        hoverlabel=dict(bgcolor=SURFACE, bordercolor=AXIS, font=dict(family=FONT, size=13, color=INK)),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0,
                    font=dict(color=INK_SECONDARY), title_text=""),
        barcornerradius=4,
        bargap=0.35,
    )
    axis_style = dict(gridcolor=GRID, linecolor=AXIS, zeroline=False, tickfont=dict(color=INK_SECONDARY),
                      title_font=dict(color=INK_SECONDARY))
    fig.update_xaxes(**axis_style)
    fig.update_yaxes(**axis_style)
    return fig


def empty_figure(message: str, height: int = 220) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=message, showarrow=False, font=dict(color=INK_SECONDARY, size=14),
                       xref="paper", yref="paper", x=0.5, y=0.5)
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _base_layout(fig, height)


def stage_funnel_chart(funnel: pd.DataFrame, height: int = 300) -> go.Figure:
    """Horizontal bars, stages top-to-bottom in process order, ordinal blue ramp."""
    if funnel["deals"].sum() == 0:
        return empty_figure("No open opportunities for the current filters")
    labels = [f"{format_inr(v)} · {d} deals" for v, d in zip(funnel["value"], funnel["deals"])]
    fig = go.Figure(go.Bar(
        x=funnel["value"], y=funnel["stage"], orientation="h",
        marker=dict(color=STAGE_RAMP[: len(funnel)]),
        text=labels, textposition="outside", cliponaxis=False, textfont=dict(color=INK),
        customdata=[[format_inr(v), d, format_inr(w)] for v, d, w in
                    zip(funnel["value"], funnel["deals"], funnel["weighted_value"])],
        hovertemplate="<b>%{y}</b><br>Value %{customdata[0]}<br>Deals %{customdata[1]}"
                      "<br>Weighted %{customdata[2]}<extra></extra>",
    ))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(showticklabels=False, showgrid=False, range=[0, funnel["value"].max() * 1.6])
    return _base_layout(fig, height)


def value_bar_chart(df: pd.DataFrame, category: str, value: str = "value", count: str | None = "deals",
                    height: int = 280, color_by_entity: bool = False) -> go.Figure:
    """Ranked horizontal bars of a money value by category."""
    if df.empty or df[value].sum() == 0:
        return empty_figure("No data for the current filters")
    colors = [COLOR_BY_ENTITY.get(c, CATEGORICAL[0]) for c in df[category]] if color_by_entity else CATEGORICAL[0]
    custom = [[format_inr(v), (df[count].iloc[i] if count else "")] for i, v in enumerate(df[value])]
    hover = "<b>%{y}</b><br>%{customdata[0]}" + ("<br>%{customdata[1]} deals" if count else "") + "<extra></extra>"
    fig = go.Figure(go.Bar(
        x=df[value], y=df[category], orientation="h", marker=dict(color=colors),
        text=[format_inr(v) for v in df[value]], textposition="outside", cliponaxis=False,
        textfont=dict(color=INK), customdata=custom, hovertemplate=hover,
    ))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(showticklabels=False, showgrid=False, range=[0, df[value].max() * 1.45])
    return _base_layout(fig, height)


def monthly_bookings_chart(df: pd.DataFrame, height: int = 280) -> go.Figure:
    if df.empty or df["won_value"].sum() == 0:
        return empty_figure("No deals won in the selected period")
    fig = go.Figure(go.Bar(
        x=df["month"], y=df["won_value"] / 1e7, marker=dict(color=CATEGORICAL[0]),
        customdata=[[format_inr(v), n] for v, n in zip(df["won_value"], df["won_deals"])],
        hovertemplate="<b>%{x|%b %Y}</b><br>Won %{customdata[0]}<br>%{customdata[1]} deals<extra></extra>",
    ))
    fig.update_xaxes(dtick="M1", tickformat="%b %Y", showgrid=False)
    fig.update_yaxes(tickprefix=domain.CURRENCY_SYMBOL, ticksuffix="Cr", tickformat="~g", nticks=5)
    return _base_layout(fig, height)


def activity_trend_chart(trend: pd.DataFrame, height: int = 320) -> go.Figure:
    """Stacked weekly bars by activity type; fixed colour per type, legend + hover."""
    if trend.empty or trend["count"].sum() == 0:
        return empty_figure("No completed activities in the selected period")
    fig = go.Figure()
    for kind in domain.ACTIVITY_TYPES:
        part = trend[trend["activity_type"] == kind]
        fig.add_bar(x=part["period"], y=part["count"], name=kind,
                    marker=dict(color=COLOR_BY_ENTITY[kind], line=dict(color=SURFACE, width=1)),
                    hovertemplate=f"<b>{kind}</b><br>Week of %{{x|%d %b}}<br>%{{y}} completed<extra></extra>")
    fig.update_layout(barmode="stack", hovermode="x unified", legend_traceorder="normal")
    fig.update_xaxes(showgrid=False, tickformat="%d %b")
    fig.update_yaxes(title_text="Completed activities")
    return _base_layout(fig, height, legend=True)


def demos_by_day_chart(demos: pd.DataFrame, start: pd.Timestamp, days: int = 7, height: int = 240) -> go.Figure:
    calendar = pd.date_range(start.normalize(), periods=days, freq="D")
    counts = (demos.groupby(demos["activity_datetime"].dt.normalize()).size()
              .reindex(calendar, fill_value=0)) if not demos.empty else pd.Series(0, index=calendar)
    fig = go.Figure(go.Bar(
        x=[d.strftime("%a<br>%d %b") for d in calendar], y=counts.values, marker=dict(color=CATEGORICAL[0]),
        text=counts.values, textposition="outside", cliponaxis=False, textfont=dict(color=INK),
        hovertemplate="<b>%{x}</b><br>%{y} demos<extra></extra>",
    ))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(showticklabels=False, showgrid=False, range=[0, max(1, counts.max()) * 1.3])
    return _base_layout(fig, height)


def rep_execution_scatter(card: pd.DataFrame, height: int = 360) -> go.Figure:
    """Effort (completed activities) vs outcome (won value): one colour, BU in the tooltip."""
    if card.empty:
        return empty_figure("No sales reps match the current filters")
    fig = go.Figure(go.Scatter(
        x=card["activities"], y=card["won_value"] / 1e7, mode="markers",
        marker=dict(size=12, color=CATEGORICAL[0], line=dict(color=SURFACE, width=2)),
        customdata=card[["rep_name", "business_unit", "region"]].assign(
            won=card["won_value"].map(format_inr),
            att=card["quota_attainment"].map(lambda v: f"{v:.0%}")).values,
        hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]} · %{customdata[2]}"
                      "<br>%{x} completed activities<br>Won %{customdata[3]} (%{customdata[4]} of quota)"
                      "<extra></extra>",
    ))
    fig.update_xaxes(title_text="Completed activities in period")
    fig.update_yaxes(title_text="Won value", tickprefix=domain.CURRENCY_SYMBOL, ticksuffix="Cr", tickformat="~g",
                     rangemode="tozero")
    return _base_layout(fig, height)


def quota_attainment_chart(card: pd.DataFrame, height: int | None = None) -> go.Figure:
    """Ranked bars of quota attainment with a 100% reference line."""
    if card.empty:
        return empty_figure("No sales reps match the current filters")
    df = card.sort_values("quota_attainment", ascending=False)
    height = height or max(260, 26 * len(df) + 40)
    fig = go.Figure(go.Bar(
        x=df["quota_attainment"], y=df["rep_name"], orientation="h", marker=dict(color=CATEGORICAL[0]),
        cliponaxis=False,
        text=[f"{v:.0%}" for v in df["quota_attainment"]], textposition="outside",
        textfont=dict(color=INK),
        customdata=df[["business_unit"]].assign(won=df["won_value"].map(format_inr),
                                                 quota=df["period_quota"].map(format_inr)).values,
        hovertemplate="<b>%{y}</b> · %{customdata[0]}<br>Won %{customdata[1]} of %{customdata[2]}"
                      "<extra></extra>",
    ))
    fig.add_vline(x=1, line=dict(color=INK_SECONDARY, width=1))
    fig.add_annotation(x=1, y=1.0, yref="paper", text="Quota", showarrow=False, yanchor="bottom",
                       font=dict(color=INK_SECONDARY, size=12))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(tickformat=".0%", range=[0, max(1.2, df["quota_attainment"].max() * 1.22)])
    fig = _base_layout(fig, height)
    fig.update_layout(bargap=0.3, margin=dict(t=28))
    return fig
