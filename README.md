# FinControl AI

AI-assisted financial controller for Indian SMEs: forecasting, anomaly review, risk scoring, what-if simulation and a data-grounded assistant.

**Stack by language** — Python (FastAPI + ML), React.js (JSX), HTML (`frontend/index.html`), CSS (`frontend/src/styles.css`), SQL (`database/*.sql`), Java (`java-calc-service`).

## Run it (3 terminals)

**1. Backend** (Python 3.11+)
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows      |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/docs

**2. Frontend** (Node 18+)
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173 → Create account → **Load demo business**.

**3. Java calculator (optional)**
```bash
cd java-calc-service
javac FinanceCalcServer.java
java FinanceCalcServer
```
If it is not running, the backend falls back to Python (the Loans page shows which engine answered).

**Tests:** `cd backend && pytest`

**PostgreSQL (optional):** create DB `fincontrol`, set `DATABASE_URL` (see `backend/.env.example`). `database/schema.sql` shows the schema; tables are also created automatically.

## What is real, and what is not

| Feature | Status |
|---|---|
| JWT auth, password hashing (PBKDF2), admin/employee roles, per-owner data isolation, audit log | Implemented |
| Transactions CRUD, CSV import with validation, ML auto-categorisation (TF-IDF + Logistic Regression) | Implemented |
| Forecast: Naive, Holt, ARIMA, Random Forest, XGBoost compared by walk-forward validation; best chosen by MAE | Implemented |
| Anomalies: Isolation Forest + LOF + robust z-score + duplicate rule, human review queue | Implemented |
| Risk score: transparent weighted rules with reasons (not a trained model) | Implemented |
| What-if: deterministic projection + Monte-Carlo (simulation, labelled) | Implemented |
| Assistant: intent → calculated facts → answer; optional LLM only rephrases facts | Implemented |
| Budgets, invoices (GST, duplicate rejection, overdue), loans (EMI, outstanding), Excel export | Implemented |
| Java BigDecimal EMI/GST service | Implemented (optional) |
| OCR for scanned invoices, PDF export (browser print only), Redis, Docker, Prophet, persisted model files/versioning, email reminders, Tailwind | **Not implemented** |

## Honest numbers (synthetic demo data, from `pytest`-style runs of this code)
- Revenue forecast best model: damped Holt, walk-forward MAPE about 5%. Expense forecast also Holt/ tree models, MAPE about 2-6%. Metrics differ per dataset and are recalculated live on the Forecast page.
- Anomaly detector on injected anomalies: precision about 0.6, recall about 0.86 (7 injected cases, so treat as indicative, not proof).
- Models are refit on request (tiny data), not stored as files.

## Demo script (5 minutes)
1. Dashboard: risk High/Critical, ~3 months runway, overdue invoices, budget alerts.
2. Forecast: model comparison table, projected negative cash flow with range.
3. Anomalies: scan → duplicate payments and rush-order outliers → confirm/dismiss (audit logged).
4. What-if: "Revenue −20%" and "Take ₹10L loan" presets.
5. Assistant: "How much can I safely spend?" → answer traced to stored data.
6. Reports: download Excel; show audit log.

## Security notes
No bank credentials/UPI PIN/OTP are ever requested. Set a strong `SECRET_KEY` for any real deployment. Money is stored as floats for simplicity; use NUMERIC in production.
