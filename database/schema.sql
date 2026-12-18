-- FinControl AI : PostgreSQL schema (the Python app creates equivalent tables automatically via SQLAlchemy).
-- Use this file if you want to create the database by hand:   psql -U postgres -d fincontrol -f database/schema.sql
CREATE TABLE IF NOT EXISTS users (
  id SERIAL PRIMARY KEY, email VARCHAR(255) UNIQUE NOT NULL, name VARCHAR(120) NOT NULL,
  password_hash VARCHAR(255) NOT NULL, role VARCHAR(20) NOT NULL DEFAULT 'admin' CHECK (role IN ('admin','employee')),
  created_at TIMESTAMP NOT NULL DEFAULT NOW());

CREATE TABLE IF NOT EXISTS businesses (
  id SERIAL PRIMARY KEY, name VARCHAR(160) NOT NULL, gstin VARCHAR(15),
  owner_id INT NOT NULL REFERENCES users(id), opening_balance DOUBLE PRECISION NOT NULL DEFAULT 0, is_demo BOOLEAN NOT NULL DEFAULT FALSE);

CREATE TABLE IF NOT EXISTS transactions (
  id SERIAL PRIMARY KEY, business_id INT NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
  date DATE NOT NULL, amount DOUBLE PRECISION NOT NULL CHECK (amount > 0),
  type VARCHAR(10) NOT NULL CHECK (type IN ('income','expense')),
  category VARCHAR(80) NOT NULL DEFAULT 'Uncategorised', department VARCHAR(80), vendor VARCHAR(120),
  description VARCHAR(255) NOT NULL DEFAULT '', is_synthetic BOOLEAN NOT NULL DEFAULT FALSE, injected_anomaly INT NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS idx_tx_business_date ON transactions(business_id, date);

CREATE TABLE IF NOT EXISTS budgets (
  id SERIAL PRIMARY KEY, business_id INT NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
  category VARCHAR(80) NOT NULL, monthly_amount DOUBLE PRECISION NOT NULL CHECK (monthly_amount > 0),
  alert_threshold DOUBLE PRECISION NOT NULL DEFAULT 0.8);

CREATE TABLE IF NOT EXISTS invoices (
  id SERIAL PRIMARY KEY, business_id INT NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
  number VARCHAR(60) NOT NULL, party VARCHAR(160) NOT NULL, kind VARCHAR(12) NOT NULL CHECK (kind IN ('receivable','payable')),
  issue_date DATE NOT NULL, due_date DATE NOT NULL, subtotal DOUBLE PRECISION NOT NULL, tax DOUBLE PRECISION NOT NULL DEFAULT 0,
  total DOUBLE PRECISION NOT NULL, status VARCHAR(12) NOT NULL DEFAULT 'pending', verified BOOLEAN NOT NULL DEFAULT TRUE,
  UNIQUE (business_id, number, party));

CREATE TABLE IF NOT EXISTS loans (
  id SERIAL PRIMARY KEY, business_id INT NOT NULL REFERENCES businesses(id) ON DELETE CASCADE, lender VARCHAR(120) NOT NULL,
  principal DOUBLE PRECISION NOT NULL, annual_rate DOUBLE PRECISION NOT NULL, tenure_months INT NOT NULL,
  start_date DATE NOT NULL, emi DOUBLE PRECISION NOT NULL);

CREATE TABLE IF NOT EXISTS anomaly_flags (
  id SERIAL PRIMARY KEY, business_id INT NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
  transaction_id INT NOT NULL REFERENCES transactions(id), method VARCHAR(60) NOT NULL, score DOUBLE PRECISION NOT NULL,
  reason TEXT NOT NULL, status VARCHAR(12) NOT NULL DEFAULT 'pending', reviewed_by INT REFERENCES users(id));

CREATE TABLE IF NOT EXISTS audit_logs (
  id SERIAL PRIMARY KEY, business_id INT, user_id INT NOT NULL, action VARCHAR(60) NOT NULL,
  detail TEXT NOT NULL DEFAULT '', created_at TIMESTAMP NOT NULL DEFAULT NOW());
