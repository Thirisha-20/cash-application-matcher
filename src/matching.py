"""Matching logic: remittance parsing (rule tier), candidate generation and ML features."""
import re
from difflib import SequenceMatcher
import numpy as np
import pandas as pd

LEGAL = {"pvt", "ltd", "llc", "inc", "gmbh"}
FEATURES = ["pct_diff", "abs_pct_diff", "name_sim", "name_sim_gap", "days_since_invoice", "days_past_due",
            "age_rank_same_amount", "amount_rank", "n_candidates"]
AMOUNT_WINDOW = 0.08  # candidate invoices must be within 8% of the receipt amount


def extract_invoice_ref(text: str):
    """Return an invoice id like INV-100045 if the remittance text contains a 6-digit invoice number."""
    m = re.search(r"(?:INV|BILL)[\s\-]?(\d{6})|\b(\d{6})\b", str(text).upper())
    if not m:
        return None
    return f"INV-{m.group(1) or m.group(2)}"


def norm_name(s: str) -> str:
    s = re.sub(r"[^a-z0-9 ]", "", str(s).lower())
    return " ".join(w for w in s.split() if w not in LEGAL)


def name_similarity(a: str, b: str) -> float:
    a, b = norm_name(a), norm_name(b)
    if not a or not b:
        return 0.0
    full = SequenceMatcher(None, a, b).ratio()
    pref = SequenceMatcher(None, a[: len(b)], b[: len(a)]).ratio()  # handles truncated bank names
    return max(full, pref)


def open_invoices_at(invoices: pd.DataFrame, paid_date: pd.Series, as_of) -> pd.DataFrame:
    """Open items in the ledger at a date: issued on/before the date and not yet paid earlier."""
    mask = (invoices["invoice_date"] <= as_of) & (paid_date.isna() | (paid_date >= as_of))
    return invoices[mask]


def candidates_for(receipt, open_inv: pd.DataFrame) -> pd.DataFrame:
    amt = receipt.receipt_amount
    c = open_inv[((amt - open_inv["invoice_amount"]) / open_inv["invoice_amount"]).abs() <= AMOUNT_WINDOW].copy()
    if c.empty:
        return c
    c["receipt_id"] = receipt.receipt_id
    c["pct_diff"] = (amt - c["invoice_amount"]) / c["invoice_amount"]
    c["abs_pct_diff"] = c["pct_diff"].abs()
    c["name_sim"] = [name_similarity(receipt.payer_name, n) for n in c["customer_name"]]
    c["name_sim_gap"] = c["name_sim"] - c["name_sim"].max()
    c["days_since_invoice"] = (receipt.receipt_date - c["invoice_date"]).dt.days
    c["days_past_due"] = (receipt.receipt_date - c["due_date"]).dt.days
    key = c["invoice_amount"].round(0)
    c["age_rank_same_amount"] = c.groupby(key)["invoice_date"].rank(method="first") - 1  # 0 = oldest open
    c["amount_rank"] = c["abs_pct_diff"].rank(method="min") - 1
    c["n_candidates"] = len(c)
    return c
