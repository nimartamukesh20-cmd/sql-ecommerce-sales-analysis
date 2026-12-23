#!/usr/bin/env python3
"""Run the project's SQL analyses and export each result to a CSV file."""

from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from typing import Any


def export_query(
    connection: sqlite3.Connection, sql_path: Path, results_dir: Path
) -> list[dict[str, Any]]:
    sql = sql_path.read_text(encoding="utf-8")
    cursor = connection.execute(sql)
    if cursor.description is None:
        raise ValueError(f"{sql_path} did not return a result set")

    columns = [column[0] for column in cursor.description]
    rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
    output_path = results_dir / f"{sql_path.stem}.csv"
    with output_path.open("w", encoding="utf-8", newline="") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    return rows


def main() -> int:
    project_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--db",
        type=Path,
        default=project_dir / "ecommerce.db",
        help="SQLite database path (default: ./ecommerce.db)",
    )
    parser.add_argument(
        "--sql-dir",
        type=Path,
        default=project_dir / "sql",
        help="directory containing numbered .sql files (default: ./sql)",
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=project_dir / "results",
        help="CSV output directory (default: ./results)",
    )
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error(f"database does not exist: {args.db}")
    sql_files = sorted(args.sql_dir.glob("[0-9][0-9]_*.sql"))
    if len(sql_files) != 9:
        parser.error(
            f"expected 9 numbered SQL files in {args.sql_dir}, found {len(sql_files)}"
        )
    validation_sql = args.sql_dir / "validation_checks.sql"
    if not validation_sql.is_file():
        parser.error(f"validation query does not exist: {validation_sql}")

    args.results_dir.mkdir(parents=True, exist_ok=True)
    database_uri = f"{args.db.resolve().as_uri()}?mode=ro"
    try:
        with closing(sqlite3.connect(database_uri, uri=True)) as connection:
            results = {
                sql_path.stem: export_query(connection, sql_path, args.results_dir)
                for sql_path in sql_files
            }
            validation_rows = export_query(
                connection, validation_sql, args.results_dir
            )
            failed_checks = [
                row for row in validation_rows if row["passed"] != 1
            ]
            if not validation_rows or failed_checks:
                details = "; ".join(
                    f'{row["check_name"]}: {row["details"]}'
                    for row in failed_checks
                )
                raise RuntimeError(
                    "SQL validation failed"
                    if not details
                    else f"SQL validation failed: {details}"
                )
    except (OSError, sqlite3.Error, ValueError, RuntimeError) as error:
        print(f"Analysis failed: {error}", file=sys.stderr)
        return 1

    report = {
        "database": str(args.db.resolve()),
        "results_directory": str(args.results_dir.resolve()),
    }
    report["passed_sql_checks"] = [
        row["check_name"] for row in validation_rows
    ]
    report["exported_files"] = {
        f"{name}.csv": len(rows) for name, rows in results.items()
    }
    report["exported_files"][f"{validation_sql.stem}.csv"] = len(validation_rows)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
