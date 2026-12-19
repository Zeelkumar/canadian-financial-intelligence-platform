
"""Validate processed financial data before database loading."""

import math

import pandas as pd

from src.etl.transform import (
    check_required_columns,
    validate_data,
)


def validate_load_inputs(df, report):
    """Validate dataset integrity and quality report consistency."""

    check_required_columns(df)

    if df.empty:
        raise ValueError("Financial dataset is empty")

    df = df.copy()

    df["date"] = pd.to_datetime(
        df["date"],
        format="%Y-%m-%d",
        errors="raise",
    )

    df["extracted_at"] = pd.to_datetime(
        df["extracted_at"],
        format="mixed",
        errors="raise",
        utc=True,
    )

    df["value"] = pd.to_numeric(
        df["value"],
        errors="raise",
    )

    validate_data(df)

    # Verify PostgreSQL NUMERIC(18, 8) capacity.
    if (df["value"].abs() >= 10_000_000_000).any():
        raise ValueError(
            "Financial value exceeds database numeric capacity"
        )

    if not isinstance(report, dict):
        raise ValueError("Invalid quality report")

    required_fields = {
        "total_raw_records",
        "total_clean_records",
        "records_removed",
        "record_retention_pct",
        "validation_status",
        "reconciliation_status",
        "historical_coverage",
        "date_range",
        "records_by_indicator",
    }

    missing = required_fields - set(report)

    if missing:
        raise ValueError(
            f"Quality report fields missing: {sorted(missing)}"
        )

    if report["validation_status"] != "PASSED":
        raise ValueError("Data validation did not pass")

    if report["reconciliation_status"] != "PASSED":
        raise ValueError("Quality reconciliation did not pass")

    if report["historical_coverage"]["status"] not in {
        "PASSED",
        "WARNING",
    }:
        raise ValueError("Historical coverage did not pass")

    raw = report["total_raw_records"]
    clean = report["total_clean_records"]
    removed = report["records_removed"]

    for count in [raw, clean, removed]:
        if type(count) is not int or count < 0:
            raise ValueError("Invalid quality report counts")

    if clean != len(df):
        raise ValueError(
            "Dataset row count does not match quality report"
        )

    if raw <= 0 or raw != clean + removed:
        raise ValueError("Quality report counts do not reconcile")

    expected_retention = round(clean / raw * 100, 2)

    if not math.isclose(
        float(report["record_retention_pct"]),
        expected_retention,
        rel_tol=0,
        abs_tol=0.000001,
    ):
        raise ValueError("Record retention does not reconcile")

    expected_range = {
        "start": df["date"].min().strftime("%Y-%m-%d"),
        "end": df["date"].max().strftime("%Y-%m-%d"),
    }

    if report["date_range"] != expected_range:
        raise ValueError("Dataset date range does not match report")

    expected_counts = {
        str(key): int(value)
        for key, value in df.groupby("indicator").size().items()
    }

    if report["records_by_indicator"] != expected_counts:
        raise ValueError(
            "Indicator counts do not match quality report"
        )

    return df
