from datetime import date, timedelta
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from .. import analytics as an, models as m
from ..assistant import answer
from ..core import current_user, get_db
from ..ml import anomaly, forecasting, simulator
from .deps import audit, get_business

router = APIRouter(prefix="/api/v1/businesses/{bid}", tags=["intelligence"])
_cache: dict = {}


def _forecast(db, biz):
    df = an.tx_df(db, biz.id); mo = an.monthly(df)
    key = (biz.id, len(df), round(float(df.amount.sum()), 2), date.today())
    if key not in _cache:
        _cache[key] = {"revenue": forecasting.forecast_series(mo["income"].values, mo.index, 3),
                       "expenses": forecasting.forecast_series(mo["expense"].values, mo.index, 3),
                       "history": [{"month": str(i), "revenue": round(r.income), "expenses": round(r.expense), "net": round(r.net)} for i, r in mo.iterrows()]}
    return _cache[key]


@router.get("/forecast")
def forecast(biz=Depends(get_business), db=Depends(get_db)):
    f = _forecast(db, biz)
    if f["revenue"]["ok"] and f["expenses"]["ok"]:
        f = {**f, "net": [{"month": a["month"], "forecast": round(a["forecast"] - b["forecast"]),
                          "lower": round(a["lower"] - b["upper"]), "upper": round(a["upper"] - b["lower"])}
                         for a, b in zip(f["revenue"]["forecast"], f["expenses"]["forecast"])]}
    return f


@router.get("/risk")
def risk(biz=Depends(get_business), db=Depends(get_db)):
    r, inputs = an.risk_for(db, biz)
    return {**r, "inputs": inputs}


@router.get("/dashboard")
def dashboard(biz=Depends(get_business), db=Depends(get_db)):
    df = an.tx_df(db, biz.id); mo = an.monthly(df)
    r, _ = an.risk_for(db, biz, df, mo); inv = an.invoice_totals(db, biz.id)
    t12 = mo.tail(12)
    e = df[df.type == "expense"]; since = pd.Timestamp(date.today() - timedelta(days=90))
    dist = e[e.date >= since].groupby("category")["amount"].sum().sort_values(ascending=False)
    bs = an.budget_status(db, biz.id, df)
    budget_total = sum(b["budget"] for b in bs); spent_total = sum(b["spent"] for b in bs)
    nxt = None
    try:
        f = _forecast(db, biz)
        if f["revenue"]["ok"] and f["expenses"]["ok"]:
            nxt = round(f["revenue"]["forecast"][0]["forecast"] - f["expenses"]["forecast"][0]["forecast"])
    except Exception:
        pass
    pending = db.query(m.AnomalyFlag).filter(m.AnomalyFlag.business_id == biz.id, m.AnomalyFlag.status == "pending").count()
    alerts = []
    if r["level"] in ("High", "Critical"): alerts.append({"level": "danger", "text": f"Financial risk is {r['level']} ({r['score']}/100). " + r["reasons"][0]})
    if inv["overdue_count"]: alerts.append({"level": "warn", "text": f"{inv['overdue_count']} overdue receivable invoice(s) totalling ₹{inv['overdue_receivables']:,.0f}."})
    for b in bs:
        if b["status"] in ("over", "warning"): alerts.append({"level": "warn", "text": f"Budget alert: {b['category']} at {b['utilisation']*100:.0f}% of monthly budget."})
    if pending: alerts.append({"level": "info", "text": f"{pending} transaction(s) flagged for review."})
    upcoming = [{"number": i.number, "party": i.party, "total": i.total, "due_date": i.due_date.isoformat()} for i in
                db.query(m.Invoice).filter(m.Invoice.business_id == biz.id, m.Invoice.kind == "payable", m.Invoice.status == "pending").order_by(m.Invoice.due_date).limit(5)]
    return {"business": biz.name, "is_demo": biz.is_demo, "revenue_12m": round(float(t12.income.sum())), "expenses_12m": round(float(t12.expense.sum())),
            "net_profit_12m": round(float(t12.net.sum())), "cash": round(an.cash_balance(biz, df)), **{k: round(v) for k, v in inv.items()},
            "budget_utilisation": round(spent_total / budget_total, 3) if budget_total else None, "predicted_next_month_net": nxt,
            "risk": r, "pending_flags": pending, "alerts": alerts, "upcoming_payables": upcoming,
            "monthly": [{"month": str(i), "revenue": round(x.income), "expenses": round(x.expense), "net": round(x.net)} for i, x in t12.iterrows()],
            "expense_distribution": [{"name": k, "value": round(float(v))} for k, v in dist.items()]}


