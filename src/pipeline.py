"""Run the 2-tier cash application pipeline: invoice-reference rule, then ML match scoring."""
import json, os
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.model_selection import GroupKFold

from generate_data import generate
from matching import FEATURES, AMOUNT_WINDOW, extract_invoice_ref, candidates_for, open_invoices_at

AUTO_APPLY_THRESHOLD = 0.85
HERE = os.path.dirname(__file__)
DATA = os.path.join(HERE, "..", "data")


def build_all(invoices, receipts):
    """Tier 1 (rule) decisions + ML candidate table for the remaining receipts."""
    paid = receipts.set_index("true_invoice_id")["receipt_date"]
    paid_date = invoices["invoice_id"].map(paid)  # ledger state: when each invoice was really paid
    inv_idx = invoices.set_index("invoice_id")
    rule_rows, cand_frames = [], []
    for r in receipts.itertuples():
        open_inv = open_invoices_at(invoices, paid_date, r.receipt_date)
        ref = extract_invoice_ref(r.remittance_text)
        if ref is not None and ref in set(open_inv["invoice_id"]):
            a = inv_idx.at[ref, "invoice_amount"]
            if abs(r.receipt_amount - a) / a <= AMOUNT_WINDOW:
                rule_rows.append((r.receipt_id, ref, "RULE_INVOICE_REF", 1.0))
                continue
        c = candidates_for(r, open_inv)
        if not c.empty:
            c["label"] = (c["invoice_id"] == r.true_invoice_id).astype(int)
            cand_frames.append(c)
    rule = pd.DataFrame(rule_rows, columns=["receipt_id", "invoice_id", "method", "confidence"])
    cands = pd.concat(cand_frames, ignore_index=True) if cand_frames else pd.DataFrame()
    return rule, cands


def new_model():
    return GradientBoostingClassifier(n_estimators=150, max_depth=3, learning_rate=0.1, random_state=42)


def out_of_fold_scores(cands):
    """Honest scoring: every receipt is scored by a model that never saw it in training."""
    scores = np.zeros(len(cands))
    for tr, te in GroupKFold(n_splits=5).split(cands, groups=cands["receipt_id"]):
        m = new_model().fit(cands.iloc[tr][FEATURES], cands.iloc[tr]["label"])
        scores[te] = m.predict_proba(cands.iloc[te][FEATURES])[:, 1]
    return scores


def decide(receipts, rule, cands, scores):
    cands = cands.assign(score=scores)
    top = cands.sort_values("score", ascending=False).groupby("receipt_id").head(1)
    ml = pd.DataFrame({"receipt_id": top["receipt_id"], "invoice_id": top["invoice_id"],
                       "method": "ML_MATCH", "confidence": top["score"].round(4)})
    ml["status"] = np.where(ml["confidence"] >= AUTO_APPLY_THRESHOLD, "APPLIED", "REVIEW")
    rule = rule.assign(status="APPLIED")
    dec = pd.concat([rule, ml], ignore_index=True)
    missing = receipts.loc[~receipts["receipt_id"].isin(dec["receipt_id"]), "receipt_id"]
    none = pd.DataFrame({"receipt_id": missing, "invoice_id": None, "method": "NO_CANDIDATE", "confidence": 0.0, "status": "REVIEW"})
    dec = pd.concat([dec, none], ignore_index=True)
    # Control: one invoice may only be auto-applied once. Keep the most confident receipt
    # (earliest on ties) and send the others to manual review.
    applied = dec[dec["status"] == "APPLIED"].sort_values(["invoice_id", "confidence", "receipt_id"], ascending=[True, False, True])
    dup = applied[applied.duplicated("invoice_id", keep="first")].index
    dec.loc[dup, "status"] = "REVIEW"
    return dec


def evaluate(dec, receipts, cands):
    d = dec.merge(receipts[["receipt_id", "true_invoice_id"]], on="receipt_id")
    d["correct"] = (d["invoice_id"] == d["true_invoice_id"])
    n = len(d)
    applied = d[d.status == "APPLIED"]
    rule = d[d.method == "RULE_INVOICE_REF"]
    ml = d[d.method == "ML_MATCH"]
    ml_applied = ml[ml.status == "APPLIED"]
    report = {
        "receipts": n,
        "candidate_recall_for_ml_receipts": round(float(cands.groupby("receipt_id")["label"].max().mean()), 3),
        "tier1_rule": {"receipts": len(rule), "accuracy": round(float(rule.correct.mean()), 3)},
        "tier2_ml_all_top1_accuracy": round(float(ml.correct.mean()), 3),
        "tier2_ml_auto_applied": {"receipts": len(ml_applied), "precision": round(float(ml_applied.correct.mean()), 3)},
        "overall": {
            "straight_through_rate": round(len(applied) / n, 3),
            "accuracy_of_auto_applied": round(float(applied.correct.mean()), 3),
            "sent_to_manual_review": int((d.status == "REVIEW").sum()),
            "wrongly_auto_applied": int((~applied.correct).sum()),
        },
        "auto_apply_threshold": AUTO_APPLY_THRESHOLD,
    }
    return report


def main():
    os.makedirs(DATA, exist_ok=True)
    customers, invoices, receipts = generate()
    rule, cands = build_all(invoices, receipts)
    scores = out_of_fold_scores(cands)
    dec = decide(receipts, rule, cands, scores)
    report = evaluate(dec, receipts, cands)
    json.dump(report, open(os.path.join(HERE, "..", "report.json"), "w"), indent=2)

    final = new_model().fit(cands[FEATURES], cands["label"])
    joblib.dump(final, os.path.join(HERE, "..", "match_model.joblib"))

    import sqlite3
    db = os.path.join(DATA, "cashapp.db")
    if os.path.exists(db):
        os.remove(db)
    con = sqlite3.connect(db)
    inv_out = invoices.drop(columns=["customer_name"]).copy()
    for col in ("invoice_date", "due_date"):
        inv_out[col] = inv_out[col].dt.strftime("%Y-%m-%d")
    rec_out = receipts.drop(columns=["true_invoice_id"]).copy()
    rec_out["receipt_date"] = rec_out["receipt_date"].dt.strftime("%Y-%m-%d")
    customers.to_sql("customers", con, index=False)
    inv_out.to_sql("ar_invoices", con, index=False)
    rec_out.to_sql("bank_receipts", con, index=False)
    dec.to_sql("cash_applications", con, index=False)
    receipts[["receipt_id", "true_invoice_id"]].to_sql("ground_truth", con, index=False)  # synthetic validation only
    con.close()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
