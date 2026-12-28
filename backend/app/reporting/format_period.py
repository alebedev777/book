from app.commerce.billing import format_rub
from app.reporting.format_digest import format_daily_digest
from app.reporting.queries import PeriodSnapshot


def _delta_line(current: int, previous: int | None, unit: str = "") -> str:
    if previous is None:
        return f"{current}{unit}"
    diff = current - previous
    if diff == 0:
        return f"{current}{unit} (= прошлый период)"
    sign = "+" if diff > 0 else ""
    return f"{current}{unit} ({sign}{diff}{unit} к прошлому)"


def format_period_digest(snap: PeriodSnapshot, *, title: str) -> str:
    lines = [
        f"📈 {title} · {snap.period_label}",
        "",
        "Итог периода:",
        f"✅ Готово: {_delta_line(snap.orders_done, snap.prev_orders_done)}",
        f"❌ Сбой: {_delta_line(snap.orders_failed, snap.prev_orders_failed)}",
        f"📝 Создано заказов: {snap.orders_created}",
        f"👤 Новые семьи: {_delta_line(snap.new_users, snap.prev_new_users)}",
        f"💳 Тест-выручка: {format_rub(snap.payments_test_minor)} "
        f"({_delta_line(snap.payments_test_count, snap.prev_payments_test_count)} оплат)",
    ]
    if snap.prev_payments_test_minor is not None:
        rev_diff = snap.payments_test_minor - snap.prev_payments_test_minor
        sign = "+" if rev_diff >= 0 else ""
        lines[-1] += f" · {sign}{format_rub(rev_diff)} к прошлому периоду"

    if snap.top_themes:
        lines.append("")
        lines.append("Темы:")
        for theme, count in snap.top_themes:
            lines.append(f"  · {theme} — {count}")
    if snap.custom_theme_count:
        lines.append(f"  · свои истории — {snap.custom_theme_count}")

    lines.extend(
        [
            "",
            f"Сейчас в работе: {snap.orders_in_flight}"
            + (f" (старейший {snap.oldest_in_flight})" if snap.oldest_in_flight else ""),
            f"Экономика: {snap.cost_median_label}",
            f"Поддержка: {snap.support_problems} проблем · {snap.support_active} тредов",
        ]
    )
    if snap.attention:
        lines.append("")
        lines.append("На радаре:")
        for item in snap.attention[:5]:
            lines.append(f"• {item}")
    lines.append("")
    lines.append("График динамики — следующим сообщением ↓")
    return "\n".join(lines)


def chart_caption(snap: PeriodSnapshot) -> str:
    total_done = sum(b.orders_done for b in snap.trend)
    total_failed = sum(b.orders_failed for b in snap.trend)
    return (
        f"Динамика · {snap.period_label}\n"
        f"Σ готово {total_done} · сбоев {total_failed} · семей +{snap.new_users}"
    )