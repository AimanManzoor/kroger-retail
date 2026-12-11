"""Check dashboard impact using a shared DuckDB view and synthetic transactions."""

import argparse
from decimal import Decimal
import hashlib
import json

import duckdb

from dashboard.rea_schema import SCENARIOS, widget_checks
from src.build_analytics import ROOT, VIEW_SQL

LINEAGE_FILE = ROOT / "examples" / "rea" / "retail_lineage.json"
EXPECTED_EDGES = {
    ("retail_sales", "transaction_data"),
    ("retail_sales", "product"),
}
EXPECTED_REVENUE = Decimal("40.00")
FIXTURE_SQL = """
CREATE TABLE transaction_data (
    household_key INTEGER, basket_id INTEGER, day INTEGER, week_no INTEGER,
    product_id INTEGER, store_id INTEGER, quantity INTEGER,
    sales_value DECIMAL(12, 2), retail_disc DECIMAL(12, 2), coupon_disc DECIMAL(12, 2)
);
CREATE TABLE product (
    product_id INTEGER PRIMARY KEY, department VARCHAR, commodity_desc VARCHAR, brand VARCHAR
);
INSERT INTO product VALUES
    (101, 'DAIRY', 'MILK', 'Private'), (102, 'BAKERY', 'BREAD', 'National');
INSERT INTO transaction_data VALUES
    (1, 1001, 1, 1, 101, 1, 2, 12.00, 0, 0),
    (1, 1001, 1, 1, 102, 1, 1, 8.00, 0, 0),
    (2, 1002, 8, 2, 101, 1, 3, 15.00, 0, 0),
    (2, 1002, 8, 2, 999, 1, 1, 5.00, 0, 0);
"""


def inspect_lineage(snapshot):
    sql = VIEW_SQL.read_bytes()
    if snapshot["sql_sha256"] != hashlib.sha256(sql).hexdigest():
        raise ValueError("Graphify evidence is stale for the shared view")
    edges = snapshot["edges"]
    observed = {(edge["View"], edge["Reads from"]) for edge in edges}
    source = VIEW_SQL.relative_to(ROOT).as_posix()
    if observed != EXPECTED_EDGES or len(edges) != len(EXPECTED_EDGES):
        raise ValueError("Graphify edges differ from the expected fixture lineage")
    lines = sql.decode("utf-8").splitlines()
    for edge in edges:
        line = edge["Line"]
        if (
            edge["File"] != source
            or type(line) is not int
            or not 1 <= line <= len(lines)
            or edge["Reads from"] not in lines[line - 1].split()
        ):
            raise ValueError("Graphify source evidence does not match the SQL")
    return edges


def capture_lineage():
    from graphify.extract import extract

    graph = extract([VIEW_SQL], root=ROOT)
    if graph.get("failed_sources") or not graph.get("extracted_sources"):
        raise ValueError("Graphify did not finish extracting the shared view")
    names = {node["id"]: node["label"] for node in graph["nodes"]}
    edges = [
        {"View": names[edge["source"]], "Reads from": names[edge["target"]],
         "File": edge["source_file"], "Line": int(edge["source_location"].removeprefix("L"))}
        for edge in graph["edges"] if edge["relation"] == "reads_from"
    ]
    snapshot = {
        "sql_sha256": hashlib.sha256(VIEW_SQL.read_bytes()).hexdigest(),
        "edges": sorted(edges, key=lambda edge: edge["Line"]),
    }
    inspect_lineage(snapshot)
    return snapshot


def run_review(scenario):
    sql = VIEW_SQL.read_text(encoding="utf-8")
    if scenario == "rename_sales_value":
        old, new = "t.SALES_VALUE,", "t.SALES_VALUE AS revenue,"
    elif scenario == "inner_join":
        old, new = "LEFT JOIN product", "INNER JOIN product"
    elif scenario != "baseline":
        raise ValueError(f"Unknown scenario: {scenario}")
    if scenario != "baseline":
        if sql.count(old) != 1:
            raise ValueError("The selected change does not match the shared view")
        sql = sql.replace(old, new, 1)

    with duckdb.connect(":memory:") as con:
        con.execute(FIXTURE_SQL)
        con.execute(sql)
        columns = [column[0] for column in con.execute("SELECT * FROM retail_sales LIMIT 0").description]
        checks = widget_checks(columns)
        actual = None
        if "sales_value" in {column.casefold() for column in columns}:
            actual = con.execute("SELECT SUM(sales_value) FROM retail_sales").fetchone()[0]
    if actual is None:
        metric_status = "Unavailable"
    elif actual == EXPECTED_REVENUE:
        metric_status = "Pass"
    else:
        metric_status = "Fail"
    failed_widgets = sum(check["Status"] != "Pass" for check in checks)
    return {
        "widget_checks": checks,
        "failed_widgets": failed_widgets,
        "expected_revenue": EXPECTED_REVENUE,
        "actual_revenue": actual,
        "metric_status": metric_status,
        "review_required": bool(failed_widgets or metric_status != "Pass"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture-lineage", action="store_true")
    args = parser.parse_args()
    if args.capture_lineage:
        snapshot = capture_lineage()
        LINEAGE_FILE.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {LINEAGE_FILE.relative_to(ROOT)}")
        return 0
    inspect_lineage(json.loads(LINEAGE_FILE.read_text(encoding="utf-8")))
    expected = {
        "baseline": (0, Decimal("40.00"), "Pass"),
        "rename_sales_value": (3, None, "Unavailable"),
        "inner_join": (0, Decimal("35.00"), "Fail"),
    }
    passed = True
    for scenario in SCENARIOS:
        result = run_review(scenario)
        actual = (result["failed_widgets"], result["actual_revenue"], result["metric_status"])
        matches = actual == expected[scenario]
        passed = passed and matches
        print(f"{'PASS' if matches else 'FAIL'} | {scenario}: {actual}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
