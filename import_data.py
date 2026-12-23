#!/usr/bin/env python3
"""Import the Olist CSV files into a relational SQLite database."""

from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any


TABLES: list[dict[str, Any]] = [
    {
        "name": "customers",
        "file": "olist_customers_dataset.csv",
        "columns": [
            ("customer_id", "TEXT PRIMARY KEY", "text"),
            ("customer_unique_id", "TEXT NOT NULL", "text"),
            ("customer_zip_code_prefix", "TEXT NOT NULL", "text"),
            ("customer_city", "TEXT NOT NULL", "text"),
            ("customer_state", "TEXT NOT NULL", "text"),
        ],
    },
    {
        "name": "geolocation",
        "file": "olist_geolocation_dataset.csv",
        "columns": [
            ("geolocation_zip_code_prefix", "TEXT NOT NULL", "text"),
            ("geolocation_lat", "REAL NOT NULL", "real"),
            ("geolocation_lng", "REAL NOT NULL", "real"),
            ("geolocation_city", "TEXT NOT NULL", "text"),
            ("geolocation_state", "TEXT NOT NULL", "text"),
        ],
        "extra_sql": "geolocation_id INTEGER PRIMARY KEY",
    },
    {
        "name": "sellers",
        "file": "olist_sellers_dataset.csv",
        "columns": [
            ("seller_id", "TEXT PRIMARY KEY", "text"),
            ("seller_zip_code_prefix", "TEXT NOT NULL", "text"),
            ("seller_city", "TEXT NOT NULL", "text"),
            ("seller_state", "TEXT NOT NULL", "text"),
        ],
    },
    {
        "name": "products",
        "file": "olist_products_dataset.csv",
        "columns": [
            ("product_id", "TEXT PRIMARY KEY", "text"),
            ("product_category_name", "TEXT", "text"),
            ("product_name_lenght", "INTEGER", "integer"),
            ("product_description_lenght", "INTEGER", "integer"),
            ("product_photos_qty", "INTEGER", "integer"),
            ("product_weight_g", "INTEGER", "integer"),
            ("product_length_cm", "INTEGER", "integer"),
            ("product_height_cm", "INTEGER", "integer"),
            ("product_width_cm", "INTEGER", "integer"),
        ],
    },
    {
        "name": "product_category_translation",
        "file": "product_category_name_translation.csv",
        "columns": [
            ("product_category_name", "TEXT PRIMARY KEY", "text"),
            ("product_category_name_english", "TEXT NOT NULL", "text"),
        ],
    },
    {
        "name": "orders",
        "file": "olist_orders_dataset.csv",
        "columns": [
            ("order_id", "TEXT PRIMARY KEY", "text"),
            (
                "customer_id",
                "TEXT NOT NULL REFERENCES customers(customer_id)",
                "text",
            ),
            ("order_status", "TEXT NOT NULL", "text"),
            ("order_purchase_timestamp", "TEXT NOT NULL", "text"),
            ("order_approved_at", "TEXT", "text"),
            ("order_delivered_carrier_date", "TEXT", "text"),
            ("order_delivered_customer_date", "TEXT", "text"),
            ("order_estimated_delivery_date", "TEXT NOT NULL", "text"),
        ],
    },
    {
        "name": "order_items",
        "file": "olist_order_items_dataset.csv",
        "columns": [
            ("order_id", "TEXT NOT NULL REFERENCES orders(order_id)", "text"),
            ("order_item_id", "INTEGER NOT NULL", "integer"),
            ("product_id", "TEXT NOT NULL REFERENCES products(product_id)", "text"),
            ("seller_id", "TEXT NOT NULL REFERENCES sellers(seller_id)", "text"),
            ("shipping_limit_date", "TEXT NOT NULL", "text"),
            ("price", "REAL NOT NULL", "real"),
            ("freight_value", "REAL NOT NULL", "real"),
        ],
        "table_constraints": "PRIMARY KEY (order_id, order_item_id)",
    },
    {
        "name": "order_payments",
        "file": "olist_order_payments_dataset.csv",
        "columns": [
            ("order_id", "TEXT NOT NULL REFERENCES orders(order_id)", "text"),
            ("payment_sequential", "INTEGER NOT NULL", "integer"),
            ("payment_type", "TEXT NOT NULL", "text"),
            ("payment_installments", "INTEGER NOT NULL", "integer"),
            ("payment_value", "REAL NOT NULL", "real"),
        ],
        "table_constraints": "PRIMARY KEY (order_id, payment_sequential)",
    },
    {
        "name": "order_reviews",
        "file": "olist_order_reviews_dataset.csv",
        "columns": [
            ("review_id", "TEXT NOT NULL", "text"),
            ("order_id", "TEXT NOT NULL REFERENCES orders(order_id)", "text"),
            ("review_score", "INTEGER NOT NULL", "integer"),
            ("review_comment_title", "TEXT", "text"),
            ("review_comment_message", "TEXT", "text"),
            ("review_creation_date", "TEXT NOT NULL", "text"),
            ("review_answer_timestamp", "TEXT NOT NULL", "text"),
        ],
        "extra_sql": "review_row_id INTEGER PRIMARY KEY",
    },
]

