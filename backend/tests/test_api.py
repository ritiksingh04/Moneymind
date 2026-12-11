import os
from datetime import date

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_moneymind.db")

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app
from app.services.categorizer import categorize


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    with TestClient(app) as c:
        r = c.post("/api/auth/register", json={"email": "ritik@example.com", "name": "Ritik",
                                               "password": "secret123", "age": 22})
        assert r.status_code == 201
        c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
        yield c
    Base.metadata.drop_all(bind=engine)


@pytest.mark.parametrize("desc, cat", [
    ("UPI-SWIGGY-123@ybl", "Food & Dining"),
    ("Uber trip Noida", "Transport"),
    ("Netflix.com", "Entertainment"),
    ("Groww mutual fund SIP", "Investments"),
    ("Apollo Hospitals", "Health"),
    ("rent for december", "Rent"),
])
def test_categorizer(desc, cat):
    assert categorize(desc).category == cat


def test_auth_required():
    with TestClient(app) as c:
        assert c.get("/api/transactions").status_code == 401


def test_login(client):
    r = client.post("/api/auth/login", data={"username": "ritik@example.com", "password": "secret123"})
    assert r.status_code == 200
    bad = client.post("/api/auth/login", data={"username": "ritik@example.com", "password": "wrong-pass"})
    assert bad.status_code == 401


def test_transaction_flow_and_learning(client):
    r = client.post("/api/transactions", json={"description": "Zomato", "amount": 450, "date": str(date.today())})
    assert r.status_code == 201
    assert r.json()["category"] == "Food & Dining"
    assert r.json()["category_source"] == "ai"

    # user corrects an unknown merchant; the next similar one follows the correction
    r = client.post("/api/transactions", json={"description": "Sharma Ji Traders", "amount": 900, "date": str(date.today())})
    tx_id = r.json()["id"]
    client.patch(f"/api/transactions/{tx_id}", json={"category": "Groceries"})
    r = client.post("/api/transactions", json={"description": "Sharma Ji Traders Noida", "amount": 700, "date": str(date.today())})
    assert r.json()["category"] == "Groceries"
    assert r.json()["category_source"] == "user"

    client.post("/api/transactions", json={"kind": "income", "description": "Salary", "amount": 80000, "date": str(date.today())})
    insights = client.get("/api/insights").json()
    assert insights["current_month_expense"] == 2050
    assert insights["savings_rate"] > 0.9


def test_csv_import(client):
    csv_data = "date,description,amount\n2026-11-02,Uber ride,250\n03/11/2026,Salary credit,-75000\nbad,row,1\n"
    r = client.post("/api/transactions/import", files={"file": ("s.csv", csv_data, "text/csv")})
    body = r.json()
    assert body["imported"] == 2 and len(body["errors"]) == 1


def test_investments_and_recommendations(client):
    client.post("/api/investments", json={"name": "Reliance", "asset_class": "equity", "instrument": "stock",
                                          "units": 10, "buy_price": 2500, "current_price": 2900})
    client.post("/api/investments", json={"name": "Nifty 50 Index Fund", "asset_class": "equity",
                                          "instrument": "mutual_fund", "units": 100, "buy_price": 200, "current_price": 210})
    summary = client.get("/api/investments/summary").json()
    assert summary["invested"] == 45_000
    assert summary["current_value"] == 50_000
    recs = client.get("/api/investments/recommendations").json()
    types = {r["type"] for r in recs["recommendations"]}
    assert "rebalance" in types and "tax_saving" in types


def test_tax_endpoints(client):
    data = {"gross_salary": 1_450_000, "tds": 120_000, "deduction_80c": 150_000}
    r = client.post("/api/tax/compute", json=data).json()
    assert r["recommended_regime"] in ("old", "new")
    draft = client.post("/api/tax/itr-draft?regime=old", json=data).json()
    assert draft["PersonalInfo"]["OptingNewTaxRegime"] is False
    assert draft["PersonalInfo"]["Name"] == "Ritik"
