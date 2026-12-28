"""PNG-графики динамики для отчётов в Telegram."""

from __future__ import annotations

import io
from typing import Sequence

from app.reporting.queries import TrendBucket

# Цвета в духе спокойной ops-панели
COLOR_DONE = "#2e7d5a"
COLOR_FAILED = "#c45c4a"
COLOR_USERS = "#3d6b9e"
COLOR_REVENUE = "#8b6bb8"
BG = "#f7f8fa"
GRID = "#e2e6ec"


def render_movement_chart(
    buckets: Sequence[TrendBucket],
    *,
    title: str,
    show_revenue_axis: bool = True,
) -> bytes:
    if not buckets:
        return _empty_chart(title)

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator

    labels = [b.label for b in buckets]
    done = [b.orders_done for b in buckets]
    failed = [b.orders_failed for b in buckets]
    users = [b.new_users for b in buckets]
    revenue = [b.revenue_test_minor / 100 for b in buckets]

    fig, ax1 = plt.subplots(figsize=(10, 5.2), facecolor=BG)
    ax1.set_facecolor(BG)
    x = range(len(labels))
    width = 0.36
    ax1.bar([i - width / 2 for i in x], done, width=width, label="Готово", color=COLOR_DONE, zorder=3)
    ax1.bar([i + width / 2 for i in x], failed, width=width, label="Сбой", color=COLOR_FAILED, zorder=3)
    ax1.set_xticks(list(x))
    ax1.set_xticklabels(labels, rotation=30 if len(labels) > 7 else 0, ha="right", fontsize=9)
    ax1.set_ylabel("Книги", fontsize=10)
    ax1.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax1.grid(axis="y", color=GRID, linestyle="-", linewidth=0.8, zorder=0)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    lines = []
    ax2 = ax1.twinx()
    (line_users,) = ax2.plot(list(x), users, color=COLOR_USERS, marker="o", linewidth=2, label="Новые семьи")
    lines.append(line_users)
    ax2.set_ylabel("Новые пользователи", color=COLOR_USERS, fontsize=10)
    ax2.tick_params(axis="y", labelcolor=COLOR_USERS)
    ax2.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax2.spines["top"].set_visible(False)

    if show_revenue_axis and any(revenue):
        ax3 = ax1.twinx()
        ax3.spines["right"].set_position(("outward", 48))
        (line_rev,) = ax3.plot(
            list(x), revenue, color=COLOR_REVENUE, marker="s", linewidth=1.8, linestyle="--", label="Выручка тест, ₽"
        )
        lines.append(line_rev)
        ax3.set_ylabel("₽ тест", color=COLOR_REVENUE, fontsize=10)
        ax3.tick_params(axis="y", labelcolor=COLOR_REVENUE)

    ax1.set_title(title, fontsize=13, fontweight="600", pad=12, loc="left")
    bar_labels = ax1.get_legend_handles_labels()
    all_handles = bar_labels[0] + lines
    all_names = bar_labels[1] + [ln.get_label() for ln in lines]
    ax1.legend(all_handles, all_names, loc="upper left", frameon=True, facecolor="white", framealpha=0.92, fontsize=9)
    fig.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=144, facecolor=BG)
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()


def _empty_chart(title: str) -> bytes:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 3), facecolor=BG)
    ax.set_facecolor(BG)
    ax.text(0.5, 0.5, "Нет данных за период", ha="center", va="center", fontsize=12)
    ax.set_title(title, loc="left", fontweight="600")
    ax.axis("off")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120, facecolor=BG)
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()