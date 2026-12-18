"""Time-series forecasting with honest model comparison.
Models: naive baseline, damped Holt (exponential smoothing), ARIMA(1,1,1), RandomForest (lags), XGBoost (lags).
Validation: rolling-origin (walk-forward) one-step-ahead on the last k months -> no future leakage.
Prophet is intentionally not used: heavy install and too little history (24 monthly points) to justify it."""
import warnings
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import ExponentialSmoothing

try:
    from xgboost import XGBRegressor
except Exception:  # pragma: no cover
    XGBRegressor = None

warnings.filterwarnings("ignore")
LAGS = 3


def _naive(train, h):
    return [float(np.mean(train[-3:]))] * h


def _holt(train, h):
    return list(ExponentialSmoothing(train, trend="add", damped_trend=True, initialization_method="estimated").fit().forecast(h))


def _arima(train, h):
    return list(ARIMA(train, order=(1, 1, 1)).fit().forecast(h))


def _tree(factory):
    def run(train, h):
        y = np.asarray(train, float)
        X = np.array([y[i - LAGS:i] for i in range(LAGS, len(y))])
        model = factory().fit(X, y[LAGS:])
        hist, out = list(y), []
        for _ in range(h):
            p = float(model.predict(np.array(hist[-LAGS:]).reshape(1, -1))[0])
            out.append(p); hist.append(p)
        return out
    return run


def available_models():
    mods = {"Naive (3-mo mean)": _naive, "Holt damped trend": _holt, "ARIMA(1,1,1)": _arima,
            "Random Forest (lags)": _tree(lambda: RandomForestRegressor(n_estimators=200, random_state=0))}
    if XGBRegressor:
        mods["XGBoost (lags)"] = _tree(lambda: XGBRegressor(n_estimators=150, max_depth=2, learning_rate=0.08, random_state=0, verbosity=0))
    return mods


def _metrics(actual, pred):
    a, p = np.array(actual), np.array(pred)
    err = a - p
    nz = a != 0
    return {"mae": float(np.mean(np.abs(err))), "rmse": float(np.sqrt(np.mean(err ** 2))),
            "mape": float(np.mean(np.abs(err[nz] / a[nz])) * 100) if nz.any() else None}


def forecast_series(values, labels, horizon=3):
    y = [float(v) for v in values]
    if len(y) < 8:
        return {"ok": False, "message": f"Need at least 8 complete months of history (have {len(y)})."}
    k = min(6, len(y) - 6)
    comparison, ok_models = [], {}
    for name, fn in available_models().items():
        try:
            preds = [fn(y[:i], 1)[0] for i in range(len(y) - k, len(y))]
            if not np.all(np.isfinite(preds)):
                raise ValueError("non-finite")
            comparison.append({"model": name, **_metrics(y[-k:], preds)}); ok_models[name] = fn
        except Exception as e:  # a failing model never breaks the endpoint
            comparison.append({"model": name, "error": str(e)[:80]})
    ranked = sorted([c for c in comparison if "mae" in c], key=lambda c: c["mae"])
    best = ranked[0]
    fc = ok_models[best["model"]](y, horizon)
    last = labels[-1]
    months = [str(last + i + 1) for i in range(horizon)]
    pts = [{"month": mo, "forecast": round(f, 2),
            "lower": round(f - 1.28 * best["rmse"] * np.sqrt(i + 1), 2),
            "upper": round(f + 1.28 * best["rmse"] * np.sqrt(i + 1), 2)} for i, (mo, f) in enumerate(zip(months, fc))]
    return {"ok": True, "best_model": best["model"], "comparison": ranked + [c for c in comparison if "error" in c],
            "validation_months": k, "forecast": pts,
            "note": "Interval is an approximate 80% band from validation RMSE. Forecasts are estimates, not guarantees."}
