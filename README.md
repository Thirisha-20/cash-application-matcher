# Cash Application Auto-Matcher

A project that automates **cash application**: matching incoming customer bank receipts to open invoices, sending uncertain ones to an analyst review queue, and reporting with SQL. It combines a rule for receipts that quote an invoice number with a machine learning model for receipts that do not.

> **Data note:** all data is **synthetic** (`src/generate_data.py`): 150 customers, 1,743 invoices and 1,598 bank receipts with realistic noise (messy payer names, missing references, short payments, wrong digits). Table ideas are inspired by common accounts receivable concepts, not an actual Oracle E-Business Suite schema. Results show how the approach behaves on simulated data.

## Problem
Finance teams spend a lot of time matching payments to invoices. Receipts often have no invoice number, a misspelled payer name, or a slightly short amount. Every unmatched receipt becomes unapplied cash and needs investigation.

## Approach
1. **Tier 1 - rule:** extract an invoice number from the remittance text; apply if the invoice is open and the amount is within 8%.
2. **Tier 2 - ML:** for the rest, build candidate invoices (open, amount within 8%) and score each with a Gradient Boosting model using amount difference, payer-name similarity, invoice age, days past due, and whether the invoice is the oldest open item of that amount.
3. **Decision:** confidence >= 0.85 -> auto-apply; otherwise -> review queue with a suggested invoice.
4. **Control:** an invoice can be auto-applied only once; duplicates go to review.
5. **SQL reports** (`sql/queries.sql`): auto-apply rate, review queue, invoice aging, short payments, duplicate-application control check, monthly trend.
6. **Functional documents** (`docs/functional_documents.md`): requirements, gap analysis, design and test cases.

## Results (scored out-of-fold with 5-fold cross-validation)
| Measure | Value |
|---|---|
| Receipts | 1,598 |
| Matched by invoice-reference rule | 1,168 (accuracy 99.9%) |
| Needed ML matching | 430 (top-1 accuracy 96.3%) |
| Overall straight-through rate | 96.2% |
| Accuracy of auto-applied receipts | 99.6% (6 wrong out of 1,537) |
| Sent to manual review | 61 |

**Notes:** the model is weakest when many customers pay the same round amount (for example 25,000) with only a short bank-truncated name. Those cases are correctly routed to review. Results are optimistic compared with real data because the data is clean-ish and simulated.

## Run it
```bash
pip install -r requirements.txt
cd src && python pipeline.py && cd ..     # builds data/cashapp.db, report.json, match_model.joblib
python src/run_sql_reports.py             # run all SQL reports (or pass a report name)
pytest -q tests
streamlit run app/streamlit_app.py
```

## Structure
```
src/   generate_data.py, matching.py, pipeline.py, run_sql_reports.py
sql/   queries.sql (8 reports)
docs/  functional_documents.md
app/   streamlit_app.py
tests/ test_matching.py
```

## Limitations
- One receipt pays exactly one invoice (no partial or multi-invoice payments).
- Earlier receipts are assumed to be applied correctly when building the open-item list.
- Single currency; no EU statutory or tax rules.
- Synthetic data only.

## Tech stack
Python, pandas, scikit-learn, SQL (SQLite), Streamlit.
"# a-test-automation-suite" 
"# a-test-automation-suite" 
