
import json
import logging
from pathlib import Path
from datetime import datetime, timezone
from tempfile import NamedTemporaryFile

import numpy as np
import pandas as pd
from src.etl.quality import assess_coverage, enforce_coverage

# Project paths
ROOT_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT_DIR / "data" / "raw"
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
LOG_DIR = ROOT_DIR / "logs"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)


# Financial indicator metadata
SERIES_METADATA = {
    "FXUSDCAD": {
        "indicator": "USD/CAD Exchange Rate",
        "category": "Currency Markets",
        "unit": "CAD per USD",
    },
    "FXEURCAD": {
        "indicator": "EUR/CAD Exchange Rate",
        "category": "Currency Markets",
        "unit": "CAD per EUR",
    },
    "FXGBPCAD": {
        "indicator": "GBP/CAD Exchange Rate",
        "category": "Currency Markets",
        "unit": "CAD per GBP",
    },
    "V39079": {
        "indicator": "Policy Interest Rate",
        "category": "Monetary Policy",
        "unit": "Percent",
    },
    "BD.CDN.10YR.DQ.YLD": {
        "indicator": "10-Year Government Bond Yield",
        "category": "Fixed Income",
        "unit": "Percent",
    },
}


REQUIRED_COLUMNS = [
    "date",
    "series_id",
    "indicator",
    "category",
    "value",
    "unit",
    "source",
    "extracted_at",
]


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "etl.log"),
        logging.StreamHandler(),
    ],
)

logger = logging.getLogger(__name__)


def check_required_columns(df):
    """Ensure the dataset contains all required fields."""

    missing = set(REQUIRED_COLUMNS) - set(df.columns)

    if missing:
        raise ValueError(
            f"Required columns are missing: {sorted(missing)}"
        )


def transform_series(series_id):
    """Convert a raw JSON series into structured records."""

    if series_id not in SERIES_METADATA:
        raise ValueError(f"Unknown series: {series_id}")

    file_path = RAW_DIR / f"{series_id}.json"

    if not file_path.exists():
        raise FileNotFoundError(
            f"Missing raw file: {file_path.name}"
        )

    with file_path.open("r", encoding="utf-8") as file:
        payload = json.load(file)

    if not isinstance(payload, dict):
        raise ValueError(f"Invalid raw payload: {series_id}")

    observations = payload.get("observations", [])
    metadata = SERIES_METADATA[series_id]
    extraction = payload.get("extraction_metadata", {})

    if not isinstance(observations, list) or not observations:
        raise ValueError(f"No records found for {series_id}")

    if not isinstance(extraction, dict):
        raise ValueError(
            f"Invalid extraction metadata: {series_id}"
        )

    if extraction.get("series_id") != series_id:
        raise ValueError(
            f"Extraction series mismatch: {series_id}"
        )

    if extraction.get("record_count") != len(observations):
        raise ValueError(
            f"Raw record count mismatch: {series_id}"
        )

    if extraction.get("source") != "Bank of Canada":
        raise ValueError(
            f"Invalid data source: {series_id}"
        )

    extracted_at = pd.to_datetime(
        extraction.get("extracted_at"),
        errors="coerce",
        utc=True,
    )

    if pd.isna(extracted_at):
        raise ValueError(
            f"Invalid extraction timestamp: {series_id}"
        )

    records = []

    for observation in observations:

        if not isinstance(observation, dict):
            raise ValueError(
                f"Invalid observation: {series_id}"
            )

        series_value = observation.get(series_id) or {}

        if not isinstance(series_value, dict):
            raise ValueError(
                f"Invalid series value: {series_id}"
            )

        records.append({
            "date": observation.get("d"),
            "series_id": series_id,
            "indicator": metadata["indicator"],
            "category": metadata["category"],
            "value": series_value.get("v"),
            "unit": metadata["unit"],
            "source": "Bank of Canada",
            "extracted_at": extracted_at,
        })

    df = pd.DataFrame(records)

    logger.info(
        "Parsed %s records for %s",
        len(df),
        series_id,
    )

    return df


def validate_metadata(df):
    """Check financial metadata against configured indicators."""

    metadata_columns = [
        "series_id",
        "indicator",
        "category",
        "unit",
        "source",
    ]

    if df[metadata_columns].isna().any().any():
        raise ValueError("Required metadata contains nulls")

    unknown = set(df["series_id"]) - set(SERIES_METADATA)

    if unknown:
        raise ValueError(
            f"Unknown financial indicators: {sorted(unknown)}"
        )

    for series_id, group in df.groupby("series_id"):

        expected = SERIES_METADATA[series_id]

        for column in ["indicator", "category", "unit"]:

            if not group[column].eq(expected[column]).all():
                raise ValueError(
                    f"Metadata mismatch: {series_id}, {column}"
                )

    if not df["source"].eq("Bank of Canada").all():
        raise ValueError("Unexpected financial data source")


