"""PNG-графики динамики для отчётов в Telegram (Plotly + Kaleido)."""

from __future__ import annotations

from typing import Sequence

from app.reporting.queries import TrendBucket

# Спокойная палитра под отчёты для менеджмента
COLOR_DONE = "#1a9d6f"
COLOR_FAILED = "#e76f51"
COLOR_USERS = "#457b9d"
COLOR_REVENUE = "#7b5ea7"
PLOT_BG = "#f8f9fb"
PAPER_BG = "#ffffff"
FONT = "Inter, Arial, sans-serif"


def _export_png(fig) -> bytes:
    return fig.to_image(
        format="png",
        width=1100,
        height=620,
        scale=2,
        engine="kaleido",
    )


def render_movement_chart(
    buckets: Sequence[TrendBucket],
    *,
    title: str,
    show_revenue_axis: bool = True,
) -> bytes:
    if not buckets:
        return _empty_chart(title)

    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    labels = [b.label for b in buckets]
    done = [b.orders_done for b in buckets]
    failed = [b.orders_failed for b in buckets]
    users = [b.new_users for b in buckets]
    revenue = [b.revenue_test_minor / 100 for b in buckets]
    has_revenue = show_revenue_axis and any(revenue)

    specs = [[{}], [{"secondary_y": True}]] if has_revenue else [[{}], [{}]]
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.12,
        row_heights=[0.62, 0.38],
        specs=specs,
        subplot_titles=("", "Новые семьи и выручка (тест)" if has_revenue else "Новые семьи"),
    )

    fig.add_trace(
        go.Bar(
            x=labels,
            y=done,
            name="Готово",
            marker_color=COLOR_DONE,
            marker_line_width=0,
            opacity=0.92,
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Bar(
            x=labels,
            y=failed,
            name="Сбой",
            marker_color=COLOR_FAILED,
            marker_line_width=0,
            opacity=0.88,
        ),
        row=1,
        col=1,
    )

    fig.add_trace(
        go.Scatter(
            x=labels,
            y=users,
            name="Новые семьи",
            mode="lines+markers",
            line=dict(color=COLOR_USERS, width=3),
            marker=dict(size=8, line=dict(width=1, color=PAPER_BG)),
        ),
        row=2,
        col=1,
        secondary_y=False,
    )

    if has_revenue:
        fig.add_trace(
            go.Scatter(
                x=labels,
                y=revenue,
                name="Выручка, ₽",
                mode="lines+markers",
                line=dict(color=COLOR_REVENUE, width=2.5, dash="dot"),
                marker=dict(size=7, symbol="diamond"),
            ),
            row=2,
            col=1,
            secondary_y=True,
        )
        fig.update_yaxes(title_text="₽", row=2, col=1, secondary_y=True, showgrid=False, color=COLOR_REVENUE)

    fig.update_layout(
        title=dict(text=title, x=0, xanchor="left", font=dict(size=20, family=FONT, color="#1f2933")),
        template="plotly_white",
        barmode="group",
        bargap=0.22,
        bargroupgap=0.08,
        font=dict(family=FONT, size=12, color="#3d4f5c"),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            x=0,
            bgcolor="rgba(255,255,255,0.85)",
            bordercolor="#e8ecf1",
            borderwidth=1,
        ),
        margin=dict(l=52, r=has_revenue and 56 or 40, t=88, b=44),
        plot_bgcolor=PLOT_BG,
        paper_bgcolor=PAPER_BG,
        hovermode="x unified",
    )
    fig.update_xaxes(showgrid=False, row=1, col=1)
    fig.update_xaxes(showgrid=False, tickangle=-25 if len(labels) > 6 else 0, row=2, col=1)
    fig.update_yaxes(title_text="Книги", row=1, col=1, gridcolor="#e4e9ef", zeroline=False, dtick=1)
    fig.update_yaxes(title_text="Семьи", row=2, col=1, gridcolor="#e4e9ef", zeroline=False, dtick=1)

    return _export_png(fig)


def _empty_chart(title: str) -> bytes:
    import plotly.graph_objects as go

    fig = go.Figure()
    fig.add_annotation(
        text="Нет данных за период",
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(size=16, family=FONT, color="#6b7c8a"),
    )
    fig.update_layout(
        title=dict(text=title, x=0, xanchor="left", font=dict(size=18, family=FONT)),
        plot_bgcolor=PLOT_BG,
        paper_bgcolor=PAPER_BG,
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        margin=dict(l=40, r=40, t=70, b=40),
        height=320,
        width=900,
    )
    return _export_png(fig)