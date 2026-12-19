
from copy import deepcopy
from datetime import date, datetime, timezone
from unittest.mock import Mock

import pandas as pd
import pytest

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    MetaData,
    Numeric,
    String,
    Table,
)
from sqlalchemy.dialects import postgresql

from src.etl import load
from src.etl.load_validation import validate_load_inputs
from src.etl.transform import SERIES_METADATA


def sample_inputs():

    records = []

    for series_id, metadata in SERIES_METADATA.items():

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

    df = pd.DataFrame(records)

    report = {
        "total_raw_records": 5,
        "total_clean_records": 5,
        "records_removed": 0,
        "record_retention_pct": 100.0,
        "validation_status": "PASSED",
        "reconciliation_status": "PASSED",
        "historical_coverage": {
            "status": "PASSED",
        },
        "date_range": {
            "start": "2025-01-02",
            "end": "2025-01-02",
        },
        "records_by_indicator": {
            metadata["indicator"]: 1
            for metadata in SERIES_METADATA.values()
        },
    }

    return df, report


def observation_table():

    return Table(
        "fact_financial_observations",
        MetaData(),
        Column("series_id", String, primary_key=True),
        Column("date", Date, primary_key=True),
        Column("value", Numeric(18, 8)),
        Column("extracted_at", DateTime(timezone=True)),
        schema="financial",
    )


def sample_records(count=1):

    return [
        {
            "series_id": "FXUSDCAD",
            "date": (
                pd.Timestamp("2025-01-01")
                + pd.Timedelta(days=i)
            ).date(),
            "value": 1.40,
            "extracted_at": datetime(
                2025, 2, 1,
                tzinfo=timezone.utc,
            ),
        }
        for i in range(count)
    ]


def test_valid_load_inputs():

    df, report = sample_inputs()

    validated = validate_load_inputs(df, report)

    assert len(validated) == 5
    assert validated["extracted_at"].dt.tz is not None


def test_empty_load_dataset():

    df, report = sample_inputs()

    with pytest.raises(ValueError, match="empty"):
        validate_load_inputs(df.iloc[0:0], report)


def test_duplicate_fact_keys():

    df, report = sample_inputs()

    df = pd.concat(
        [df, df.iloc[[0]]],
        ignore_index=True,
    )

    with pytest.raises(ValueError, match="Duplicate"):
        validate_load_inputs(df, report)


def test_invalid_report_row_count():

    df, report = sample_inputs()

    report["total_clean_records"] = 4

    with pytest.raises(ValueError, match="row count"):
        validate_load_inputs(df, report)


def test_report_count_reconciliation():

    df, report = sample_inputs()

    report["total_raw_records"] = 10

    with pytest.raises(ValueError, match="do not reconcile"):
        validate_load_inputs(df, report)


def test_report_retention_mismatch():

    df, report = sample_inputs()

    report["record_retention_pct"] = 80.0

    with pytest.raises(ValueError, match="retention"):
        validate_load_inputs(df, report)


def test_failed_validation_status():

    df, report = sample_inputs()

    report["validation_status"] = "FAILED"

    with pytest.raises(ValueError, match="did not pass"):
        validate_load_inputs(df, report)


def test_failed_historical_coverage():

    df, report = sample_inputs()

    report["historical_coverage"]["status"] = "FAILED"

    with pytest.raises(ValueError, match="Historical coverage"):
        validate_load_inputs(df, report)


def test_coverage_warning_allows_load():

    df, report = sample_inputs()

    report["historical_coverage"]["status"] = "WARNING"

    validated = validate_load_inputs(df, report)

    assert len(validated) == 5


def test_date_range_mismatch():

    df, report = sample_inputs()

    report["date_range"]["start"] = "2024-01-01"

    with pytest.raises(ValueError, match="date range"):
        validate_load_inputs(df, report)


def test_indicator_count_mismatch():

    df, report = sample_inputs()

    report["records_by_indicator"] = {}

    with pytest.raises(ValueError, match="Indicator counts"):
        validate_load_inputs(df, report)


def test_database_numeric_capacity():

    df, report = sample_inputs()

    df.loc[0, "value"] = 10_000_000_000.0

    with pytest.raises(ValueError, match="numeric capacity"):
        validate_load_inputs(df, report)


def test_empty_upsert():

    connection = Mock()

    stats = load.bulk_upsert(
        connection,
        observation_table(),
        [],
        conflict_columns=["series_id", "date"],
    )

    connection.execute.assert_not_called()

    assert stats == {
        "attempted": 0,
        "affected": 0,
        "skipped": 0,
    }


def test_batch_upsert(monkeypatch):

    monkeypatch.setattr(load, "BATCH_SIZE", 2)

    connection = Mock()

    connection.execute.side_effect = [
        Mock(rowcount=2),
        Mock(rowcount=2),
        Mock(rowcount=1),
    ]

    stats = load.bulk_upsert(
        connection,
        observation_table(),
        sample_records(5),
        conflict_columns=["series_id", "date"],
    )

    assert connection.execute.call_count == 3

    assert stats == {
        "attempted": 5,
        "affected": 5,
        "skipped": 0,
    }


def test_timestamp_protection_sql():

    connection = Mock()
    connection.execute.return_value.rowcount = 1

    load.bulk_upsert(
        connection,
        observation_table(),
        sample_records(),
        conflict_columns=["series_id", "date"],
        update_columns=["value", "extracted_at"],
        protect_timestamp=True,
    )

    statement = connection.execute.call_args.args[0]

    sql = str(
        statement.compile(
            dialect=postgresql.dialect()
        )
    )

    assert "ON CONFLICT" in sql
    assert "DO UPDATE" in sql
    assert "excluded.extracted_at >" in sql
    assert "excluded.extracted_at >=" not in sql


def test_conflict_do_nothing_sql():

    connection = Mock()
    connection.execute.return_value.rowcount = 0

    stats = load.bulk_upsert(
        connection,
        observation_table(),
        sample_records(),
        conflict_columns=["series_id", "date"],
    )

    statement = connection.execute.call_args.args[0]

    sql = str(
        statement.compile(
            dialect=postgresql.dialect()
        )
    )

    assert "DO NOTHING" in sql
    assert stats["skipped"] == 1


def test_unknown_rowcount():

    connection = Mock()
    connection.execute.return_value.rowcount = -1

    stats = load.bulk_upsert(
        connection,
        observation_table(),
        sample_records(),
        conflict_columns=["series_id", "date"],
    )

    assert stats["affected"] is None
    assert stats["skipped"] is None


def test_database_execution_failure():

    connection = Mock()

    connection.execute.side_effect = RuntimeError(
        "Database execution failed"
    )

    with pytest.raises(
        RuntimeError,
        match="Database execution failed",
    ):

        load.bulk_upsert(
            connection,
            observation_table(),
            sample_records(),
            conflict_columns=["series_id", "date"],
        )


def test_validation_does_not_modify_inputs():

    df, report = sample_inputs()

    original_df = df.copy(deep=True)
    original_report = deepcopy(report)

    validate_load_inputs(df, report)

    pd.testing.assert_frame_equal(df, original_df)

    assert report == original_report
