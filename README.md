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

## Security notes
No bank credentials/UPI PIN/OTP are ever requested. Set a strong `SECRET_KEY` for any real deployment. Money is stored as floats for simplicity; use NUMERIC in production.
