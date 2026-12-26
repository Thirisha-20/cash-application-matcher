"""Generate SYNTHETIC accounts-receivable invoices and bank receipts for cash application.

Everything here is simulated. Table/column ideas are inspired by common AR concepts
(invoices, receipts, applications), not an actual Oracle E-Business Suite schema.
"""
import numpy as np
import pandas as pd

W1 = ["Northwind", "Bluepeak", "Greenfield", "Sunrise", "Ironclad", "Silverline", "Redwood", "Oakridge",
      "Lakeview", "Summit", "Harbor", "Crescent", "Evergreen", "Pioneer", "Vertex", "Quantum", "Zenith",
      "Falcon", "Orion", "Maple", "Coastal", "Riverstone", "Brightway", "Cedar", "Atlas"]
W2 = ["Traders", "Logistics", "Foods", "Textiles", "Systems", "Retail", "Pharma", "Motors", "Electronics",
      "Packaging", "Industries", "Supplies", "Services", "Solutions", "Distributors"]
SUFFIX = ["Pvt Ltd", "Ltd", "LLC", "Inc", "GmbH"]
RECURRING_AMOUNTS = [500, 750, 1000, 1200, 1500, 2000, 2500, 3000, 4500, 5000, 7500, 10000, 12000, 15000, 25000]


def noisy_name(name: str, rng) -> str:
    """Mimic how a bank statement may show a payer name."""
    parts = name.split()
    out = parts[:]
    r = rng.random()
    if r < 0.25:
        out = parts[:-2] if len(parts) > 2 else parts            # drop legal suffix
    elif r < 0.5:
        out = [p[:5] if len(p) > 5 else p for p in parts]        # abbreviate words
    elif r < 0.65:
        s = " ".join(parts)
        i = rng.integers(1, max(2, len(s) - 2))
        s = s[:i] + s[i + 1] + s[i] + s[i + 2:]                    # swap two letters
        out = s.split()
    s = " ".join(out)
    if rng.random() < 0.25:
        s = s[:18]                                                 # truncated by bank field length
    return s.upper() if rng.random() < 0.7 else s


def generate(n_customers=150, months=12, seed=7):
    rng = np.random.default_rng(seed)
    names = set()
    while len(names) < n_customers:
        names.add(f"{rng.choice(W1)} {rng.choice(W2)} {rng.choice(SUFFIX)}")
    customers = pd.DataFrame({"customer_id": [f"C{1000 + i}" for i in range(n_customers)], "customer_name": sorted(names)})

    start = pd.Timestamp("2025-01-01")
    inv = []
    for cid, cname in zip(customers.customer_id, customers.customer_name):
        if rng.random() < 0.45:  # recurring billing, same amount every month
            amt = float(rng.choice(RECURRING_AMOUNTS))
            for m in range(months):
                d = start + pd.DateOffset(months=m) + pd.Timedelta(days=int(rng.integers(0, 5)))
                inv.append((cid, d, amt))
        else:
            for _ in range(int(rng.integers(6, 18))):
                d = start + pd.Timedelta(days=int(rng.integers(0, months * 30)))
                inv.append((cid, d, round(float(np.exp(rng.normal(7.5, 1.0))), 2)))
    inv = pd.DataFrame(inv, columns=["customer_id", "invoice_date", "invoice_amount"]).sort_values("invoice_date").reset_index(drop=True)
    inv["invoice_id"] = [f"INV-{100000 + i}" for i in range(len(inv))]
    inv["due_date"] = inv["invoice_date"] + pd.Timedelta(days=30)
    inv = inv.merge(customers, on="customer_id")

    pay, truth = [], []
    for row in inv.itertuples():
        if rng.random() > 0.92:  # ~8% stay unpaid
            continue
        pdate = row.due_date + pd.Timedelta(days=int(np.clip(rng.normal(3, 10), -20, 45)))
        pdate = max(pdate, row.invoice_date + pd.Timedelta(days=3))
        amt = row.invoice_amount
        if rng.random() < 0.12:  # short payment (deduction / bank charge)
            amt = round(amt * rng.uniform(0.95, 0.99), 2)
        r = rng.random()
        num = int(row.invoice_id.split("-")[1])
        if r < 0.55:
            if rng.random() < 0.04:
                num = num - num % 10 + int(rng.integers(0, 10))   # remitter typed a wrong last digit
            text = f"PAYMENT FOR INV-{num}"
        elif r < 0.75:
            text = rng.choice([f"INV{num} PMT", f"inv {num}", f"BILL {num} SETTLEMENT"])
        else:
            text = rng.choice(["WIRE TRANSFER", "NEFT CR", "PAYMENT RECEIVED", "RTGS CREDIT", "ACH CREDIT"])
        pay.append((pdate, noisy_name(row.customer_name, rng), amt, str(text)))
        truth.append(row.invoice_id)
    rec = pd.DataFrame(pay, columns=["receipt_date", "payer_name", "receipt_amount", "remittance_text"])
    rec["true_invoice_id"] = truth
    rec = rec.sort_values("receipt_date").reset_index(drop=True)
    rec["receipt_id"] = [f"RCPT-{500000 + i}" for i in range(len(rec))]
    return customers, inv, rec


if __name__ == "__main__":
    c, i, r = generate()
    print(len(c), "customers,", len(i), "invoices,", len(r), "receipts")
