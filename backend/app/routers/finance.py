import io, os
from datetime import date, datetime
import httpx
import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from .. import analytics as an, models as m
from ..core import current_user, get_db, require_admin
from ..ml import categorizer, loans as loanmath
from ..ml.seed import create_demo_business
from .deps import audit, get_business

router = APIRouter(prefix="/api/v1", tags=["finance"])
MAX_UPLOAD = 2_000_000


# ---------- businesses ----------
class BizIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    gstin: str | None = Field(None, pattern=r"^\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d]$")
    opening_balance: float = 0


@router.get("/businesses")
def list_biz(user=Depends(current_user), db=Depends(get_db)):
    return [{"id": b.id, "name": b.name, "gstin": b.gstin, "is_demo": b.is_demo, "opening_balance": b.opening_balance}
            for b in db.query(m.Business).filter(m.Business.owner_id == user.id)]


@router.post("/businesses")
def create_biz(body: BizIn, user=Depends(current_user), db=Depends(get_db)):
    b = m.Business(**body.model_dump(), owner_id=user.id); db.add(b); db.commit()
    audit(db, user, b.id, "business.create", b.name)
    return {"id": b.id, "name": b.name}


@router.post("/businesses/demo")
def demo_biz(user=Depends(current_user), db=Depends(get_db)):
    b = create_demo_business(db, user.id)
    audit(db, user, b.id, "business.demo", "Synthetic demo business created")
    return {"id": b.id, "name": b.name}


# ---------- transactions ----------
class TxIn(BaseModel):
    date: date
    amount: float = Field(gt=0)
    type: str = Field(pattern="^(income|expense)$")
    category: str = Field("Uncategorised", max_length=80)
    department: str | None = None
    vendor: str | None = None
    description: str = Field("", max_length=255)


def _tx(t):
    return {"id": t.id, "date": t.date.isoformat(), "amount": t.amount, "type": t.type, "category": t.category,
            "department": t.department, "vendor": t.vendor, "description": t.description, "is_synthetic": t.is_synthetic}


@router.get("/businesses/{bid}/transactions")
def list_tx(limit: int = 100, offset: int = 0, type: str | None = None, q: str | None = None,
            biz=Depends(get_business), db=Depends(get_db)):
    qs = db.query(m.Transaction).filter(m.Transaction.business_id == biz.id)
    if type in ("income", "expense"): qs = qs.filter(m.Transaction.type == type)
    if q: qs = qs.filter(m.Transaction.description.ilike(f"%{q[:50]}%"))
    total = qs.count()
    rows = qs.order_by(m.Transaction.date.desc(), m.Transaction.id.desc()).offset(offset).limit(min(limit, 500)).all()
    return {"total": total, "items": [_tx(t) for t in rows]}


@router.post("/businesses/{bid}/transactions")
def add_tx(body: TxIn, biz=Depends(get_business), user=Depends(current_user), db=Depends(get_db)):
    t = m.Transaction(business_id=biz.id, **body.model_dump()); db.add(t); db.commit()
    audit(db, user, biz.id, "transaction.create", f"#{t.id} {t.type} {t.amount}")
    return _tx(t)


@router.delete("/businesses/{bid}/transactions/{tid}")
def del_tx(tid: int, biz=Depends(get_business), user=Depends(require_admin), db=Depends(get_db)):
    t = db.get(m.Transaction, tid)
    if not t or t.business_id != biz.id: raise HTTPException(404, "Transaction not found")
    db.query(m.AnomalyFlag).filter(m.AnomalyFlag.transaction_id == tid).delete()
    db.delete(t); db.commit(); audit(db, user, biz.id, "transaction.delete", f"#{tid}")
    return {"deleted": tid}