# ---------- anomalies ----------
@router.post("/anomalies/run")
def run_anomalies(biz=Depends(get_business), user=Depends(current_user), db=Depends(get_db)):
    df = an.tx_df(db, biz.id); e = df[df.type == "expense"]
    found = anomaly.detect(e)
    db.query(m.AnomalyFlag).filter(m.AnomalyFlag.business_id == biz.id, m.AnomalyFlag.status == "pending").delete()
    reviewed = {f.transaction_id for f in db.query(m.AnomalyFlag).filter(m.AnomalyFlag.business_id == biz.id)}
    n = 0
    for f in found:
        if f["transaction_id"] in reviewed: continue
        db.add(m.AnomalyFlag(business_id=biz.id, **f)); n += 1
    db.commit(); audit(db, user, biz.id, "anomalies.run", f"{n} flags")
    return {"flagged": n, "scanned": len(e)}


@router.get("/anomalies")
def list_anomalies(biz=Depends(get_business), db=Depends(get_db)):
    rows = db.query(m.AnomalyFlag, m.Transaction).join(m.Transaction, m.Transaction.id == m.AnomalyFlag.transaction_id) \
        .filter(m.AnomalyFlag.business_id == biz.id).order_by(m.AnomalyFlag.status.desc(), m.AnomalyFlag.score.desc()).all()
    return [{"id": f.id, "transaction_id": t.id, "date": t.date.isoformat(), "amount": t.amount, "vendor": t.vendor, "category": t.category,
             "description": t.description, "method": f.method, "score": round(f.score, 2), "reason": f.reason, "status": f.status} for f, t in rows]


class Review(BaseModel):
    status: str = Field(pattern="^(confirmed|dismissed)$")


@router.post("/anomalies/{fid}/review")
def review(fid: int, body: Review, biz=Depends(get_business), user=Depends(current_user), db=Depends(get_db)):
    f = db.get(m.AnomalyFlag, fid)
    if not f or f.business_id != biz.id: raise HTTPException(404, "Flag not found")
    f.status = body.status; f.reviewed_by = user.id; db.commit()
    audit(db, user, biz.id, "anomaly.review", f"#{fid} {body.status}")  # human decision recorded
    return {"id": fid, "status": f.status}


@router.get("/anomalies/evaluate")
def evaluate(biz=Depends(get_business), db=Depends(get_db)):
    """Only meaningful on synthetic data, where injected anomalies provide ground truth."""
    df = an.tx_df(db, biz.id); e = df[df.type == "expense"]
    if e.injected.sum() == 0: return {"ok": False, "message": "No ground-truth labels. Available only for the synthetic demo business."}
    flagged = {f["transaction_id"] for f in anomaly.detect(e)}
    truth = set(e[e.injected == 1].id)
    tp = len(flagged & truth); p = tp / len(flagged) if flagged else 0; r = tp / len(truth)
    return {"ok": True, "labelled_anomalies": len(truth), "flagged": len(flagged), "true_positives": tp, "precision": round(p, 3),
            "recall": round(r, 3), "f1": round(2 * p * r / (p + r), 3) if p + r else 0,
            "note": "Measured on SYNTHETIC data with injected anomalies. Real-world performance will differ."}


# ---------- simulation + assistant ----------
class SimIn(BaseModel):
    revenue_change_pct: float = Field(0, ge=-100, le=200)
    expense_change_pct: float = Field(0, ge=-100, le=200)
    fixed_cost_increase: float = Field(0, ge=0)
    new_hires: int = Field(0, ge=0, le=500)
    salary_each: float = Field(0, ge=0)
    equipment_purchase: float = Field(0, ge=0)
    new_loan_amount: float = Field(0, ge=0)
    new_loan_rate: float = Field(11, ge=0, le=60)
    new_loan_tenure: int = Field(36, ge=1, le=240)
    marketing_cut: float = Field(0, ge=0)
    delayed_payment_amount: float = Field(0, ge=0)
    delayed_months: int = Field(0, ge=0, le=12)
    months: int = Field(12, ge=3, le=24)


@router.post("/simulate")
def simulate(body: SimIn, biz=Depends(get_business), user=Depends(current_user), db=Depends(get_db)):
    base = an.sim_base(db, biz)
    if base["monthly_rev"] == 0: raise HTTPException(422, "Not enough history to simulate")
    p = body.model_dump(); months = p.pop("months")
    res = simulator.simulate(base, p, months)
    audit(db, user, biz.id, "simulation.run", str({k: v for k, v in p.items() if v}))
    return res


class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=500)


@router.post("/assistant")
def assistant(body: Ask, biz=Depends(get_business), db=Depends(get_db)):
    return answer(db, biz, body.question)
