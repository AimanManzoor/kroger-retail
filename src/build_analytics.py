from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "processed" / "retail.duckdb"
VIEW_SQL = ROOT / "sql" / "retail_sales.sql"


def main():
    if not DB_PATH.is_file():
        raise SystemExit(f"Database not found: {DB_PATH}")
    with duckdb.connect(str(DB_PATH)) as con:
        con.execute(VIEW_SQL.read_text(encoding="utf-8"))
        row_count = con.execute("SELECT COUNT(*) FROM retail_sales").fetchone()[0]
    print(f"Retail analytical view created. Rows: {row_count:,}")


if __name__ == "__main__":
    main()
