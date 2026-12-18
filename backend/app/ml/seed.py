"""SYNTHETIC data generator for an Indian SME (clearly labelled is_synthetic=True).
Story baked in: healthy business whose revenue starts sliding in the last 3 months,
plus a few injected duplicate payments and outlier invoices (with ground-truth labels)."""
import math
import random
from datetime import date, timedelta
import numpy as np
from sqlalchemy.orm import Session
from .. import models as m
from .loans import emi

VENDORS = {"Raw Materials": ["Shree Metals", "Kaveri Plastics", "Anand Traders"],
           "Logistics": ["BlueDart Express", "Gati Cargo"],
           "Utilities": ["MSEDCL Power", "Airtel Business"],
           "Marketing": ["Google Ads", "Meta Ads", "PrintPoint Media"],
           "Software": ["Zoho Books", "Slack", "AWS India"],
           "Office & Admin": ["Staples India", "Amazon Business"]}
CUSTOMERS = ["Reliance Retail", "Tata Projects", "Mehta & Sons", "Nexa Distributors", "Patel Industries", "Urban Mart"]
DEPT = {"Raw Materials": "Operations", "Logistics": "Operations", "Utilities": "Admin", "Marketing": "Marketing",
        "Software": "IT", "Office & Admin": "Admin", "Rent": "Admin", "Salaries": "Operations", "Loan EMI": "Admin"}


def _first_of_month(today: date, back: int) -> date:
    y, mo = today.year, today.month - back
    while mo <= 0:
        mo += 12; y -= 1
    return date(y, mo, 1)


