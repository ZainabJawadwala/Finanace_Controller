-- Analytical views (PostgreSQL). Example of how the same numbers can be produced directly in SQL.
CREATE OR REPLACE VIEW monthly_cashflow AS
SELECT business_id,
       date_trunc('month', date)::date AS month,
       SUM(CASE WHEN type='income'  THEN amount ELSE 0 END) AS income,
       SUM(CASE WHEN type='expense' THEN amount ELSE 0 END) AS expense,
       SUM(CASE WHEN type='income'  THEN amount ELSE -amount END) AS net
FROM transactions GROUP BY business_id, date_trunc('month', date);

CREATE OR REPLACE VIEW overdue_receivables AS
SELECT business_id, number, party, total, CURRENT_DATE - due_date AS days_overdue
FROM invoices WHERE kind='receivable' AND status='pending' AND due_date < CURRENT_DATE;

-- Possible duplicate payments (same vendor + amount within 7 days)
CREATE OR REPLACE VIEW possible_duplicates AS
SELECT a.business_id, a.id AS first_tx, b.id AS second_tx, a.vendor, a.amount, b.date - a.date AS days_apart
FROM transactions a JOIN transactions b
  ON a.business_id=b.business_id AND a.vendor=b.vendor AND a.amount=b.amount AND a.type='expense'
 AND b.type='expense' AND b.id > a.id AND b.date - a.date BETWEEN 0 AND 7;
