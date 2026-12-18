"""Expense categoriser: TF-IDF + Logistic Regression trained on the business's own labelled transactions."""
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline


def _pipe():
    return make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=1, lowercase=True), LogisticRegression(max_iter=1000))


def train(texts, labels):
    if len(set(labels)) < 2 or len(texts) < 30:
        return None
    return _pipe().fit(texts, labels)


def evaluate(texts, labels):
    if len(set(labels)) < 2 or len(texts) < 40:
        return {"ok": False, "message": "Need at least 40 labelled transactions in 2+ categories."}
    Xtr, Xte, ytr, yte = train_test_split(texts, labels, test_size=0.25, random_state=0)
    p = _pipe().fit(Xtr, ytr)
    rep = classification_report(yte, p.predict(Xte), output_dict=True, zero_division=0)
    cats = {k: {m: round(v[m], 3) for m in ("precision", "recall", "f1-score")} | {"support": int(v["support"])}
            for k, v in rep.items() if k not in ("accuracy", "macro avg", "weighted avg")}
    return {"ok": True, "test_size": len(yte), "accuracy": round(rep["accuracy"], 3),
            "macro_f1": round(rep["macro avg"]["f1-score"], 3), "per_category": cats,
            "note": "Random 75/25 split on this business's descriptions. Descriptions in synthetic data are templated, so real-world accuracy will be lower."}
