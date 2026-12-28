from app.commerce.billing import format_rub
from app.reporting.queries import DigestSnapshot


def format_daily_digest(snap: DigestSnapshot, *, title: str = "Книги") -> str:
    lines = [
        f"📊 {title} · {snap.period_label}",
        "",
        f"{snap.health} Заказы: ✅ {snap.orders_done} готово · ❌ {snap.orders_failed} сбой · "
        f"⏳ {snap.orders_in_flight} в работе"
        + (f" (старейший {snap.oldest_in_flight})" if snap.oldest_in_flight else ""),
        f"Доставка: {snap.delivery_failed} failed · {snap.delivery_retries} повторов",
    ]
    if snap.attention:
        lines.append("")
        lines.append("Внимание:")
        for item in snap.attention:
            lines.append(f"• {item}")
    product = f"Продукт: +{snap.new_users} пользователей"
    if snap.top_theme:
        product += f" · топ тема «{snap.top_theme}» ({snap.top_theme_count})"
    if snap.custom_theme_count:
        product += f" · custom {snap.custom_theme_count}"
    lines.extend(
        [
            "",
            product,
            f"Экономика (тест): {snap.payments_test_count} опл. · {format_rub(snap.payments_test_minor)} · "
            f"{snap.cost_median_label}",
            f"Поддержка: {snap.support_problems} проблем · {snap.support_active} активных тредов",
        ]
    )
    return "\n".join(lines)