def clean_data(df):
    """Clean observations and reconcile quality metrics."""

    check_required_columns(df)

    if df.empty:
        raise ValueError("Raw dataset is empty")

    df = df.copy()

    report = {
        "total_raw_records": int(len(df))
    }

    validate_metadata(df)

    # Standardize data types
    df["date"] = pd.to_datetime(
        df["date"],
        format="%Y-%m-%d",
        errors="coerce",
    ).dt.normalize()

    df["value"] = pd.to_numeric(
        df["value"],
        errors="coerce",
    )

    df["value"] = df["value"].replace(
        [np.inf, -np.inf],
        np.nan,
    )

    df["extracted_at"] = pd.to_datetime(
        df["extracted_at"],
        format="mixed",
        errors="coerce",
        utc=True,
    )

    # Reject invalid extraction metadata
    if df["extracted_at"].isna().any():
        raise ValueError(
            "Invalid extraction timestamps detected"
        )

    # Remove invalid dates
    report["invalid_dates"] = int(
        df["date"].isna().sum()
    )

    df = df.dropna(subset=["date"]).copy()

    # Remove missing or invalid numeric values
    report["missing_or_invalid_values"] = int(
        df["value"].isna().sum()
    )

    df = df.dropna(subset=["value"]).copy()

    # Remove impossible exchange rate values
    invalid_fx = (
        (df["category"] == "Currency Markets")
        & (df["value"] <= 0)
    )

    report["invalid_exchange_rates"] = int(
        invalid_fx.sum()
    )

    df = df.loc[~invalid_fx].copy()

    # Reject conflicting duplicate observations
    conflicting = (
        df.groupby(["date", "series_id"])["value"]
        .nunique()
        .gt(1)
    )

    if conflicting.any():
        raise ValueError(
            "Conflicting values found for duplicate observations"
        )

    # Retain the most recent extraction for identical values
    report["duplicate_records"] = int(
        df.duplicated(["date", "series_id"]).sum()
    )

    df = df.sort_values(
        "extracted_at",
        kind="stable",
    )

    df = df.drop_duplicates(
        subset=["date", "series_id"],
        keep="last",
    ).copy()

    df = df.sort_values(
        ["series_id", "date"]
    ).reset_index(drop=True)

    # Final quality metrics
    report["total_clean_records"] = int(len(df))

    report["records_removed"] = (
        report["total_raw_records"]
        - report["total_clean_records"]
    )

    report["record_retention_pct"] = round(
        len(df) / report["total_raw_records"] * 100,
        2,
    )

    # Reconcile all rejected records
    rejected_records = sum([
        report["invalid_dates"],
        report["missing_or_invalid_values"],
        report["invalid_exchange_rates"],
        report["duplicate_records"],
    ])

    if rejected_records != report["records_removed"]:
        raise ValueError(
            "Data quality reconciliation failed"
        )

    report["reconciliation_status"] = "PASSED"

    return df, report


def validate_data(df):
    """Validate the final dataset before saving."""

    check_required_columns(df)

    if df.empty:
        raise ValueError("Clean dataset is empty")

    if df[REQUIRED_COLUMNS].isna().any().any():
        raise ValueError("Required fields contain nulls")

    validate_metadata(df)

    if df.duplicated(["date", "series_id"]).any():
        raise ValueError("Duplicate observations remain")

    if set(df["series_id"]) != set(SERIES_METADATA):
        raise ValueError("One or more indicators are missing")

    if not np.isfinite(df["value"]).all():
        raise ValueError("Non-finite financial values detected")

    invalid_fx = (
        (df["category"] == "Currency Markets")
        & (df["value"] <= 0)
    )

    if invalid_fx.any():
        raise ValueError("Invalid exchange rates remain")

    today = pd.Timestamp.now(tz="UTC").normalize()
    today = today.tz_localize(None)

    if (df["date"] > today).any():
        raise ValueError("Future observation dates detected")

    logger.info("All validation checks passed")


def save_processed_outputs(df, report):
    """Prepare and safely replace processed output files."""

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    output_path = PROCESSED_DIR / "financial_data.csv"
    report_path = PROCESSED_DIR / "data_quality_report.json"

    csv_temp = None
    report_temp = None

    try:
        output_df = df.copy()

        output_df["date"] = (
            output_df["date"].dt.strftime("%Y-%m-%d")
        )

        output_df["extracted_at"] = (
            output_df["extracted_at"]
            .map(lambda value: value.isoformat())
        )

        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=PROCESSED_DIR,
            suffix=".tmp",
            delete=False,
        ) as file:

            csv_temp = Path(file.name)

            output_df.to_csv(file, index=False)

        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=PROCESSED_DIR,
            suffix=".tmp",
            delete=False,
        ) as file:

            report_temp = Path(file.name)

            json.dump(
                report,
                file,
                indent=4,
                allow_nan=False,
            )

        csv_temp.replace(output_path)
        report_temp.replace(report_path)

    finally:
        for temp_path in [csv_temp, report_temp]:

            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    logger.info("Dataset saved to %s", output_path)
    logger.info("Quality report saved to %s", report_path)


def run_transformation():
    """Execute the complete transformation pipeline."""

    logger.info("Starting data transformation")

    datasets = [
        transform_series(series_id)
        for series_id in SERIES_METADATA
    ]

    combined_df = pd.concat(
        datasets,
        ignore_index=True,
    )

    clean_df, quality_report = clean_data(combined_df)

    validate_data(clean_df)
        # Validate historical coverage and data freshness
    coverage_report = assess_coverage(clean_df)

    enforce_coverage(coverage_report)

    quality_report["historical_coverage"] = coverage_report

    quality_report["generated_at"] = (
        datetime.now(timezone.utc).isoformat()
    )

    quality_report["validation_status"] = "PASSED"

    quality_report["date_range"] = {
        "start": clean_df["date"].min().strftime("%Y-%m-%d"),
        "end": clean_df["date"].max().strftime("%Y-%m-%d"),
    }

    quality_report["records_by_indicator"] = {
        str(key): int(value)
        for key, value in (
            clean_df.groupby("indicator").size().items()
        )
    }

    save_processed_outputs(
        clean_df,
        quality_report,
    )

    logger.info(
        "Raw records: %s",
        quality_report["total_raw_records"],
    )

    logger.info(
        "Clean records: %s",
        quality_report["total_clean_records"],
    )

    logger.info(
        "Record retention: %s%%",
        quality_report["record_retention_pct"],
    )

    logger.info("Transformation completed successfully")


if __name__ == "__main__":
    run_transformation()
