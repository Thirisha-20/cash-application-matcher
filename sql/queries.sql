-- name: 01_straight_through_rate_by_method
-- Metric: how much cash was applied automatically vs sent to review, by matching method.
SELECT method,
       COUNT(*)                                            AS receipts,
       SUM(status = 'APPLIED')                             AS auto_applied,
       SUM(status = 'REVIEW')                              AS manual_review,
       ROUND(100.0 * SUM(status = 'APPLIED') / COUNT(*), 1) AS auto_apply_pct
FROM cash_applications
GROUP BY method
ORDER BY receipts DESC;

-- name: 02_unapplied_cash_review_queue
-- Troubleshooting: receipts that need an analyst, with the model's suggested invoice.
SELECT r.receipt_id, r.receipt_date, r.payer_name, r.receipt_amount, r.remittance_text,
       ca.invoice_id AS suggested_invoice, ca.confidence
FROM cash_applications ca
JOIN bank_receipts r ON r.receipt_id = ca.receipt_id
WHERE ca.status = 'REVIEW'
ORDER BY r.receipt_amount DESC
LIMIT 25;

-- name: 03_open_invoice_aging
-- Ad-hoc report: aging buckets of invoices with no applied cash, as of the last receipt date.
WITH asof AS (SELECT MAX(receipt_date) AS d FROM bank_receipts),
open_inv AS (
  SELECT i.* FROM ar_invoices i
  LEFT JOIN cash_applications ca ON ca.invoice_id = i.invoice_id AND ca.status = 'APPLIED'
  WHERE ca.receipt_id IS NULL
)
SELECT CASE
         WHEN julianday((SELECT d FROM asof)) - julianday(due_date) <= 0   THEN '1. Not yet due'
         WHEN julianday((SELECT d FROM asof)) - julianday(due_date) <= 30  THEN '2. 1-30 days past due'
         WHEN julianday((SELECT d FROM asof)) - julianday(due_date) <= 60  THEN '3. 31-60 days past due'
         WHEN julianday((SELECT d FROM asof)) - julianday(due_date) <= 90  THEN '4. 61-90 days past due'
         ELSE '5. Over 90 days past due' END AS aging_bucket,
       COUNT(*) AS invoices, ROUND(SUM(invoice_amount), 2) AS open_amount
FROM open_inv
GROUP BY aging_bucket
ORDER BY aging_bucket;

-- name: 04_short_payment_report
-- Receipts applied for less than the invoice amount (possible deductions / bank charges).
SELECT r.receipt_id, ca.invoice_id, i.invoice_amount, r.receipt_amount,
       ROUND(i.invoice_amount - r.receipt_amount, 2)                              AS shortfall,
       ROUND(100.0 * (i.invoice_amount - r.receipt_amount) / i.invoice_amount, 2) AS shortfall_pct
FROM cash_applications ca
JOIN bank_receipts r ON r.receipt_id = ca.receipt_id
JOIN ar_invoices i   ON i.invoice_id = ca.invoice_id
WHERE ca.status = 'APPLIED' AND r.receipt_amount < i.invoice_amount - 0.005
ORDER BY shortfall DESC
LIMIT 25;

-- name: 05_control_check_invoice_applied_twice
-- Control check: an invoice should never receive two applied receipts (expect zero rows).
SELECT invoice_id, COUNT(*) AS times_applied
FROM cash_applications
WHERE status = 'APPLIED' AND invoice_id IS NOT NULL
GROUP BY invoice_id
HAVING COUNT(*) > 1;

-- name: 06_customers_with_most_review_amount
-- Where is the manual effort concentrated? (payer name as shown on the bank statement)
SELECT r.payer_name, COUNT(*) AS receipts_in_review, ROUND(SUM(r.receipt_amount), 2) AS amount_in_review
FROM cash_applications ca
JOIN bank_receipts r ON r.receipt_id = ca.receipt_id
WHERE ca.status = 'REVIEW'
GROUP BY r.payer_name
ORDER BY amount_in_review DESC
LIMIT 10;

-- name: 07_monthly_auto_apply_trend
SELECT substr(r.receipt_date, 1, 7) AS month,
       COUNT(*) AS receipts,
       ROUND(100.0 * SUM(ca.status = 'APPLIED') / COUNT(*), 1) AS auto_apply_pct
FROM cash_applications ca
JOIN bank_receipts r ON r.receipt_id = ca.receipt_id
GROUP BY month
ORDER BY month;

-- name: 08_validation_wrong_auto_applications
-- Synthetic-data validation only: auto-applied receipts that differ from the known true invoice.
SELECT ca.receipt_id, ca.invoice_id AS applied_to, g.true_invoice_id, ca.method, ca.confidence
FROM cash_applications ca
JOIN ground_truth g ON g.receipt_id = ca.receipt_id
WHERE ca.status = 'APPLIED' AND ca.invoice_id <> g.true_invoice_id
ORDER BY ca.confidence DESC;