def create_demo_business(db: Session, user_id: int, name: str = "Sharma Industrial Supplies (Demo)") -> m.Business:
    rng = random.Random(42)
    nrng = np.random.default_rng(42)
    today = date.today()
    biz = m.Business(name=name, gstin="27ABCDE1234F1Z5", owner_id=user_id, opening_balance=1_100_000, is_demo=True)
    db.add(biz); db.flush()
    loan_start = _first_of_month(today, 8)
    loan = m.Loan(business_id=biz.id, lender="HDFC Bank (Term Loan)", principal=1_000_000, annual_rate=11.0,
                  tenure_months=36, start_date=loan_start, emi=emi(1_000_000, 11.0, 36))
    db.add(loan)
    txs = []

    def add(d, amt, typ, cat, desc, vendor=None, inj=0):
        txs.append(m.Transaction(business_id=biz.id, date=d, amount=round(amt, 2), type=typ, category=cat,
                                 department=DEPT.get(cat, "Sales") if typ == "expense" else "Sales",
                                 vendor=vendor, description=desc, is_synthetic=True, injected_anomaly=inj))

    N = 24
    for k in range(N, 0, -1):
        start = _first_of_month(today, k)
        nxt = _first_of_month(today, k - 1)
        days = (nxt - start).days
        idx = N - k
        season = 1 + 0.12 * math.sin(2 * math.pi * (start.month - 3) / 12)
        growth = 1 + 0.008 * idx
        shock = {3: 0.90, 2: 0.78, 1: 0.68}.get(k, 1.0)  # revenue slide in last 3 complete months
        rev = 700_000 * season * growth * shock
        parts = rng.randint(10, 16)
        w = nrng.dirichlet(np.ones(parts) * 4)
        for i in range(parts):
            c = rng.choice(CUSTOMERS)
            add(start + timedelta(days=rng.randint(0, days - 1)), rev * w[i], "income", "Sales",
                f"Invoice payment {c}", c)
        add(start, 80_000 * (1.10 if idx >= 12 else 1.0), "expense", "Rent", "Office & warehouse rent", "Landlord - Kalyan Estates")
        add(start + timedelta(days=min(days - 1, 27)), 250_000 * (1.05 if idx >= 14 else 1.0), "expense", "Salaries", "Monthly payroll")
        for cat, base, n in [("Raw Materials", 190_000, 5), ("Logistics", 38_000, 3), ("Utilities", 16_000, 2),
                             ("Marketing", 42_000, 3), ("Office & Admin", 14_000, 2)]:
            tot = base * growth * float(nrng.normal(1, 0.06)) * (1.35 if (cat == "Marketing" and k == 1) else 1)
            ww = nrng.dirichlet(np.ones(n) * 5)
            for i in range(n):
                v = rng.choice(VENDORS[cat])
                add(start + timedelta(days=rng.randint(0, days - 1)), tot * ww[i], "expense", cat, f"{cat} - {v}", v)
        for v, a in [("Zoho Books", 4_200), ("Slack", 6_800), ("AWS India", 18_500)]:
            add(start + timedelta(days=4), a * float(nrng.normal(1, 0.01)), "expense", "Software", f"{v} subscription", v)
        if start >= loan_start:
            add(start + timedelta(days=4), loan.emi, "expense", "Loan EMI", "HDFC term loan EMI", "HDFC Bank")
    # Current (partial) month so the Budget page has live data. Marketing is deliberately close to its limit.
    for cat, amt in [("Raw Materials", 118_000), ("Logistics", 21_000), ("Marketing", 38_500), ("Utilities", 9_000),
                     ("Software", 29_500), ("Office & Admin", 6_000)]:
        v = rng.choice(VENDORS[cat])
        add(date(today.year, today.month, 1) + timedelta(days=min(today.day - 1, 3)), amt, "expense", cat, f"{cat} - {v}", v)
    add(date(today.year, today.month, 1), 80_000 * 1.10, "expense", "Rent", "Office & warehouse rent", "Landlord - Kalyan Estates")
    add(date(today.year, today.month, 1) + timedelta(days=min(today.day - 1, 2)), 96_000, "income", "Sales", "Invoice payment Tata Projects", "Tata Projects")
    # Injected anomalies (ground truth labels)
    cands = [t for t in txs if t.type == "expense" and t.category == "Raw Materials" and t.date < today - timedelta(days=20)]
    for t in rng.sample(cands, 4):
        t.amount = round(t.amount * rng.uniform(5.5, 8), 2); t.injected_anomaly = 1
        t.description += " (rush order)"
    for t in rng.sample([c for c in cands if not c.injected_anomaly], 3):
        dup = m.Transaction(business_id=biz.id, date=t.date + timedelta(days=rng.randint(1, 3)), amount=t.amount, type="expense",
                            category=t.category, department=t.department, vendor=t.vendor, description=t.description,
                            is_synthetic=True, injected_anomaly=1)
        txs.append(dup)
    db.add_all(txs)
    # Budgets
    for cat, amt in [("Raw Materials", 200_000), ("Logistics", 40_000), ("Marketing", 45_000), ("Utilities", 18_000),
                     ("Software", 30_000), ("Office & Admin", 15_000)]:
        db.add(m.Budget(business_id=biz.id, category=cat, monthly_amount=amt, alert_threshold=0.8))
    # Invoices
    inv = []
    for i, (c, amt, due, st) in enumerate([
        ("Reliance Retail", 185_000, -34, "pending"), ("Mehta & Sons", 92_000, -12, "pending"),
        ("Tata Projects", 240_000, 9, "pending"), ("Urban Mart", 64_000, 21, "pending"), ("Patel Industries", 120_000, -60, "paid")]):
        sub = amt / 1.18
        inv.append(m.Invoice(business_id=biz.id, number=f"INV-2026-{100+i}", party=c, kind="receivable",
                             issue_date=today + timedelta(days=due - 30), due_date=today + timedelta(days=due),
                             subtotal=round(sub, 2), tax=round(amt - sub, 2), total=amt, status=st))
    for i, (v, amt, due) in enumerate([("Shree Metals", 210_000, 6), ("BlueDart Express", 38_000, 14), ("AWS India", 18_500, 25)]):
        sub = amt / 1.18
        inv.append(m.Invoice(business_id=biz.id, number=f"BILL-{7000+i}", party=v, kind="payable",
                             issue_date=today + timedelta(days=due - 30), due_date=today + timedelta(days=due),
                             subtotal=round(sub, 2), tax=round(amt - sub, 2), total=amt, status="pending"))
    db.add_all(inv)
    db.commit()
    return biz
