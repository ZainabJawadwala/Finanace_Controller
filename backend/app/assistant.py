"""Grounded assistant: intent -> SQL/pandas facts -> answer. Works with no LLM; if ANTHROPIC_API_KEY is set,
the LLM may only rephrase the retrieved facts (it is told not to add numbers)."""
import json, os
from datetime import date
import httpx
from . import analytics as an
from .ml import simulator


def _inr(v): return f"₹{v:,.0f}"


def answer(db, biz, q: str) -> dict:
    ql = q.lower()
    df = an.tx_df(db, biz.id); mo = an.monthly(df)
    if len(mo) < 2:
        return {"answer": "I need at least two complete months of transactions to analyse. Import data first.", "facts": {}, "source": "rules"}
    facts, text = {}, ""
    last, prev = mo.iloc[-1], mo.iloc[-2]
    if any(k in ql for k in ("overdue", "invoice", "owe")):
        inv = an.invoice_totals(db, biz.id)
        from .models import Invoice
        rows = [i for i in db.query(Invoice).filter(Invoice.business_id == biz.id, Invoice.status == "pending", Invoice.due_date < date.today())]
        facts = {"overdue": [{"number": i.number, "party": i.party, "kind": i.kind, "amount": i.total, "days_late": (date.today() - i.due_date).days} for i in rows]}
        text = ("No invoices are overdue." if not rows else "Overdue invoices: " + "; ".join(
            f"{i.number} ({i.party}, {_inr(i.total)}, {(date.today()-i.due_date).days} days late)" for i in rows) + f". Total overdue receivables: {_inr(inv['overdue_receivables'])}.")
    elif "department" in ql:
        d = df[(df.type == "expense") & (df.date >= df.date.max() - __import__("pandas").Timedelta(days=90))].groupby("department")["amount"].sum().sort_values(ascending=False)
        facts = {"last_90_days_by_department": d.round(0).to_dict()}
        text = "Spending by department over the last 90 days: " + ", ".join(f"{k} {_inr(v)}" for k, v in d.items()) + f". Highest: {d.index[0]}."
    elif any(k in ql for k in ("safely", "afford", "safe to spend", "can i spend")):
        s = an.safe_to_spend(db, biz, df, mo); facts = s
        text = (f"Cash is {_inr(s['cash'])}. After keeping a {s['reserve_months']}-month emergency reserve ({_inr(s['emergency_reserve'])}) "
                f"and paying bills due within 30 days ({_inr(s['payables_due_30d'])}), about {_inr(s['safe_to_spend'])} is safe to spend." if s["safe_to_spend"] > 0
                else f"Cash is {_inr(s['cash'])}, which is {_inr(s['shortfall'])} short of the {s['reserve_months']}-month reserve plus bills due in 30 days. Avoid discretionary spending.")
    elif any(k in ql for k in ("what if", "decrease", "drop", "fall")):
        sim = simulator.simulate(an.sim_base(db, biz, df, mo), {"revenue_change_pct": -20})
        facts = {k: sim[k] for k in ("prob_cash_negative", "first_negative_month", "end_cash", "verdict")}
        text = (f"SIMULATION: if revenue falls 20%, projected cash after 12 months is {_inr(sim['end_cash'])}; chance cash goes negative: "
                f"{sim['prob_cash_negative']*100:.0f}% ({sim['verdict']}). Use the What-If page to change assumptions.")
    elif "risk" in ql:
        r, _ = an.risk_for(db, biz, df, mo); facts = r
        text = f"Overall risk is {r['level']} (score {r['score']}/100). " + " ".join(r["reasons"])
    elif "why" in ql and any(k in ql for k in ("expense", "spend", "cost")):
        cur = df[df.type == "expense"].assign(m=lambda x: x.date.dt.to_period("M"))
        lm, pm = mo.index[-1], mo.index[-2]
        c = cur.pivot_table(index="category", columns="m", values="amount", aggfunc="sum", fill_value=0)
        diff = (c[lm] - c[pm]).sort_values(ascending=False)
        facts = {"month": str(lm), "total_change": float(last.expense - prev.expense), "top_increases": diff.head(3).round(0).to_dict()}
        text = f"Expenses in {lm} were {_inr(last.expense)} versus {_inr(prev.expense)} in {pm} ({_inr(last.expense-prev.expense)} change). Biggest increases: " + \
               ", ".join(f"{k} {_inr(v)}" for k, v in diff.head(3).items() if v > 0) + "."
    elif any(k in ql for k in ("cash flow", "cashflow", "declin")):
        t = mo.tail(4); facts = {"net_by_month": {str(k): round(v) for k, v in t["net"].items()}}
        text = "Net cash flow over recent months: " + ", ".join(f"{k} {_inr(v)}" for k, v in t["net"].items()) + \
               f". Revenue moved from {_inr(prev.income)} to {_inr(last.income)} last month while expenses went from {_inr(prev.expense)} to {_inr(last.expense)}."
    else:
        exp = df[df.type == "expense"].groupby("category")["amount"].sum().sort_values(ascending=False)
        share = (exp / exp.sum() * 100).round(1)
        facts = {"top_expense_share_pct": share.head(3).to_dict(), "last_month_margin_pct": round((last.income - last.expense) / last.income * 100, 1) if last.income else None}
        text = (f"Last month's profit margin was {facts['last_month_margin_pct']}%. Largest cost areas: " +
                ", ".join(f"{k} ({v}%)" for k, v in share.head(3).items()) +
                ". To improve profitability, review the largest categories on the Budget page, chase overdue receivables, and test price changes on the What-If page. "
                "Ask me about overdue invoices, departments, risk, safe spending, expense increases or a revenue drop.")
    out = {"answer": text, "facts": facts, "source": "rules"}
    key = os.getenv("ANTHROPIC_API_KEY")
    if key:
        try:
            r = httpx.post("https://api.anthropic.com/v1/messages", timeout=20,
                           headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                           json={"model": os.getenv("LLM_MODEL", "claude-sonnet-4-5"), "max_tokens": 400,
                                 "system": "You are a finance assistant. Answer ONLY using the FACTS JSON. Never add or change numbers. Explain simply. If facts are insufficient, say so.",
                                 "messages": [{"role": "user", "content": f"Question: {q}\nFACTS: {json.dumps(facts, default=str)}\nDraft: {text}"}]})
            out["answer"] = r.json()["content"][0]["text"]; out["source"] = "llm+facts"
        except Exception:
            pass
    return out
