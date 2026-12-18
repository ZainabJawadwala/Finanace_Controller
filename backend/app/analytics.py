"""Plain financial calculations (pandas/SQL). Deliberately NOT labelled AI."""
from datetime import date, timedelta
import pandas as pd
from sqlalchemy.orm import Session
from . import models as m
from .ml.loans import loan_status
from .ml import risk as risk_mod

COLS = ["id", "date", "amount", "type", "category", "department", "vendor", "description", "injected"]


def tx_df(db: Session, bid: int) -> pd.DataFrame:
    rows = db.query(m.Transaction).filter(m.Transaction.business_id == bid).all()
    df = pd.DataFrame([{"id": r.id, "date": pd.Timestamp(r.date), "amount": r.amount, "type": r.type, "category": r.category,
                        "department": r.department, "vendor": r.vendor, "description": r.description,
                        "injected": r.injected_anomaly} for r in rows], columns=COLS)
    df["date"] = pd.to_datetime(df["date"])
    return df


def monthly(df: pd.DataFrame, complete_only=True) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame({"income": [], "expense": [], "net": []})
    d = df.copy(); d["month"] = d["date"].dt.to_period("M")
    p = d.pivot_table(index="month", columns="type", values="amount", aggfunc="sum", fill_value=0)
    for c in ("income", "expense"):
        if c not in p: p[c] = 0.0
    p = p[["income", "expense"]]
    p = p.reindex(pd.period_range(p.index.min(), p.index.max(), freq="M"), fill_value=0)
    if complete_only:
        p = p[p.index < pd.Period(date.today(), "M")]
    p["net"] = p["income"] - p["expense"]
    return p


def cash_balance(biz, df) -> float:
    inc = df.loc[df.type == "income", "amount"].sum(); exp = df.loc[df.type == "expense", "amount"].sum()
    return float(biz.opening_balance + inc - exp)


def invoice_totals(db, bid):
    today = date.today()
    inv = db.query(m.Invoice).filter(m.Invoice.business_id == bid, m.Invoice.status == "pending").all()
    recv = sum(i.total for i in inv if i.kind == "receivable")
    pay = sum(i.total for i in inv if i.kind == "payable")
    over_r = [i for i in inv if i.kind == "receivable" and i.due_date < today]
    pay30 = sum(i.total for i in inv if i.kind == "payable" and i.due_date <= today + timedelta(days=30))
    return {"receivables": recv, "payables": pay, "overdue_receivables": sum(i.total for i in over_r),
            "overdue_count": len(over_r), "payables_due_30d": pay30}


def active_emi(db, bid) -> float:
    today = date.today()
    return sum(l.emi for l in db.query(m.Loan).filter(m.Loan.business_id == bid) if loan_status(l, today)["active"])


def risk_for(db, biz, df=None, mo=None):
    df = tx_df(db, biz.id) if df is None else df
    mo = monthly(df) if mo is None else mo
    inv = invoice_totals(db, biz.id)
    l3, p3 = mo.tail(3), mo.iloc[-6:-3] if len(mo) >= 6 else mo.iloc[0:0]
    x = {"cash": cash_balance(biz, df), "avg_net_3m": float(l3["net"].mean()) if len(l3) else 0,
         "rev_3m": float(l3["income"].mean()) if len(l3) else 0, "rev_prev3": float(p3["income"].mean()) if len(p3) else 0,
         "exp_3m": float(l3["expense"].mean()) if len(l3) else 0, "exp_prev3": float(p3["expense"].mean()) if len(p3) else 0,
         "emi": active_emi(db, biz.id), "recv": inv["receivables"], "overdue": inv["overdue_receivables"], "pay30": inv["payables_due_30d"]}
    return risk_mod.assess(x), x


def budget_status(db, bid, df=None):
    df = tx_df(db, bid) if df is None else df
    today = date.today()
    cur = df[(df.type == "expense") & (df.date.dt.year == today.year) & (df.date.dt.month == today.month)]
    spent = cur.groupby("category")["amount"].sum()
    day, dim = today.day, (pd.Period(today, "M").days_in_month)
    out = []
    for b in db.query(m.Budget).filter(m.Budget.business_id == bid):
        s = float(spent.get(b.category, 0)); proj = s / day * dim
        pct = s / b.monthly_amount if b.monthly_amount else 0
        status = "over" if pct > 1 else "warning" if pct >= b.alert_threshold else ("at-risk" if proj > b.monthly_amount else "ok")
        out.append({"id": b.id, "category": b.category, "budget": b.monthly_amount, "spent": round(s, 2), "utilisation": round(pct, 3),
                    "projected_month_end": round(proj, 2), "status": status, "threshold": b.alert_threshold,
                    "will_exceed": proj > b.monthly_amount})
    return out


def sim_base(db, biz, df=None, mo=None):
    df = tx_df(db, biz.id) if df is None else df
    mo = monthly(df) if mo is None else mo
    t = mo.tail(6)
    inc = t["income"]
    return {"cash": cash_balance(biz, df), "monthly_rev": float(t["income"].mean()) if len(t) else 0,
            "monthly_exp": float(t["expense"].mean()) if len(t) else 0,
            "rev_vol": float(mo.tail(12)["income"].std() / mo.tail(12)["income"].mean()) if len(mo) >= 4 and mo.tail(12)["income"].mean() else 0.1}


def safe_to_spend(db, biz, df=None, mo=None, reserve_months=3):
    base = sim_base(db, biz, df, mo); inv = invoice_totals(db, biz.id)
    reserve = reserve_months * base["monthly_exp"]
    safe = base["cash"] - reserve - inv["payables_due_30d"]
    return {"cash": base["cash"], "reserve_months": reserve_months, "emergency_reserve": reserve,
            "payables_due_30d": inv["payables_due_30d"], "safe_to_spend": max(0.0, safe), "shortfall": max(0.0, -safe)}
