from fastapi.testclient import TestClient
from app.main import app
from app.ml import loans, risk, simulator

c = TestClient(app)


def test_emi_and_gst():
    assert abs(loans.emi(1_000_000, 11, 36) - 32738.72) < 1
    assert loans.emi(120000, 0, 12) == 10000
    g = loans.gst(1000, 18); assert g["cgst"] == 90 and g["sgst"] == 90 and g["total"] == 1180
    assert loans.gst(1180, 18, inclusive=True)["base"] == 1000


def test_risk_levels():
    safe = dict(cash=5e6, avg_net_3m=1e5, rev_3m=1e6, rev_prev3=1e6, exp_3m=8e5, exp_prev3=8e5, emi=0, recv=1e5, overdue=0, pay30=0)
    bad = dict(cash=1e5, avg_net_3m=-2e5, rev_3m=4e5, rev_prev3=6e5, exp_3m=6e5, exp_prev3=5e5, emi=1.5e5, recv=1e5, overdue=8e4, pay30=0)
    assert risk.assess(safe)["level"] == "Low"
    assert risk.assess(bad)["level"] in ("High", "Critical") and risk.assess(bad)["reasons"]


def test_simulator_monotonic():
    base = dict(cash=1e6, monthly_rev=5e5, monthly_exp=4e5, rev_vol=0.1)
    a = simulator.simulate(base, {}, runs=200); b = simulator.simulate(base, {"revenue_change_pct": -30}, runs=200)
    assert b["end_cash"] < a["end_cash"] and b["prob_cash_negative"] >= a["prob_cash_negative"]


def test_full_flow():
    r = c.post("/api/v1/auth/register", json={"email": "t@x.com", "name": "Test", "password": "password123"})
    assert r.status_code == 200
    H = {"Authorization": "Bearer " + r.json()["token"]}
    assert c.get("/api/v1/businesses").status_code == 401
    bid = c.post("/api/v1/businesses/demo", headers=H).json()["id"]
    b = f"/api/v1/businesses/{bid}"
    d = c.get(b + "/dashboard", headers=H).json()
    assert d["cash"] > 0 and d["risk"]["level"] in ("Low", "Moderate", "High", "Critical")
    f = c.get(b + "/forecast", headers=H).json()
    assert f["revenue"]["ok"] and len(f["revenue"]["forecast"]) == 3
    assert c.post(b + "/anomalies/run", headers=H).json()["flagged"] > 0
    ev = c.get(b + "/anomalies/evaluate", headers=H).json(); assert ev["ok"] and ev["recall"] > 0
    assert "answer" in c.post(b + "/assistant", headers=H, json={"question": "Which invoices are overdue?"}).json()
    assert c.post(b + "/simulate", headers=H, json={"revenue_change_pct": -20}).json()["label"].startswith("SIMULATION")
    # another user must not see this business
    r2 = c.post("/api/v1/auth/register", json={"email": "u@x.com", "name": "Other", "password": "password123"})
    H2 = {"Authorization": "Bearer " + r2.json()["token"]}
    assert c.get(b + "/dashboard", headers=H2).status_code == 404
    # validation
    assert c.post(b + "/transactions", headers=H, json={"date": "2026-01-01", "amount": -5, "type": "expense"}).status_code == 422
