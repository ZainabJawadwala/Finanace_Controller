"""Transparent, rule-weighted financial risk score. Every point of risk is explained."""
WEIGHTS = {"liquidity": 0.30, "profitability": 0.25, "expense_growth": 0.15, "debt": 0.15, "collections": 0.15}


def level(score: float) -> str:
    return "Low" if score < 25 else "Moderate" if score < 50 else "High" if score < 75 else "Critical"


def assess(x: dict) -> dict:
    """x keys: cash, avg_net_3m, rev_3m, rev_prev3, exp_3m, exp_prev3, emi, recv, overdue, pay30"""
    r, why = {}, []
    cash, net, rev, exp = x["cash"], x["avg_net_3m"], x["rev_3m"], x["exp_3m"]
    # liquidity
    if net < 0:
        runway = cash / -net if cash > 0 else 0
        r["liquidity"] = 100 if runway < 3 else 70 if runway < 6 else 40 if runway < 12 else 15
        if r["liquidity"] >= 40:
            why.append(f"Average monthly net cash flow is ₹{net:,.0f}; at this rate cash (₹{cash:,.0f}) lasts about {runway:.1f} months.")
    else:
        cover = cash / exp if exp else 99
        r["liquidity"] = 60 if cover < 1 else 35 if cover < 2 else 10
        if r["liquidity"] >= 40:
            why.append(f"Cash covers only {cover:.1f} months of expenses.")
    # profitability
    margin = (rev - exp) / rev if rev else -1
    rev_chg = rev / x["rev_prev3"] - 1 if x["rev_prev3"] else 0
    p = 100 if margin < -0.1 else 75 if margin < 0 else 45 if margin < 0.05 else 25 if margin < 0.10 else 10
    if rev_chg < -0.15: p = min(100, p + 25)
    elif rev_chg < -0.05: p = min(100, p + 12)
    r["profitability"] = p
    if p >= 40:
        why.append(f"Profit margin over the last 3 months is {margin*100:.1f}% and revenue changed {rev_chg*100:+.1f}% versus the 3 months before.")
    # expense growth
    eg = exp / x["exp_prev3"] - 1 if x["exp_prev3"] else 0
    r["expense_growth"] = 70 if eg > 0.15 else 45 if eg > 0.08 else 25 if eg > 0.03 else 10
    if r["expense_growth"] >= 40:
        why.append(f"Expenses grew {eg*100:.1f}% compared with the previous 3 months.")
    # debt service
    dsr = x["emi"] / (rev / 3) if rev else (1 if x["emi"] else 0)
    r["debt"] = 0 if x["emi"] == 0 else 100 if dsr > 0.3 else 70 if dsr > 0.2 else 40 if dsr > 0.1 else 15
    if r["debt"] >= 40:
        why.append(f"Loan EMIs take {dsr*100:.1f}% of monthly revenue.")
    # collections
    ov = x["overdue"] / x["recv"] if x["recv"] else 0
    r["collections"] = 90 if ov > 0.4 else 60 if ov > 0.2 else 35 if ov > 0.05 else 10
    if r["collections"] >= 40:
        why.append(f"₹{x['overdue']:,.0f} of ₹{x['recv']:,.0f} receivables ({ov*100:.0f}%) is overdue.")
    score = round(sum(r[k] * w for k, w in WEIGHTS.items()), 1)
    return {"score": score, "level": level(score), "health_score": round(100 - score, 1), "components": r,
            "reasons": why or ["No major risk drivers detected in the available data."],
            "disclaimer": "Rule-based estimate from your recorded data. It is an early-warning signal, not a prediction of certainty."}
