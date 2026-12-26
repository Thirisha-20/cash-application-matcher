# Functional Documents: Cash Application Auto-Matching

Sample requirement, gap analysis, design and test documents for this academic project. They show how a functional analyst would document the same process. They do **not** describe a real Oracle E-Business Suite configuration; the data is synthetic.

## 1. Business requirement (BRD summary)
| ID | Requirement | Priority |
|---|---|---|
| BR-01 | Incoming bank receipts must be matched to the correct open customer invoice. | High |
| BR-02 | Receipts quoting a valid invoice number should be applied automatically. | High |
| BR-03 | Receipts without a usable reference should be matched using amount, payer name and invoice age, and applied only when confidence is high. | High |
| BR-04 | Low-confidence receipts must go to a review queue with a suggested invoice. | High |
| BR-05 | An invoice must never be applied twice. | High |
| BR-06 | Analysts need ad-hoc SQL reports: aging, short payments, unapplied cash, auto-apply trend. | Medium |

## 2. Gap analysis
| Current (manual) process | Desired process | Gap addressed by |
|---|---|---|
| Analyst reads each remittance and finds the invoice by hand | Auto-apply when a reference exists | Tier 1: invoice-reference rule |
| Receipts with no reference are searched by amount and name | System proposes the likely invoice with a confidence score | Tier 2: ML match scoring |
| No consistent exception list | Review queue with suggestion and confidence | `cash_applications` status = REVIEW |
| Duplicate applications found late | Preventive control | Duplicate-application check in pipeline + SQL control query 05 |

## 3. Functional design (summary)
1. Load open invoices (ledger state) as of the receipt date.
2. Extract an invoice number from the remittance text. If it exists, is open, and the amount is within 8%, apply (`RULE_INVOICE_REF`).
3. Otherwise build candidates (open invoices within 8% of the amount), score each with the model, take the best.
4. Confidence >= 0.85 -> `APPLIED`; otherwise -> `REVIEW`; no candidates -> `REVIEW`.
5. If an invoice would be applied twice, keep the most confident receipt and send the other to `REVIEW`.
6. Store results in SQL tables and report with `sql/queries.sql`.

## 4. Test cases
| ID | Scenario | Expected result | Covered by |
|---|---|---|---|
| TC-01 | Remittance "PAYMENT FOR INV-100045" | Invoice INV-100045 extracted | `test_extract_invoice_ref_variants` |
| TC-02 | Remittance "INV100045 PMT" / "inv 100045" | Invoice INV-100045 extracted | `test_extract_invoice_ref_variants` |
| TC-03 | Remittance "WIRE TRANSFER" | No reference; goes to ML tier | `test_extract_invoice_ref_variants` |
| TC-04 | Payer "NORTHWIND TRADERS" vs customer "Northwind Traders Pvt Ltd" | High name similarity | `test_name_similarity_handles_bank_noise` |
| TC-05 | Two different customers | Low name similarity | `test_name_similarity_handles_bank_noise` |
| TC-06 | Generated receipts all point to existing invoices | IDs consistent and unique | `test_generated_data_is_consistent` |
| TC-07 | Same invoice matched by two receipts | Only one APPLIED | SQL query 05 returns 0 rows |
| TC-08 | Short payment of 1-5% | Applied with shortfall shown | SQL query 04 |
| TC-09 | Wrong remitter digit in reference | Falls to ML tier, or reviewed | Pipeline evaluation |

## 5. Assumptions
- Earlier receipts are assumed to have been applied correctly, so the open-item list at each receipt date is accurate. In production, a wrong earlier application would affect later matching.
- One receipt pays one invoice. Multi-invoice and partial payments are not covered.
- Single currency. No EU statutory or tax rules are modelled.
