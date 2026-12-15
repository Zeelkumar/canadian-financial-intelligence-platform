
import json
import logging
from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd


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


# Logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "etl.log"),
        logging.StreamHandler(),
    ],
)

logger = logging.getLogger(__name__)


def transform_series(series_id):
    """Convert a raw JSON series into structured records."""

    file_path = RAW_DIR / f"{series_id}.json"

    if not file_path.exists():
        raise FileNotFoundError(
            f"Missing raw file: {file_path.name}"
        )

    with file_path.open("r", encoding="utf-8") as file:
        payload = json.load(file)

    observations = payload.get("observations", [])
    metadata = SERIES_METADATA[series_id]
    extraction = payload.get("extraction_metadata", {})

    records = []

    for observation in observations:

        series_value = observation.get(series_id) or {}

        records.append({
            "date": observation.get("d"),
            "series_id": series_id,
            "indicator": metadata["indicator"],
            "category": metadata["category"],
            "value": series_value.get("v"),
            "unit": metadata["unit"],
            "source": "Bank of Canada",
            "extracted_at": extraction.get("extracted_at"),
        })

    if not records:
        raise ValueError(
            f"No records found for {series_id}"
        )

    df = pd.DataFrame(records)

    logger.info(
        "Parsed %s records for %s",
        len(df),
        series_id,
    )

    return df


def clean_data(df):
    """Clean data and capture quality metrics."""

    report = {
        "total_raw_records": int(len(df))
    }

    # Standardize data types
    df["date"] = pd.to_datetime(
        df["date"],
        errors="coerce",
    )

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
        errors="coerce",
        utc=True,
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

    # Identify conflicting duplicate observations
    conflicting = (
        df.groupby(["date", "series_id"])["value"]
        .nunique()
        .gt(1)
    )

    if conflicting.any():
        raise ValueError(
            "Conflicting values found for duplicate observations"
        )

    # Remove identical observation duplicates
    report["duplicate_records"] = int(
        df.duplicated(
            subset=["date", "series_id"]
        ).sum()
    )

    df = df.drop_duplicates(
        subset=["date", "series_id"]
    ).copy()

    # Sort records
    df = df.sort_values(
        ["series_id", "date"]
    ).reset_index(drop=True)

    # Generate final quality metrics
    report["total_clean_records"] = int(len(df))

    report["records_removed"] = (
        report["total_raw_records"]
        - report["total_clean_records"]
    )

    report["record_retention_pct"] = round(
        len(df) / report["total_raw_records"] * 100,
        2,
    )

    return df, report


def validate_data(df):
    """Validate the final dataset before saving."""

    if df.empty:
        raise ValueError("Clean dataset is empty")

    required_columns = {
        "date",
        "series_id",
        "indicator",
        "category",
        "value",
        "unit",
        "source",
        "extracted_at",
    }

    if not required_columns.issubset(df.columns):
        raise ValueError("Required columns are missing")

    if df[["date", "series_id", "value"]].isna().any().any():
        raise ValueError("Required fields contain nulls")

    if df.duplicated(["date", "series_id"]).any():
        raise ValueError("Duplicate observations remain")

    if set(df["series_id"]) != set(SERIES_METADATA):
        raise ValueError("One or more indicators are missing")

    if (df["date"] > pd.Timestamp.today().normalize()).any():
        raise ValueError("Future observation dates detected")

    logger.info("All validation checks passed")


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

    # Add metadata to the quality report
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

    # Save clean dataset
    output_path = PROCESSED_DIR / "financial_data.csv"

    clean_df.to_csv(
        output_path,
        index=False,
        date_format="%Y-%m-%d",
    )

    # Preserve full extraction timestamps
    clean_df["date"] = clean_df["date"].dt.strftime("%Y-%m-%d")
    clean_df.to_csv(output_path, index=False)

    # Save quality report
    report_path = (
        PROCESSED_DIR / "data_quality_report.json"
    )

    with report_path.open("w", encoding="utf-8") as file:
        json.dump(quality_report, file, indent=4)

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

    logger.info("Dataset saved to %s", output_path)
    logger.info("Quality report saved to %s", report_path)
    logger.info("Transformation completed successfully")


if __name__ == "__main__":
    run_transformation()
