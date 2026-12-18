"""EMI / GST calculations. Plain maths, NOT machine learning."""
from datetime import date


def emi(principal: float, annual_rate: float, months: int) -> float:
    r = annual_rate / 12 / 100
    if months <= 0:
        raise ValueError("months must be > 0")
    if r == 0:
        return round(principal / months, 2)
    f = (1 + r) ** months
    return round(principal * r * f / (f - 1), 2)


def gst(amount: float, rate: float, interstate: bool = False, inclusive: bool = False) -> dict:
    base = amount / (1 + rate / 100) if inclusive else amount
    tax = round(base * rate / 100, 2)
    out = {"base": round(base, 2), "rate": rate, "total_tax": tax, "total": round(base + tax, 2)}
    if interstate:
        out.update(igst=tax)
    else:
        out.update(cgst=round(tax / 2, 2), sgst=round(tax / 2, 2))
    return out


def months_elapsed(start: date, today: date) -> int:
    return (today.year - start.year) * 12 + today.month - start.month


def loan_status(loan, today: date) -> dict:
    el = max(0, months_elapsed(loan.start_date, today))
    active = el < loan.tenure_months
    r = loan.annual_rate / 12 / 100
    bal = loan.principal
    for _ in range(min(el, loan.tenure_months)):
        bal = bal * (1 + r) - loan.emi
    return {"active": active, "months_paid": min(el, loan.tenure_months),
            "months_left": max(0, loan.tenure_months - el), "outstanding": round(max(bal, 0), 2),
            "total_interest": round(loan.emi * loan.tenure_months - loan.principal, 2)}
