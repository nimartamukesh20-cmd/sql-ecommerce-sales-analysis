#!/usr/bin/env python3
"""Create presentation-ready charts from the existing SQL result CSV files."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.ticker import FuncFormatter, PercentFormatter


COLORS = {
    "navy": "#17324D",
    "blue": "#457B9D",
    "teal": "#2A9D8F",
    "gold": "#E9C46A",
    "coral": "#E76F51",
    "slate": "#8A9AA8",
    "light": "#DCE6ED",
    "text": "#243746",
    "muted": "#5D6B75",
}
BAR_PALETTE = [
    COLORS["navy"],
    COLORS["blue"],
    COLORS["teal"],
    COLORS["gold"],
    COLORS["coral"],
    COLORS["slate"],
]


def compact_currency_tick(value: float, position: int) -> str:
    del position
    return format_compact_brl(value)


def read_result(
    results_dir: Path, filename: str, required_columns: set[str]
) -> pd.DataFrame:
    path = results_dir / filename
    if not path.is_file():
        raise FileNotFoundError(f"Required SQL result not found: {path}")

    frame = pd.read_csv(path)
    missing_columns = required_columns.difference(frame.columns)
    if missing_columns:
        raise ValueError(
            f"{path} is missing required columns: {', '.join(sorted(missing_columns))}"
        )
    if frame.empty:
        raise ValueError(f"SQL result contains no rows: {path}")
    return frame


def format_brl(value: float) -> str:
    formatted = f"{value:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"R$ {formatted}"


def format_compact_brl(value: float) -> str:
    if abs(value) >= 1_000_000:
        amount = f"{value / 1_000_000:.1f}".replace(".", ",")
        return f"R$ {amount} mi"
    if abs(value) >= 1_000:
        return f"R$ {value / 1_000:.0f} mil"
    return format_brl(value)


def format_percentage(value: float) -> str:
    return f"{value:.2f}%".replace(".", ",")


def format_count(value: int) -> str:
    return f"{int(value):,}".replace(",", ".")


def create_chart(
    title: str,
    subtitle: str,
    *,
    figsize: tuple[float, float] = (11, 6),
    left: float = 0.12,
) -> tuple[plt.Figure, Axes]:
    fig, ax = plt.subplots(figsize=figsize)
    fig.suptitle(
        title,
        x=0.08,
        y=0.97,
        ha="left",
        fontsize=16,
        fontweight="bold",
        color=COLORS["navy"],
    )
    fig.text(
        0.08,
        0.895,
        subtitle,
        ha="left",
        fontsize=9,
        color=COLORS["muted"],
    )
    fig.subplots_adjust(left=left, right=0.95, top=0.81, bottom=0.14)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=COLORS["light"], linewidth=0.8)
    ax.tick_params(colors=COLORS["text"], labelsize=9)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color(COLORS["light"])
    return fig, ax


def save_chart(fig: plt.Figure, output_dir: Path, filename: str) -> Path:
    output_path = output_dir / filename
    fig.savefig(
        output_path,
        dpi=300,
        bbox_inches="tight",
        facecolor="white",
        metadata={"Title": filename.removesuffix(".png").replace("_", " ").title()},
    )
    plt.close(fig)
    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise OSError(f"Chart was not saved correctly: {output_path}")
    return output_path


def plot_monthly_sales(results_dir: Path, output_dir: Path) -> Path:
    data = read_result(
        results_dir,
        "02_monthly_sales_and_orders.csv",
        {"sales_month", "merchandise_sales"},
    )
    months = pd.to_datetime(data["sales_month"], format="%Y-%m-%d", errors="raise")
    sales = pd.to_numeric(data["merchandise_sales"], errors="raise")
    if sales.isna().any():
        raise ValueError("Monthly merchandise sales contain missing values")

    fig, ax = create_chart(
        "Monthly merchandise sales",
        "Delivered orders only; partial first and last months are excluded.",
        figsize=(13, 6.5),
        left=0.09,
    )
    ax.plot(
        months,
        sales,
        color=COLORS["teal"],
        linewidth=2.5,
        marker="o",
        markersize=5,
        markerfacecolor="white",
        markeredgewidth=1.8,
    )
    label_indices = set(range(0, len(sales), 3))
    label_indices.update({0, len(sales) - 1, int(sales.idxmax())})
    for index, (month, value) in enumerate(zip(months, sales)):
        if index not in label_indices:
            continue
        ax.annotate(
            format_compact_brl(float(value)),
            (month, value),
            xytext=(0, 9 if index % 2 == 0 else -16),
            textcoords="offset points",
            ha="center",
            fontsize=7,
            color=COLORS["navy"],
        )
    ax.set_xlabel("Purchase month", color=COLORS["text"], labelpad=10)
    ax.set_ylabel("Merchandise sales (BRL)", color=COLORS["text"])
    ax.yaxis.set_major_formatter(FuncFormatter(compact_currency_tick))
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b\n%Y"))
    ax.set_ylim(bottom=0, top=max(float(sales.max()) * 1.2, 1))
    return save_chart(fig, output_dir, "monthly_merchandise_sales.png")


def plot_top_categories(results_dir: Path, output_dir: Path) -> Path:
    data = read_result(
        results_dir,
        "03_top_product_categories.csv",
        {"category_name", "merchandise_sales"},
    )
    data = data.iloc[::-1]
    labels = data["category_name"].astype(str).str.replace("_", " ").str.title()
    sales = pd.to_numeric(data["merchandise_sales"], errors="raise")

    fig, ax = create_chart(
        "Top 10 product categories by sales",
        "Merchandise sales from delivered orders; shipping charges excluded.",
        figsize=(11, 7),
        left=0.30,
    )
    bars = ax.barh(
        labels,
        sales,
        color=[BAR_PALETTE[index % len(BAR_PALETTE)] for index in range(len(data))],
        height=0.68,
    )
    for bar, value in zip(bars, sales):
        ax.text(
            value,
            bar.get_y() + bar.get_height() / 2,
            f"  {format_brl(float(value))}",
            va="center",
            ha="left",
            fontsize=8,
            color=COLORS["text"],
        )
    ax.set_xlabel("Merchandise sales (BRL)", color=COLORS["text"], labelpad=8)
    ax.set_ylabel("")
    ax.xaxis.set_major_formatter(FuncFormatter(compact_currency_tick))
    ax.grid(axis="x", color=COLORS["light"], linewidth=0.8)
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, float(sales.max()) * 1.42)
    return save_chart(fig, output_dir, "top_10_product_categories.png")


def plot_top_states(results_dir: Path, output_dir: Path) -> Path:
    data = read_result(
        results_dir,
        "04_customer_sales_by_location.csv",
        {"location_level", "sales_rank", "state", "merchandise_sales"},
    )
    states = data.loc[data["location_level"] == "state"].head(10).iloc[::-1]
    if states.empty:
        raise ValueError("No state-level sales rows found in location results")
    sales = pd.to_numeric(states["merchandise_sales"], errors="raise")

    fig, ax = create_chart(
        "Top 10 customer states by sales",
        "Customer state; merchandise sales from delivered orders.",
        figsize=(10, 6.5),
        left=0.16,
    )
    bars = ax.barh(
        states["state"].astype(str),
        sales,
        color=COLORS["blue"],
        height=0.68,
    )
    for bar, value in zip(bars, sales):
        ax.text(
            value,
            bar.get_y() + bar.get_height() / 2,
            f"  {format_brl(float(value))}",
            va="center",
            ha="left",
            fontsize=8,
            color=COLORS["text"],
        )
    ax.set_xlabel("Merchandise sales (BRL)", color=COLORS["text"], labelpad=8)
    ax.set_ylabel("Customer state", color=COLORS["text"])
    ax.xaxis.set_major_formatter(FuncFormatter(compact_currency_tick))
    ax.grid(axis="x", color=COLORS["light"], linewidth=0.8)
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, float(sales.max()) * 1.42)
    return save_chart(fig, output_dir, "top_10_customer_states.png")


def plot_payment_methods(results_dir: Path, output_dir: Path) -> Path:
    data = read_result(
        results_dir,
        "05_payment_method_usage.csv",
        {"payment_method", "payment_rows", "payment_row_share_pct"},
    ).iloc[::-1]
    shares = pd.to_numeric(data["payment_row_share_pct"], errors="raise")
    counts = pd.to_numeric(data["payment_rows"], errors="raise")
    labels = (
        data["payment_method"]
        .astype(str)
        .str.replace("_", " ")
        .str.title()
    )

    fig, ax = create_chart(
        "Payment method distribution",
        "Share of payment records linked to delivered orders (not sales share).",
        figsize=(10, 5.5),
        left=0.22,
    )
    bars = ax.barh(
        labels,
        shares,
        color=[BAR_PALETTE[index % len(BAR_PALETTE)] for index in range(len(data))],
        height=0.62,
    )
    for bar, share, count in zip(bars, shares, counts):
        ax.text(
            share,
            bar.get_y() + bar.get_height() / 2,
            f"  {format_percentage(float(share))}  ({format_count(int(count))} records)",
            va="center",
            ha="left",
            fontsize=8,
            color=COLORS["text"],
        )
    ax.set_xlabel("Share of payment records", color=COLORS["text"], labelpad=8)
    ax.set_ylabel("")
    ax.xaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
    ax.grid(axis="x", color=COLORS["light"], linewidth=0.8)
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, float(shares.max()) * 1.5)
    return save_chart(fig, output_dir, "payment_method_distribution.png")


def plot_review_scores(results_dir: Path, output_dir: Path) -> Path:
    data = read_result(
        results_dir,
        "08_review_score_distribution.csv",
        {"review_score", "review_rows", "review_share_pct"},
    )
    scores = pd.to_numeric(data["review_score"], errors="raise").astype(int)
    shares = pd.to_numeric(data["review_share_pct"], errors="raise")
    counts = pd.to_numeric(data["review_rows"], errors="raise")

    fig, ax = create_chart(
        "Customer review score distribution",
        "Review records associated with delivered orders.",
        figsize=(9, 5.5),
        left=0.11,
    )
    bars = ax.bar(
        scores.astype(str),
        shares,
        color=[BAR_PALETTE[index % len(BAR_PALETTE)] for index in range(len(data))],
        width=0.62,
    )
    for bar, share, count in zip(bars, shares, counts):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            f"{format_percentage(float(share))}\n({format_count(int(count))})",
            ha="center",
            va="bottom",
            fontsize=8,
            color=COLORS["text"],
        )
    ax.set_xlabel("Review score (1 = lowest, 5 = highest)", color=COLORS["text"])
    ax.set_ylabel("Share of review records", color=COLORS["text"])
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
    ax.grid(axis="x", visible=False)
    ax.set_ylim(0, float(shares.max()) * 1.28)
    return save_chart(fig, output_dir, "review_score_distribution.png")


def plot_delivery_performance(results_dir: Path, output_dir: Path) -> Path:
    data = read_result(
        results_dir,
        "07_delivery_performance.csv",
        {
            "valid_delivery_records",
            "on_time_deliveries",
            "on_time_delivery_percentage",
            "late_deliveries",
            "late_delivery_percentage",
            "missing_actual_delivery_dates",
        },
    )
    if len(data) != 1:
        raise ValueError("Delivery performance result must contain exactly one row")
    row = data.iloc[0]
    percentages = [
        float(row["on_time_delivery_percentage"]),
        float(row["late_delivery_percentage"]),
    ]
    counts = [int(row["on_time_deliveries"]), int(row["late_deliveries"])]
    labels = ["On time", "Late"]

    fig, ax = create_chart(
        "On-time versus late delivery",
        (
            f"Valid delivered orders only; "
            f"{format_count(int(row['missing_actual_delivery_dates']))} "
            "orders without an actual delivery date are excluded."
        ),
        figsize=(9, 4.8),
        left=0.19,
    )
    bars = ax.barh(
        labels,
        percentages,
        color=[COLORS["teal"], COLORS["coral"]],
        height=0.58,
    )
    for bar, percentage, count in zip(bars, percentages, counts):
        ax.text(
            percentage,
            bar.get_y() + bar.get_height() / 2,
            f"  {format_percentage(percentage)}  ({format_count(count)} orders)",
            va="center",
            ha="left",
            fontsize=9,
            color=COLORS["text"],
        )
    ax.set_xlabel(
        f"Share of valid deliveries (n = {format_count(int(row['valid_delivery_records']))})",
        color=COLORS["text"],
        labelpad=8,
    )
    ax.set_ylabel("")
    ax.xaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
    ax.grid(axis="x", color=COLORS["light"], linewidth=0.8)
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, 111)
    return save_chart(fig, output_dir, "on_time_vs_late_delivery.png")


def plot_customer_types(results_dir: Path, output_dir: Path) -> Path:
    data = read_result(
        results_dir,
        "06_repeat_customer_rate.csv",
        {
            "unique_customers_with_delivered_orders",
            "one_time_customers",
            "one_time_customer_percentage",
            "repeat_customers",
            "repeat_customer_percentage",
        },
    )
    if len(data) != 1:
        raise ValueError("Repeat-customer result must contain exactly one row")
    row = data.iloc[0]
    percentages = [
        float(row["one_time_customer_percentage"]),
        float(row["repeat_customer_percentage"]),
    ]
    counts = [int(row["one_time_customers"]), int(row["repeat_customers"])]
    labels = ["One-time (1 delivered order)", "Repeat (2+ delivered orders)"]

    fig, ax = create_chart(
        "One-time versus repeat customers",
        "Customer identity uses customer_unique_id; one-time is not a first-ever acquisition cohort.",
        figsize=(10, 4.8),
        left=0.34,
    )
    bars = ax.barh(
        labels[::-1],
        percentages[::-1],
        color=[COLORS["coral"], COLORS["blue"]],
        height=0.58,
    )
    for bar, percentage, count in zip(
        bars, percentages[::-1], counts[::-1]
    ):
        ax.text(
            percentage,
            bar.get_y() + bar.get_height() / 2,
            f"  {format_percentage(percentage)}  ({format_count(count)} customers)",
            va="center",
            ha="left",
            fontsize=8,
            color=COLORS["text"],
        )
    ax.set_xlabel(
        (
            "Share of customers with delivered orders "
            f"(n = {format_count(int(row['unique_customers_with_delivered_orders']))})"
        ),
        color=COLORS["text"],
        labelpad=8,
    )
    ax.set_ylabel("")
    ax.xaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
    ax.grid(axis="x", color=COLORS["light"], linewidth=0.8)
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, 111)
    return save_chart(fig, output_dir, "one_time_vs_repeat_customers.png")


def main() -> int:
    project_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=project_dir / "results",
        help="directory containing SQL result CSV files (default: ./results)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=project_dir / "visualizations",
        help="PNG output directory (default: ./visualizations)",
    )
    args = parser.parse_args()
    if not args.results_dir.is_dir():
        parser.error(f"results directory does not exist: {args.results_dir}")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    try:
        chart_paths = [
            plot_monthly_sales(args.results_dir, args.output_dir),
            plot_top_categories(args.results_dir, args.output_dir),
            plot_top_states(args.results_dir, args.output_dir),
            plot_payment_methods(args.results_dir, args.output_dir),
            plot_review_scores(args.results_dir, args.output_dir),
            plot_delivery_performance(args.results_dir, args.output_dir),
            plot_customer_types(args.results_dir, args.output_dir),
        ]
    except (OSError, KeyError, TypeError, ValueError) as error:
        print(f"Visualization generation failed: {error}", file=sys.stderr)
        return 1

    report: dict[str, Any] = {
        "charts_created": len(chart_paths),
        "output_directory": str(args.output_dir.resolve()),
        "charts": [
            {
                "file": str(path.resolve()),
                "bytes": path.stat().st_size,
                "dpi": 300,
            }
            for path in chart_paths
        ],
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
