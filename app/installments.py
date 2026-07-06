import calendar
from datetime import date


def _add_months(d: date, n: int) -> date:
    month_index = d.month - 1 + n
    year = d.year + month_index // 12
    month = month_index % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def compute_installments(purchase_date: date | None, installment_months: int, purchased_price: float | None, currency: str):
    if not purchase_date or not purchased_price:
        return []

    base = round(purchased_price / installment_months, 2)
    installments = []
    running_total = 0.0
    for i in range(installment_months):
        is_last = i == installment_months - 1
        amount = round(purchased_price - running_total, 2) if is_last else base
        running_total += amount
        installments.append({
            "number": i + 1,
            "due_date": _add_months(purchase_date, i).isoformat(),
            "amount": amount,
            "currency": currency,
        })
    return installments
