"""Intervals for recurring book ideas."""

INTERVAL_LABELS = {
    1: "Каждый день",
    3: "Раз в 3 дня",
    7: "Раз в неделю",
    14: "Раз в две недели",
    30: "Раз в 30 дней",
}

# Keep older subscriptions working while offering the new choices.
SELECTABLE_INTERVALS = (1, 3, 7)
