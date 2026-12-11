"""Financial insights from a user's transactions: monthly trend, category split,
savings rate, unusual spends and plain-language observations."""
from collections import defaultdict
from datetime import date
from statistics import mean, pstdev

from ..models import Transaction
from . import llm


def _month(d: date) -> str:
    return d.strftime("%Y-%m")


def build_insights(transactions: list[Transaction], months: int = 6) -> dict:
    by_month = defaultdict(lambda: {"income": 0.0, "expense": 0.0})
    by_cat_month = defaultdict(lambda: defaultdict(float))
    for t in transactions:
        m = _month(t.date)
        by_month[m][t.kind] += t.amount
        if t.kind == "expense":
            by_cat_month[m][t.category] += t.amount

    month_keys = sorted(by_month)[-months:]
    trend = [
        {
            "month": m,
            "income": round(by_month[m]["income"], 2),
            "expense": round(by_month[m]["expense"], 2),
            "savings": round(by_month[m]["income"] - by_month[m]["expense"], 2),
        }
        for m in month_keys
    ]

    current = month_keys[-1] if month_keys else None
    previous = month_keys[-2] if len(month_keys) > 1 else None
    cur_cats = by_cat_month.get(current, {}) if current else {}
    cur_expense = sum(cur_cats.values())
    categories = sorted(
        ({"category": c, "amount": round(a, 2), "share": round(a / cur_expense, 4) if cur_expense else 0}
         for c, a in cur_cats.items()),
        key=lambda x: x["amount"],
        reverse=True,
    )

    total_income = sum(p["income"] for p in trend)
    total_expense = sum(p["expense"] for p in trend)
    savings_rate = round((total_income - total_expense) / total_income, 4) if total_income else None

    observations: list[str] = []
    if current and previous:
        prev_cats = by_cat_month[previous]
        for cat, amt in cur_cats.items():
            before = prev_cats.get(cat, 0)
            if before >= 500 and amt > before * 1.3:
                observations.append(
                    f"{cat} spending is up {((amt - before) / before):.0%} versus last month "
                    f"(Rs {amt:,.0f} vs Rs {before:,.0f})."
                )
        prev_exp = by_month[previous]["expense"]
        if prev_exp and cur_expense < prev_exp * 0.9:
            observations.append(f"Total spending fell {(prev_exp - cur_expense) / prev_exp:.0%} from last month. Nice.")
    if savings_rate is not None:
        if savings_rate < 0:
            observations.append("You spent more than you earned over this period.")
        elif savings_rate < 0.2:
            observations.append(f"Your savings rate is {savings_rate:.0%}; 20% or more is a healthy target.")
        else:
            observations.append(f"Your savings rate is {savings_rate:.0%}, which is on track.")
    if categories and categories[0]["share"] > 0.4:
        top = categories[0]
        observations.append(f"{top['category']} makes up {top['share']:.0%} of this month's spending.")

    anomalies = _anomalies([t for t in transactions if t.kind == "expense"])

    return {
        "months": trend,
        "current_month": current,
        "current_month_categories": categories,
        "current_month_expense": round(cur_expense, 2),
        "savings_rate": savings_rate,
        "observations": observations,
        "anomalies": anomalies,
    }


def _anomalies(expenses: list[Transaction]) -> list[dict]:
    """Spends far above the user's usual amount for that category (z-score > 2.5)."""
    by_cat = defaultdict(list)
    for t in expenses:
        by_cat[t.category].append(t)
    flagged = []
    for cat, items in by_cat.items():
        if len(items) < 5:
            continue
        amounts = [t.amount for t in items]
        mu, sigma = mean(amounts), pstdev(amounts)
        if sigma == 0:
            continue
        for t in items:
            z = (t.amount - mu) / sigma
            if z > 2.5:
                flagged.append({
                    "id": t.id, "description": t.description, "amount": t.amount,
                    "category": cat, "date": t.date.isoformat(),
                    "typical": round(mu, 2),
                })
    return sorted(flagged, key=lambda x: x["date"], reverse=True)[:5]


def ai_summary(insights: dict, portfolio: dict | None = None) -> str | None:
    """A short natural-language summary, only when an LLM key is configured."""
    if not llm.llm_enabled():
        return None
    prompt = (
        "Here is a user's personal finance data (amounts in Indian rupees).\n"
        f"Monthly trend: {insights['months']}\n"
        f"This month's categories: {insights['current_month_categories'][:6]}\n"
        f"Savings rate: {insights['savings_rate']}\n"
        f"Portfolio: {portfolio}\n"
        "Write 3 short, specific, practical observations with numbers. No disclaimers, no headings."
    )
    return llm.complete(prompt, system="You are a concise personal finance assistant for Indian users.", max_tokens=250)
