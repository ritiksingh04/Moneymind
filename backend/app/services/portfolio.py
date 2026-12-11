"""Investment monitoring and rule-based recommendations.

Recommendations compare the current asset allocation with a target allocation
derived from the user's age and risk profile, and check common Indian
tax-saving and safety-net gaps. They are educational suggestions, not
financial advice.
"""
from collections import defaultdict

from ..models import Holding, Transaction

TAX_SAVING_INSTRUMENTS = {"elss", "ppf", "epf", "nps", "tax_saver_fd", "life_insurance"}
REBALANCE_THRESHOLD = 0.10  # 10 percentage points off target


def holding_metrics(h: Holding) -> dict:
    invested = h.units * h.buy_price
    value = h.units * h.current_price
    gain = value - invested
    return {
        "invested": round(invested, 2),
        "current_value": round(value, 2),
        "gain": round(gain, 2),
        "gain_pct": round(gain / invested, 4) if invested else 0.0,
    }


def portfolio_summary(holdings: list[Holding]) -> dict:
    invested = value = 0.0
    by_class = defaultdict(float)
    best = worst = None
    for h in holdings:
        m = holding_metrics(h)
        invested += m["invested"]
        value += m["current_value"]
        by_class[h.asset_class] += m["current_value"]
        entry = {"name": h.name, "gain_pct": m["gain_pct"]}
        if best is None or m["gain_pct"] > best["gain_pct"]:
            best = entry
        if worst is None or m["gain_pct"] < worst["gain_pct"]:
            worst = entry
    allocation = {k: round(v / value, 4) for k, v in by_class.items()} if value else {}
    return {
        "invested": round(invested, 2),
        "current_value": round(value, 2),
        "gain": round(value - invested, 2),
        "gain_pct": round((value - invested) / invested, 4) if invested else 0.0,
        "allocation": allocation,
        "best": best,
        "worst": worst,
        "count": len(holdings),
    }


def target_allocation(age: int | None, risk: str) -> dict:
    """Equity share starts from the '100 minus age' rule, adjusted for risk appetite."""
    age = age or 30
    equity = 100 - age
    equity += {"conservative": -15, "moderate": 0, "aggressive": 10}.get(risk, 0)
    equity = max(20, min(85, equity)) / 100
    gold = 0.10
    cash = 0.05
    debt = round(1 - equity - gold - cash, 2)
    return {"equity": round(equity, 2), "debt": debt, "gold": gold, "cash": cash}


def recommendations(holdings: list[Holding], transactions: list[Transaction], age: int | None, risk: str) -> dict:
    summary = portfolio_summary(holdings)
    target = target_allocation(age, risk)
    recs: list[dict] = []

    # 1. allocation drift
    if summary["current_value"] > 0:
        for cls, goal in target.items():
            actual = summary["allocation"].get(cls, 0.0)
            diff = actual - goal
            if abs(diff) >= REBALANCE_THRESHOLD:
                amount = abs(diff) * summary["current_value"]
                action = "Reduce" if diff > 0 else "Increase"
                recs.append({
                    "type": "rebalance",
                    "priority": "high" if abs(diff) >= 0.2 else "medium",
                    "title": f"{action} {cls.replace('_', ' ')} allocation",
                    "detail": f"{cls.title()} is {actual:.0%} of your portfolio against a {goal:.0%} target "
                              f"for your profile. Shifting about Rs {amount:,.0f} brings it back in line.",
                })

    # 2. emergency fund: 6 months of average expenses
    monthly = defaultdict(float)
    for t in transactions:
        if t.kind == "expense" and t.category != "Investments":
            monthly[t.date.strftime("%Y-%m")] += t.amount
    avg_expense = sum(monthly.values()) / len(monthly) if monthly else 0
    liquid = sum(h.units * h.current_price for h in holdings
                 if h.asset_class == "cash" or h.instrument in {"liquid_fund", "savings", "fd"})
    if avg_expense and liquid < 6 * avg_expense:
        recs.append({
            "type": "emergency_fund",
            "priority": "high",
            "title": "Build your emergency fund",
            "detail": f"You hold about Rs {liquid:,.0f} in liquid assets; 6 months of expenses is about "
                      f"Rs {6 * avg_expense:,.0f}. Park the gap in a savings account, liquid fund or FD.",
        })

    # 3. tax-saving (80C) investments
    tax_saving = sum(h.units * h.buy_price for h in holdings if h.instrument in TAX_SAVING_INSTRUMENTS)
    if tax_saving < 150_000:
        recs.append({
            "type": "tax_saving",
            "priority": "medium",
            "title": "Use your 80C limit (old regime)",
            "detail": f"About Rs {tax_saving:,.0f} sits in 80C-eligible instruments. If you file under the old "
                      f"regime, up to Rs {150_000 - tax_saving:,.0f} more in ELSS/PPF/EPF reduces your tax.",
        })

    # 4. concentration risk
    if summary["current_value"] > 0:
        for h in holdings:
            share = h.units * h.current_price / summary["current_value"]
            # funds are already diversified; flag only single stocks
            if share > 0.20 and h.asset_class == "equity" and h.instrument == "stock" and len(holdings) > 1:
                recs.append({
                    "type": "concentration",
                    "priority": "medium",
                    "title": f"{h.name} is {share:.0%} of your portfolio",
                    "detail": "A single stock above 20% of your portfolio adds risk. Consider spreading it across "
                              "diversified funds.",
                })

    # 5. no equity at a young age
    if summary["current_value"] > 0 and summary["allocation"].get("equity", 0) == 0 and (age or 30) < 45:
        recs.append({
            "type": "growth",
            "priority": "medium",
            "title": "Start a monthly SIP in an index fund",
            "detail": "With no equity exposure, long-term growth may lag inflation. A Nifty 50 index fund SIP is a low-cost start.",
        })

    order = {"high": 0, "medium": 1, "low": 2}
    recs.sort(key=lambda r: order[r["priority"]])
    return {"summary": summary, "target_allocation": target, "recommendations": recs}
