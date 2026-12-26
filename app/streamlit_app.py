import os, sys, json
import pandas as pd
import streamlit as st

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))
from run_sql_reports import load_queries, run  # noqa: E402

st.set_page_config(page_title="Cash Application Matcher", layout="wide")
st.title("Cash Application Auto-Matcher")
st.caption("Matches bank receipts to open invoices (rule + ML) and routes uncertain ones to review. All data is synthetic.")

report = json.load(open(os.path.join(ROOT, "report.json")))
o = report["overall"]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Receipts", f"{report['receipts']:,}")
c2.metric("Straight-through rate", f"{o['straight_through_rate']:.1%}")
c3.metric("Accuracy of auto-applied", f"{o['accuracy_of_auto_applied']:.1%}")
c4.metric("In manual review", o["sent_to_manual_review"])

tab1, tab2 = st.tabs(["Review queue", "SQL reports"])
with tab1:
    st.write("Receipts the system was not confident about, largest first.")
    st.dataframe(run("02_unapplied_cash_review_queue"), width="stretch")
with tab2:
    queries = load_queries()
    name = st.selectbox("Report", list(queries))
    st.code(queries[name], language="sql")
    df = run(name)
    st.dataframe(df, width="stretch")
    st.download_button("Download CSV", df.to_csv(index=False), f"{name}.csv")
