"""Create a demo account with 6 months of transactions and a small portfolio.

Usage (from the backend folder): python -m scripts.seed_demo
Login: demo@moneymind.app / demo12345
"""
import random
from datetime import date, timedelta

from app.auth import hash_password
from app.database import Base, SessionLocal, engine
from app.models import Holding, Transaction, User
from app.services.categorizer import categorize

EMAIL, PASSWORD = "demo@moneymind.app", "demo12345"

MONTHLY = [  # description, low, high, times per month
    ("Swiggy order", 250, 700, 6),
    ("Zomato", 200, 650, 4),
    ("Blinkit groceries", 400, 1500, 4),
    ("DMart", 1500, 3500, 1),
    ("Uber ride", 150, 450, 5),
    ("Delhi Metro recharge", 500, 500, 1),
    ("Jio recharge", 349, 349, 1),
    ("BSES electricity bill", 1200, 2800, 1),
    ("Netflix subscription", 199, 199, 1),
    ("Spotify premium", 119, 119, 1),
    ("Amazon purchase", 500, 4000, 2),
    ("Apollo pharmacy", 200, 900, 1),
    ("Groww SIP", 5000, 5000, 1),
    ("house rent", 15000, 15000, 1),
]


def run() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    old = db.query(User).filter_by(email=EMAIL).first()
    if old:
        db.delete(old)
        db.commit()

    user = User(email=EMAIL, name="Demo User", password_hash=hash_password(PASSWORD), age=24, risk_profile="moderate")
    db.add(user)
    db.flush()

    rng = random.Random(42)
    real_today = date.today()
    today = real_today.replace(day=1)
    for back in range(5, -1, -1):
        month_start = (today - timedelta(days=back * 30)).replace(day=1)
        days = 28
        db.add(Transaction(user_id=user.id, kind="income", description="Salary credit", amount=85000,
                           category="Salary", category_source="ai", date=month_start))
        for desc, lo, hi, n in MONTHLY:
            for _ in range(n):
                amount = round(rng.uniform(lo, hi), 0)
                p = categorize(desc)
                db.add(Transaction(user_id=user.id, kind="expense", description=desc, amount=amount,
                                   category=p.category, category_source=p.source, category_confidence=p.confidence,
                                   date=min(real_today, month_start + timedelta(days=rng.randrange(days)))))
    # one unusual spend for the anomaly detector
    db.add(Transaction(user_id=user.id, kind="expense", description="Amazon purchase - new laptop", amount=68000,
                       category="Shopping", category_source="ai", date=real_today))

    holdings = [
        ("Nifty 50 Index Fund", "equity", "mutual_fund", 520, 210, 248),
        ("HDFC Bank", "equity", "stock", 30, 1550, 1720),
        ("Axis ELSS Tax Saver", "equity", "elss", 900, 78, 91),
        ("PPF", "debt", "ppf", 1, 60000, 64200),
        ("Sovereign Gold Bond", "gold", "sgb", 4, 6200, 7400),
        ("Savings account", "cash", "savings", 1, 40000, 40000),
    ]
    for name, cls, inst, units, buy, cur in holdings:
        db.add(Holding(user_id=user.id, name=name, asset_class=cls, instrument=inst, units=units,
                       buy_price=buy, current_price=cur, buy_date=today - timedelta(days=300)))
    db.commit()
    print(f"Demo account ready: {EMAIL} / {PASSWORD}")


if __name__ == "__main__":
    run()
