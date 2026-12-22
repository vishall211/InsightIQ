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


def style_chart(figure: go.Figure) -> go.Figure:
    """Apply consistent typography, grid, spacing, and interactive hover styling."""
    figure.update_layout(
        font={
            "family": "Inter, ui-sans-serif, system-ui, sans-serif",
            "size": 13,
            "color": PALETTE["text"],
        },
        colorway=[PALETTE["primary"], PALETTE["secondary"], PALETTE["accent"], "#6E78B7"],
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor=PALETTE["surface"],
        margin={"l": 18, "r": 20, "t": 58, "b": 28},
        title={"x": 0.015, "xanchor": "left", "font": {"size": 17}},
        hovermode="closest",
        hoverlabel={
            "bgcolor": PALETTE["surface"],
            "bordercolor": PALETTE["grid"],
            "font": {"color": PALETTE["text"], "size": 13},
        },
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "x": 1, "xanchor": "right"},
        transition={"duration": 180, "easing": "cubic-in-out"},
    )
    figure.update_xaxes(
        showgrid=True,
        gridcolor=PALETTE["grid"],
        zeroline=False,
        showline=False,
        automargin=True,
    )
    figure.update_yaxes(
        showgrid=True,
        gridcolor=PALETTE["grid"],
        zeroline=False,
        showline=False,
        automargin=True,
    )
    return figure
