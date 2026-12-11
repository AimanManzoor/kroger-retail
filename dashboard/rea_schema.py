"""Capture and check schema evidence for a fixed synthetic retail fixture."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "rea"
SNAPSHOT = FIXTURE / "retail_schema.json"
REA_VERSION = "6.9.0"
SCENARIOS = {
    "baseline": "Current SQL",
    "rename_sales_value": "Rename sales_value to revenue",
    "inner_join": "Change LEFT JOIN to INNER JOIN",
}
OBJECTS = {"product": "table", "transaction_data": "table", "retail_sales": "view"}

# Required output fields for the existing dashboard's demo queries.
WIDGET_FIELDS = {
    "Sales and activity KPIs": {"sales_value", "household_key", "basket_id", "product_id"},
    "Weekly sales chart": {"week_no", "sales_value"},
    "Product category chart": {"commodity_desc", "sales_value"},
    "Department filter": {"department"},
    "Frequency-based recommendations": {"household_key", "basket_id", "product_id", "commodity_desc"},
}


def fixture_sql(scenario):
    source = (FIXTURE / "retail_demo.sql").read_text(encoding="utf-8")
    if scenario == "baseline":
        return source
    if scenario == "rename_sales_value" and source.count("AS sales_value") == 1:
        return source.replace("AS sales_value", "AS revenue")
    if scenario == "inner_join" and source.count("LEFT JOIN") == 1:
        return source.replace("LEFT JOIN", "INNER JOIN")
    raise ValueError(f"Unknown or invalid fixture scenario: {scenario}")


def fixture_metadata(connection):
    # Only the checked-in SQL fixture is executed to create this database.
    definitions = connection.execute(
        "SELECT name, type, sql FROM sqlite_schema WHERE type IN ('table', 'view')"
    )
    objects = {name: {"type": kind, "sql": sql} for name, kind, sql in definitions}
    columns = [row[1] for row in connection.execute("PRAGMA table_info(retail_sales)")]
    return {"objects": objects, "view_columns": columns}


def project_rea_output(value):
    """Keep stored DDL from the single database-scope schema envelope."""
    schemas = []

    def collect(node):
        if isinstance(node, dict):
            schema = node.get("schema")
            if isinstance(schema, dict) and schema.get("scope") == "database":
                schemas.append(schema)
            for child in node.values():
                collect(child)
        elif isinstance(node, list):
            for child in node:
                collect(child)

    collect(value)
    if len(schemas) != 1:
        raise ValueError("Expected one database-scope REA schema")

    objects = {}
    for kind, field in (("table", "tables"), ("view", "views")):
        for item in schemas[0][field]:
            name, sql = item["name"], item["sql"]
            if name in objects or OBJECTS.get(name) != kind or not isinstance(sql, str):
                raise ValueError("Unexpected or duplicate REA schema object")
            objects[name] = {"type": kind, "sql": sql}
    if set(objects) != set(OBJECTS):
        raise ValueError("Incomplete REA schema")
    return objects


def validate_snapshot(snapshot):
    if snapshot["rea_version"] != REA_VERSION or set(snapshot["scenarios"]) != set(SCENARIOS):
        raise ValueError("Snapshot version or scenarios do not match the fixture")
    for scenario in SCENARIOS:
        with closing(sqlite3.connect(":memory:")) as con:
            con.executescript(fixture_sql(scenario))
            expected = fixture_metadata(con)
        if snapshot["scenarios"][scenario] != expected:
            raise ValueError(f"Schema evidence differs from the fixture for {scenario}")
    return snapshot


def widget_checks(columns):
    available = {name.casefold() for name in columns}
    return [
        {"Widget": widget, "Status": "Review required" if missing else "Pass",
         "Missing fields": ", ".join(missing)}
        for widget, required in WIDGET_FIELDS.items()
        for missing in [sorted(required - available)]
    ]


def capture_snapshot():
    snapshot = {"rea_version": REA_VERSION, "scenarios": {}}
    with TemporaryDirectory(prefix="retail-rea-") as directory:
        for scenario in SCENARIOS:
            path = Path(directory) / f"{scenario}.sqlite"
            with closing(sqlite3.connect(path)) as con:
                con.executescript(fixture_sql(scenario))
                columns = fixture_metadata(con)["view_columns"]

            result = subprocess.run(
                ["npx", "--yes", f"--package=rea-agents@{REA_VERSION}", "rea",
                 "inspect-sqlite-database", str(path), "--schema-scope", "database", "--json"],
                check=True, capture_output=True, text=True, timeout=120,
            )
            snapshot["scenarios"][scenario] = {
                "objects": project_rea_output(json.loads(result.stdout)),
                "view_columns": columns,
            }
    return validate_snapshot(snapshot)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify", "capture"))
    parser.add_argument("--output", type=Path, help="New JSON file for capture")
    args = parser.parse_args()
    try:
        if args.action == "verify":
            if args.output:
                parser.error("--output is available with capture")
            validate_snapshot(json.loads(SNAPSHOT.read_text(encoding="utf-8")))
            print("Verified all synthetic REA schema scenarios.")
        else:
            report = json.dumps(capture_snapshot(), indent=2, sort_keys=True) + "\n"
            if args.output:
                with args.output.open("x", encoding="utf-8") as output:
                    output.write(report)
            else:
                print(report, end="")
    except subprocess.CalledProcessError as error:
        parser.exit(1, f"REA inspection failed: {error.stderr.strip()}\n")
    except (OSError, ValueError, TypeError, KeyError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"Schema verification did not complete: {error}\n")


if __name__ == "__main__":
    main()
