"""Transaction anomaly detection: Isolation Forest + Local Outlier Factor + robust z-score + duplicate rule.
Output is a *review queue*; nothing is declared fraud automatically."""
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor


def detect(df: pd.DataFrame, contamination: float = 0.02):
    """df columns: id, date, amount, category, vendor, description (expenses only). Returns list of flags."""
    if len(df) < 30:
        return []
    d = df.copy().reset_index(drop=True)
    d["vendor"] = d["vendor"].fillna("unknown")
    med = d.groupby("category")["amount"].transform("median")
    mad = d.groupby("category")["amount"].transform(lambda s: np.median(np.abs(s - np.median(s))))
    d["rz"] = 0.6745 * (d["amount"] - med) / (mad + 1e-9)
    d["ratio"] = d["amount"] / (med + 1e-9)
    d["vendor_n"] = d.groupby("vendor")["id"].transform("count")
    X = np.column_stack([np.log1p(d["amount"]), np.log(d["ratio"] + 1e-6), d["date"].dt.dayofweek, np.log1p(d["vendor_n"])])
    iso = IsolationForest(n_estimators=200, contamination=contamination, random_state=0).fit(X)
    iso_flag = iso.predict(X) == -1
    iso_score = -iso.score_samples(X)
    lof_flag = LocalOutlierFactor(n_neighbors=min(20, len(d) - 1), contamination=contamination).fit_predict(X) == -1
    flags = {}

    def put(i, method, score, reason):
        flags.setdefault(int(d.loc[i, "id"]), []).append((method, float(score), reason))

    for i in d.index:
        if abs(d.loc[i, "rz"]) > 6 and d.loc[i, "ratio"] > 2:
            put(i, "Robust z-score", abs(d.loc[i, "rz"]),
                f"Amount ₹{d.loc[i,'amount']:,.0f} is {d.loc[i,'ratio']:.1f}x the typical {d.loc[i,'category']} payment (₹{med[i]:,.0f}).")
        if iso_flag[i] and lof_flag[i]:
            put(i, "Isolation Forest + LOF", iso_score[i],
                "Both unsupervised detectors rate this transaction as unusual versus the rest of the ledger.")
    s = d.sort_values("date")
    for _, g in s.groupby(["vendor", "amount"]):
        if len(g) > 1:
            rows = list(g.itertuples())
            for a, b in zip(rows, rows[1:]):
                if (b.date - a.date).days <= 7:
                    j = d.index[d["id"] == b.id][0]
                    put(j, "Duplicate rule", 1.0,
                        f"Same vendor ({b.vendor}) and identical amount ₹{b.amount:,.0f} within {(b.date-a.date).days} day(s) of transaction #{a.id}. Possible duplicate payment.")
    out = []
    for tid, items in flags.items():
        out.append({"transaction_id": tid, "method": " + ".join(sorted({i[0] for i in items})),
                    "score": max(i[1] for i in items), "reason": " ".join(i[2] for i in items)})
    return sorted(out, key=lambda r: -r["score"])