@router.post("/businesses/{bid}/transactions/import")
async def import_csv(file: UploadFile = File(...), biz=Depends(get_business), user=Depends(current_user), db=Depends(get_db)):
    """CSV columns: date, amount, type (income/expense), description [, category, vendor, department]."""
    if not (file.filename or "").lower().endswith(".csv"): raise HTTPException(400, "Only .csv files are accepted")
    raw = await file.read()
    if len(raw) > MAX_UPLOAD: raise HTTPException(413, "File too large (max 2 MB)")
    try:
        df = pd.read_csv(io.BytesIO(raw))
    except Exception:
        raise HTTPException(400, "Could not read CSV")
    df.columns = [c.strip().lower() for c in df.columns]
    missing = {"date", "amount", "type"} - set(df.columns)
    if missing: raise HTTPException(400, f"Missing required columns: {sorted(missing)}")
    for c in ("description", "category", "vendor", "department"):
        if c not in df: df[c] = None
    errors, good = [], []
    for i, r in df.iterrows():
        try:
            d = pd.to_datetime(r["date"], dayfirst=True).date(); a = float(r["amount"]); ty = str(r["type"]).strip().lower()
            if a <= 0 or ty not in ("income", "expense"): raise ValueError("amount must be > 0 and type income/expense")
            good.append({"date": d, "amount": a, "type": ty, "description": str(r["description"] or "")[:255],
                         "category": None if pd.isna(r["category"]) else str(r["category"])[:80],
                         "vendor": None if pd.isna(r["vendor"]) else str(r["vendor"])[:120],
                         "department": None if pd.isna(r["department"]) else str(r["department"])[:80]})
        except Exception as e:
            errors.append({"row": int(i) + 2, "error": str(e)[:100]})
    # auto-categorise rows without a category using the ML categoriser trained on existing labelled data
    existing = db.query(m.Transaction).filter(m.Transaction.business_id == biz.id, m.Transaction.type == "expense",
                                              m.Transaction.category != "Uncategorised").all()
    model = categorizer.train([t.description for t in existing], [t.category for t in existing])
    auto = 0
    for g in good:
        if not g["category"]:
            if model and g["type"] == "expense" and g["description"]:
                g["category"] = str(model.predict([g["description"]])[0]); auto += 1
            else:
                g["category"] = "Sales" if g["type"] == "income" else "Uncategorised"
    db.add_all([m.Transaction(business_id=biz.id, **g) for g in good]); db.commit()
    audit(db, user, biz.id, "transactions.import", f"{len(good)} rows, {len(errors)} errors")
    return {"imported": len(good), "auto_categorised_by_ml": auto, "errors": errors[:20]}


@router.get("/businesses/{bid}/categorizer/evaluate")
def eval_cat(biz=Depends(get_business), db=Depends(get_db)):
    rows = db.query(m.Transaction).filter(m.Transaction.business_id == biz.id, m.Transaction.type == "expense",
                                          m.Transaction.category != "Uncategorised").all()
    return categorizer.evaluate([t.description for t in rows], [t.category for t in rows])


# ---------- budgets ----------
class BudgetIn(BaseModel):
    category: str = Field(min_length=2, max_length=80)
    monthly_amount: float = Field(gt=0)
    alert_threshold: float = Field(0.8, gt=0, le=1)


@router.get("/businesses/{bid}/budgets")
def budgets(biz=Depends(get_business), db=Depends(get_db)):
    return an.budget_status(db, biz.id)


@router.post("/businesses/{bid}/budgets")
def add_budget(body: BudgetIn, biz=Depends(get_business), user=Depends(current_user), db=Depends(get_db)):
    db.add(m.Budget(business_id=biz.id, **body.model_dump())); db.commit()
    audit(db, user, biz.id, "budget.create", body.category)
    return {"ok": True}


@router.post("/businesses/{bid}/budgets/suggest")
def suggest_budgets(biz=Depends(get_business), db=Depends(get_db)):
    """Suggest budgets = 90th percentile of the last 6 complete months' monthly spend per category + 5% buffer."""
    df = an.tx_df(db, biz.id); e = df[df.type == "expense"].copy()
    e["month"] = e.date.dt.to_period("M"); e = e[e.month < pd.Period(date.today(), "M")]
    pv = e.pivot_table(index="month", columns="category", values="amount", aggfunc="sum", fill_value=0).tail(6)
    return [{"category": c, "suggested": round(float(pv[c].quantile(0.9)) * 1.05, -2)} for c in pv.columns
            if c not in ("Rent", "Salaries", "Loan EMI")]


# ---------- invoices ----------
class InvIn(BaseModel):
    number: str = Field(min_length=1, max_length=60)
    party: str = Field(min_length=1, max_length=160)
    kind: str = Field(pattern="^(receivable|payable)$")
    issue_date: date
    due_date: date
    subtotal: float = Field(gt=0)
    tax_rate: float = Field(18, ge=0, le=28)


def _inv(i):
    return {"id": i.id, "number": i.number, "party": i.party, "kind": i.kind, "issue_date": i.issue_date.isoformat(),
            "due_date": i.due_date.isoformat(), "subtotal": i.subtotal, "tax": i.tax, "total": i.total, "status": i.status,
            "overdue": i.status == "pending" and i.due_date < date.today(), "days_overdue": max(0, (date.today() - i.due_date).days) if i.status == "pending" else 0}


@router.get("/businesses/{bid}/invoices")
def invoices(biz=Depends(get_business), db=Depends(get_db)):
    return [_inv(i) for i in db.query(m.Invoice).filter(m.Invoice.business_id == biz.id).order_by(m.Invoice.due_date)]


