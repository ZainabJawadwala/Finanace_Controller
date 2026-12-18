"""What-if engine: deterministic cash projection + Monte-Carlo uncertainty. This is SIMULATION, not real data."""
import numpy as np
from .loans import emi


def _path(base, p, months, rev_noise=None):
    rev0 = base["monthly_rev"] * (1 + p.get("revenue_change_pct", 0) / 100)
    exp0 = base["monthly_exp"] * (1 + p.get("expense_change_pct", 0) / 100) + p.get("fixed_cost_increase", 0)
    exp0 += p.get("new_hires", 0) * p.get("salary_each", 0)
    loan_emi = emi(p["new_loan_amount"], p.get("new_loan_rate", 11), p["new_loan_tenure"]) if p.get("new_loan_amount") else 0
    cash = base["cash"] - p.get("equipment_purchase", 0) + p.get("new_loan_amount", 0)
    out = []
    dly, dm = p.get("delayed_payment_amount", 0), int(p.get("delayed_months", 0))
    for t in range(months):
        r = rev0 * (1 + (rev_noise[t] if rev_noise is not None else 0))
        if dly and t < dm: r -= dly
        if dly and t == dm: r += dly
        mkt_cut = p.get("marketing_cut", 0)
        cash += r - (exp0 - mkt_cut) - (loan_emi if t < p.get("new_loan_tenure", 0) else 0)
        out.append(cash)
    return out, loan_emi


def simulate(base: dict, p: dict, months: int = 12, runs: int = 1000, seed: int = 0) -> dict:
    baseline, _ = _path(base, {}, months)
    scenario, loan_emi = _path(base, p, months)
    rng = np.random.default_rng(seed)
    vol = float(min(max(base.get("rev_vol", 0.1), 0.02), 0.4))
    sims = np.array([_path(base, p, months, rng.normal(0, vol, months))[0] for _ in range(runs)])
    p10, p50, p90 = (np.percentile(sims, q, axis=0) for q in (10, 50, 90))
    neg = (sims < 0).any(axis=1)
    first_neg = next((i + 1 for i, v in enumerate(scenario) if v < 0), None)
    prob = float(neg.mean())
    verdict = "Low risk" if prob < 0.05 else "Moderate risk" if prob < 0.25 else "High risk" if prob < 0.6 else "Critical risk"
    return {"label": "SIMULATION - not actual results", "months": list(range(1, months + 1)),
            "baseline_cash": [round(v) for v in baseline], "scenario_cash": [round(v) for v in scenario],
            "p10": [round(v) for v in p10], "p50": [round(v) for v in p50], "p90": [round(v) for v in p90],
            "prob_cash_negative": round(prob, 3), "first_negative_month": first_neg, "verdict": verdict,
            "min_cash": round(min(scenario)), "end_cash": round(scenario[-1]), "new_loan_emi": loan_emi,
            "monthly_delta": round((scenario[-1] - baseline[-1]) / months),
            "assumptions": [f"Baseline monthly revenue ₹{base['monthly_rev']:,.0f}, expenses ₹{base['monthly_exp']:,.0f} (average of last 6 complete months).",
                            f"Revenue volatility used for Monte-Carlo: {vol*100:.1f}% (from your history).",
                            "No seasonality, inflation or tax timing modelled. Results are indicative only; a human must make the decision."]}
