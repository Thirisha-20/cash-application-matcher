"""Run the SQL report library against the SQLite database and print results."""
import os, re, sqlite3, sys
import pandas as pd

ROOT = os.path.join(os.path.dirname(__file__), "..")


def load_queries(path=os.path.join(ROOT, "sql", "queries.sql")):
    text = open(path, encoding="utf-8").read()
    parts = re.split(r"^-- name: (\S+)\s*$", text, flags=re.M)
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}


def run(name, db=os.path.join(ROOT, "data", "cashapp.db")):
    con = sqlite3.connect(db)
    try:
        return pd.read_sql_query(load_queries()[name], con)
    finally:
        con.close()


if __name__ == "__main__":
    pd.set_option("display.width", 200, "display.max_columns", 20)
    names = [sys.argv[1]] if len(sys.argv) > 1 else list(load_queries())
    for n in names:
        print(f"\n=== {n} ===")
        print(run(n).to_string(index=False))
