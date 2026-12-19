
import json

import numpy as np
import pandas as pd
import pytest

from src.etl import transform


def valid_dataset():
    records = []

    for series_id, metadata in transform.SERIES_METADATA.items():

        records.append({
            "date": "2025-01-02",
            "series_id": series_id,
            "indicator": metadata["indicator"],
            "category": metadata["category"],
            "value": 1.5,
            "unit": metadata["unit"],
            "source": "Bank of Canada",
            "extracted_at": "2025-01-03T12:00:00Z",
        })

    return pd.DataFrame(records)


def test_valid_complete_dataset():
    cleaned, report = transform.clean_data(valid_dataset())

    transform.validate_data(cleaned)

    assert len(cleaned) == 5
    assert report["record_retention_pct"] == 100.0
    assert report["reconciliation_status"] == "PASSED"


def test_empty_input():
    df = valid_dataset().iloc[0:0]

    with pytest.raises(ValueError, match="Raw dataset is empty"):
        transform.clean_data(df)


def test_missing_required_column():
    df = valid_dataset().drop(columns=["value"])

    with pytest.raises(ValueError, match="Required columns"):
        transform.clean_data(df)


@pytest.mark.parametrize(
    "timestamp",
    [None, "invalid-timestamp"],
)
def test_invalid_extraction_timestamp(timestamp):
    df = valid_dataset()
    df.loc[0, "extracted_at"] = timestamp

    with pytest.raises(ValueError, match="Invalid extraction"):
        transform.clean_data(df)


@pytest.mark.parametrize(
    "value",
    [np.inf, -np.inf, np.nan],
)
def test_invalid_numeric_values(value):
    df = valid_dataset()
    df.loc[0, "value"] = value

    cleaned, report = transform.clean_data(df)

    assert len(cleaned) == 4
    assert report["missing_or_invalid_values"] == 1
    assert report["records_removed"] == 1


def test_unknown_indicator():
    df = valid_dataset()
    df.loc[0, "series_id"] = "UNKNOWN"

    with pytest.raises(ValueError, match="Unknown financial"):
        transform.clean_data(df)


def test_metadata_mismatch():
    df = valid_dataset()
    df.loc[0, "unit"] = "Incorrect unit"

    with pytest.raises(ValueError, match="Metadata mismatch"):
        transform.clean_data(df)


def test_null_metadata():
    df = valid_dataset()
    df.loc[0, "category"] = None

    with pytest.raises(ValueError, match="metadata contains nulls"):
        transform.clean_data(df)


def test_invalid_source():
    df = valid_dataset()
    df.loc[0, "source"] = "Unknown source"

    with pytest.raises(ValueError, match="Unexpected financial"):
        transform.clean_data(df)


def test_latest_identical_duplicate_retained():
    df = valid_dataset()

    duplicate = df.iloc[[0]].copy()

    duplicate["extracted_at"] = (
        "2025-01-04T15:30:00Z"
    )

    combined = pd.concat(
        [duplicate, df],
        ignore_index=True,
    )

    cleaned, report = transform.clean_data(combined)

    row = cleaned.loc[
        cleaned["series_id"] == df.iloc[0]["series_id"]
    ].iloc[0]

    assert row["extracted_at"] == pd.Timestamp(
        "2025-01-04T15:30:00Z"
    )

    assert report["duplicate_records"] == 1
    assert len(cleaned) == 5


def test_missing_indicator():
    df = valid_dataset().iloc[1:]

    cleaned, _ = transform.clean_data(df)

    with pytest.raises(ValueError, match="indicators are missing"):
        transform.validate_data(cleaned)


def test_future_observation():
    df = valid_dataset()

    future = (
        pd.Timestamp.now(tz="UTC")
        + pd.Timedelta(days=2)
    )

    df.loc[0, "date"] = future.strftime("%Y-%m-%d")

    cleaned, _ = transform.clean_data(df)

    with pytest.raises(ValueError, match="Future observation"):
        transform.validate_data(cleaned)


def test_negative_interest_rate_is_not_removed():
    df = valid_dataset()

    df.loc[
        df["series_id"] == "V39079",
        "value",
    ] = -0.25

    cleaned, report = transform.clean_data(df)

    assert len(cleaned) == 5
    assert report["invalid_exchange_rates"] == 0


def test_quality_reconciliation():
    df = valid_dataset()

    df.loc[0, "date"] = "invalid-date"
    df.loc[1, "value"] = np.nan
    df.loc[2, "value"] = -1.0

    duplicate = df.iloc[[3]].copy()

    combined = pd.concat(
        [df, duplicate],
        ignore_index=True,
    )

    cleaned, report = transform.clean_data(combined)

    assert len(cleaned) == 2
    assert report["total_raw_records"] == 6
    assert report["records_removed"] == 4
    assert report["invalid_dates"] == 1
    assert report["missing_or_invalid_values"] == 1
    assert report["invalid_exchange_rates"] == 1
    assert report["duplicate_records"] == 1
    assert report["reconciliation_status"] == "PASSED"


def test_input_dataframe_not_modified():
    df = valid_dataset()
    original = df.copy(deep=True)

    transform.clean_data(df)

    pd.testing.assert_frame_equal(df, original)


def test_processed_output_preserves_timestamp(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        transform,
        "PROCESSED_DIR",
        tmp_path,
    )

    cleaned, report = transform.clean_data(valid_dataset())

    transform.save_processed_outputs(cleaned, report)

    output = pd.read_csv(
        tmp_path / "financial_data.csv"
    )

    saved_report = json.loads(
        (tmp_path / "data_quality_report.json").read_text()
    )

    assert len(output) == 5
    assert output["date"].iloc[0] == "2025-01-02"

    assert pd.Timestamp(
        output["extracted_at"].iloc[0]
    ) == pd.Timestamp("2025-01-03T12:00:00Z")

    assert saved_report["total_clean_records"] == 5
    assert not list(tmp_path.glob("*.tmp"))


def test_failed_output_preparation_preserves_files(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        transform,
        "PROCESSED_DIR",
        tmp_path,
    )

    csv_path = tmp_path / "financial_data.csv"
    report_path = tmp_path / "data_quality_report.json"

    csv_path.write_text("existing csv")
    report_path.write_text('{"existing": true}')

    cleaned, _ = transform.clean_data(valid_dataset())

    with pytest.raises(ValueError):
        transform.save_processed_outputs(
            cleaned,
            {"invalid": float("nan")},
        )

    assert csv_path.read_text() == "existing csv"

    assert json.loads(
        report_path.read_text()
    ) == {"existing": True}

    assert not list(tmp_path.glob("*.tmp"))
