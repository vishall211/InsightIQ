"""Shared Plotly styling for InsightIQ charts."""

from __future__ import annotations

import plotly.graph_objects as go

PALETTE = {
    "primary": "#176B87",
    "secondary": "#33A6B8",
    "accent": "#E89B45",
    "muted": "#8393A2",
    "grid": "#E7EDF2",
    "text": "#243746",
    "surface": "#FFFFFF",
}


DARK_PALETTE = {
    "primary": "#62C3D1",
    "secondary": "#76A8F4",
    "accent": "#F2B66D",
    "muted": "#9AABBA",
    "grid": "#304252",
    "text": "#E8F0F5",
    "surface": "#17232F",
}


def style_chart(figure: go.Figure, palette: dict[str, str] | None = None) -> go.Figure:
    """Apply consistent typography, grid, spacing, and interactive hover styling."""
    palette = palette or PALETTE
    figure.update_layout(
        font={
            "family": "Inter, ui-sans-serif, system-ui, sans-serif",
            "size": 13,
            "color": palette["text"],
        },
        colorway=[palette["primary"], palette["secondary"], palette["accent"], "#6E78B7"],
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor=palette["surface"],
        margin={"l": 18, "r": 20, "t": 58, "b": 28},
        title={"x": 0.015, "xanchor": "left", "font": {"size": 17}},
        hovermode="closest",
        hoverlabel={
            "bgcolor": palette["surface"],
            "bordercolor": palette["grid"],
            "font": {"color": palette["text"], "size": 13},
        },
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "x": 1, "xanchor": "right"},
        transition={"duration": 180, "easing": "cubic-in-out"},
    )
    figure.update_xaxes(
        showgrid=True,
        gridcolor=palette["grid"],
        zeroline=False,
        showline=False,
        automargin=True,
    )
    figure.update_yaxes(
        showgrid=True,
        gridcolor=palette["grid"],
        zeroline=False,
        showline=False,
        automargin=True,
    )
    return figure