@router.post("/businesses/{bid}/invoices")
def add_invoice(body: InvIn, biz=Depends(get_business), user=Depends(current_user), db=Depends(get_db)):
    if body.due_date < body.issue_date: raise HTTPException(422, "Due date cannot be before issue date")
    dup = db.query(m.Invoice).filter(m.Invoice.business_id == biz.id, m.Invoice.number == body.number,
                                     m.Invoice.party == body.party).first()
    if dup: raise HTTPException(409, f"Duplicate invoice: {body.number} from {body.party} already exists")
    tax = loanmath.gst(body.subtotal, body.tax_rate)["total_tax"]
    i = m.Invoice(business_id=biz.id, number=body.number, party=body.party, kind=body.kind, issue_date=body.issue_date,
                  due_date=body.due_date, subtotal=body.subtotal, tax=tax, total=round(body.subtotal + tax, 2))
    db.add(i); db.commit(); audit(db, user, biz.id, "invoice.create", i.number)
    return _inv(i)


@router.post("/businesses/{bid}/invoices/{iid}/pay")
def pay_invoice(iid: int, biz=Depends(get_business), user=Depends(current_user), db=Depends(get_db)):
    i = db.get(m.Invoice, iid)
    if not i or i.business_id != biz.id: raise HTTPException(404, "Invoice not found")
    i.status = "paid"; db.commit(); audit(db, user, biz.id, "invoice.paid", i.number)
    return _inv(i)


# ---------- loans ----------
class LoanIn(BaseModel):
    lender: str = Field(min_length=2, max_length=120)
    principal: float = Field(gt=0)
    annual_rate: float = Field(ge=0, le=60)
    tenure_months: int = Field(gt=0, le=480)
    start_date: date


@router.get("/businesses/{bid}/loans")
def loans(biz=Depends(get_business), db=Depends(get_db)):
    mo = an.monthly(an.tx_df(db, biz.id)); avg_rev = float(mo.tail(3).income.mean()) if len(mo) else 0
    out = []
    for l in db.query(m.Loan).filter(m.Loan.business_id == biz.id):
        s = loanmath.loan_status(l, date.today())
        out.append({"id": l.id, "lender": l.lender, "principal": l.principal, "annual_rate": l.annual_rate, "tenure_months": l.tenure_months,
                    "start_date": l.start_date.isoformat(), "emi": l.emi, **s,
                    "emi_to_revenue_pct": round(l.emi / avg_rev * 100, 1) if avg_rev and s["active"] else 0})
    return out


@router.post("/businesses/{bid}/loans")
def add_loan(body: LoanIn, biz=Depends(get_business), user=Depends(current_user), db=Depends(get_db)):
    l = m.Loan(business_id=biz.id, **body.model_dump(), emi=loanmath.emi(body.principal, body.annual_rate, body.tenure_months))
    db.add(l); db.commit(); audit(db, user, biz.id, "loan.create", l.lender)
    return {"id": l.id, "emi": l.emi}


# ---------- calculators (Java service with Python fallback) ----------
@router.get("/calc/emi")
def calc_emi(principal: float, rate: float, months: int):
    url = os.getenv("JAVA_CALC_URL", "http://localhost:8081")
    try:
        r = httpx.get(f"{url}/emi", params={"principal": principal, "rate": rate, "months": months}, timeout=1.5)
        return {**r.json(), "engine": "java-bigdecimal"}
    except Exception:
        return {"emi": loanmath.emi(principal, rate, months), "engine": "python-fallback"}


@router.get("/calc/gst")
def calc_gst(amount: float, rate: float = 18, interstate: bool = False, inclusive: bool = False):
    return loanmath.gst(amount, rate, interstate, inclusive)


# ---------- audit + report ----------
@router.get("/businesses/{bid}/audit")
def audit_log(biz=Depends(get_business), db=Depends(get_db)):
    rows = db.query(m.AuditLog).filter(m.AuditLog.business_id == biz.id).order_by(m.AuditLog.id.desc()).limit(50)
    return [{"id": r.id, "action": r.action, "detail": r.detail, "user_id": r.user_id, "at": r.created_at.isoformat()} for r in rows]


@router.get("/businesses/{bid}/reports/excel")
def excel_report(biz=Depends(get_business), db=Depends(get_db)):
    df = an.tx_df(db, biz.id); mo = an.monthly(df, complete_only=False)
    risk, _ = an.risk_for(db, biz)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame({"Metric": ["Business", "Generated", "Cash balance", "Risk score", "Risk level", "Health score"],
                      "Value": [biz.name, datetime.now().strftime("%Y-%m-%d %H:%M"), round(an.cash_balance(biz, df)), risk["score"], risk["level"], risk["health_score"]]}).to_excel(w, "Summary", index=False)
        mo.reset_index().astype({"index": str}).rename(columns={"index": "month"}).to_excel(w, "Monthly", index=False)
        df.drop(columns=["injected"]).assign(date=df.date.dt.date).to_excel(w, "Transactions", index=False)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": f'attachment; filename="fincontrol_report_{biz.id}.xlsx"'})
