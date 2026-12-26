import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from matching import extract_invoice_ref, name_similarity
from generate_data import generate
from run_sql_reports import load_queries


def test_extract_invoice_ref_variants():
    assert extract_invoice_ref("PAYMENT FOR INV-100045") == "INV-100045"
    assert extract_invoice_ref("INV100045 PMT") == "INV-100045"
    assert extract_invoice_ref("inv 100045") == "INV-100045"
    assert extract_invoice_ref("WIRE TRANSFER") is None


def test_name_similarity_handles_bank_noise():
    assert name_similarity("NORTHWIND TRADERS", "Northwind Traders Pvt Ltd") > 0.9
    assert name_similarity("Northwind Traders Pvt Ltd", "Falcon Foods LLC") < 0.5


def test_generated_data_is_consistent():
    c, i, r = generate(n_customers=20, months=6, seed=1)
    assert r["true_invoice_id"].isin(i["invoice_id"]).all()
    assert i["invoice_id"].is_unique and r["receipt_id"].is_unique


def test_sql_library_loads_all_reports():
    assert len(load_queries()) == 8