DROP_ORDER = [
    "order_reviews",
    "order_payments",
    "order_items",
    "orders",
    "product_category_translation",
    "products",
    "sellers",
    "geolocation",
    "customers",
]


def parse_value(value: str | None, kind: str) -> str | int | float | None:
    if value is None or value.strip() == "":
        return None
    if kind == "integer":
        return int(value)
    if kind == "real":
        return float(value)
    return value


def create_table_sql(spec: dict[str, Any]) -> str:
    definitions = [
        f'"{name}" {definition}' for name, definition, _kind in spec["columns"]
    ]
    extra_sql = spec.get("extra_sql")
    if extra_sql:
        definitions.insert(0, extra_sql)
    table_constraints = spec.get("table_constraints")
    if table_constraints:
        definitions.append(table_constraints)
    return f'CREATE TABLE "{spec["name"]}" ({", ".join(definitions)})'


def import_table(
    connection: sqlite3.Connection, spec: dict[str, Any], data_dir: Path
) -> int:
    csv_path = data_dir / spec["file"]
    expected_columns = [column[0] for column in spec["columns"]]
    insert_columns = ", ".join(f'"{name}"' for name in expected_columns)
    placeholders = ", ".join("?" for _ in expected_columns)
    insert_sql = (
        f'INSERT INTO "{spec["name"]}" ({insert_columns}) '
        f"VALUES ({placeholders})"
    )
    count = 0
    batch: list[tuple[str | int | float | None, ...]] = []

    with csv_path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames != expected_columns:
            raise ValueError(
                f"{csv_path}: expected columns {expected_columns}, "
                f"found {reader.fieldnames}"
            )
        for line_number, row in enumerate(reader, start=2):
            try:
                batch.append(
                    tuple(
                        parse_value(row[name], kind)
                        for name, _definition, kind in spec["columns"]
                    )
                )
            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"{csv_path}:{line_number}: invalid row value: {error}"
                ) from error
            if len(batch) >= 10_000:
                connection.executemany(insert_sql, batch)
                count += len(batch)
                batch.clear()

    if batch:
        connection.executemany(insert_sql, batch)
        count += len(batch)
    return count


def verify_database(
    connection: sqlite3.Connection, expected_counts: dict[str, int]
) -> dict[str, Any]:
    tables: dict[str, Any] = {}
    for spec in TABLES:
        name = spec["name"]
        row_count = connection.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
        if row_count != expected_counts[name]:
            raise RuntimeError(
                f"{name}: imported {row_count} rows, expected {expected_counts[name]}"
            )

        missing_values = {}
        for column, _definition, _kind in spec["columns"]:
            null_count = connection.execute(
                f'SELECT COUNT(*) FROM "{name}" WHERE "{column}" IS NULL'
            ).fetchone()[0]
            if null_count:
                missing_values[column] = null_count
        tables[name] = {"rows": row_count, "missing_values": missing_values}

    foreign_key_violations = [
        dict(row)
        for row in connection.execute("PRAGMA foreign_key_check").fetchall()
    ]
    integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
    if foreign_key_violations:
        raise RuntimeError(f"foreign key violations: {foreign_key_violations[:10]}")
    if integrity != "ok":
        raise RuntimeError(f"SQLite integrity check failed: {integrity}")

    return {
        "tables": tables,
        "foreign_key_violations": foreign_key_violations,
        "integrity_check": integrity,
    }


def main() -> int:
    project_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=project_dir / "data",
        help="directory containing the nine Olist CSV files (default: ./data)",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=project_dir / "ecommerce.db",
        help="SQLite database output path (default: ./ecommerce.db)",
    )
    args = parser.parse_args()
    args.db.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(args.db)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        connection.execute("BEGIN")
        for table_name in DROP_ORDER:
            connection.execute(f'DROP TABLE IF EXISTS "{table_name}"')
        for spec in TABLES:
            connection.execute(create_table_sql(spec))

        expected_counts = {}
        for spec in TABLES:
            expected_counts[spec["name"]] = import_table(
                connection, spec, args.data_dir
            )

        connection.execute(
            "CREATE INDEX idx_orders_customer_id ON orders(customer_id)"
        )
        connection.execute(
            "CREATE INDEX idx_order_items_product_id ON order_items(product_id)"
        )
        connection.execute(
            "CREATE INDEX idx_order_items_seller_id ON order_items(seller_id)"
        )
        connection.execute(
            "CREATE INDEX idx_order_payments_order_id ON order_payments(order_id)"
        )
        connection.execute(
            "CREATE INDEX idx_order_reviews_order_id ON order_reviews(order_id)"
        )
        connection.execute(
            "CREATE INDEX idx_geolocation_zip_code "
            "ON geolocation(geolocation_zip_code_prefix)"
        )
        report = verify_database(connection, expected_counts)
        connection.commit()
    except (OSError, csv.Error, sqlite3.Error, ValueError, RuntimeError) as error:
        connection.rollback()
        print(f"Import failed: {error}", file=sys.stderr)
        return 1
    finally:
        connection.close()

    report["database"] = str(args.db.resolve())
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
