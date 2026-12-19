
import pandas as pd
import pytest

from src.etl.quality import (
    MIN_COVERAGE,
    assess_coverage,
    enforce_coverage,
)


START = "2025-01-01"
END = "2025-12-31"


def sample_dataset():
    records = []

    for series_id in MIN_COVERAGE:

        for date in pd.bdate_range(START, END):

            records.append({
                "date": date,
                "series_id": series_id,
                "indicator": series_id,
            })

    return pd.DataFrame(records)


def assess(df, as_of=END):
    return assess_coverage(
        df,
        as_of=as_of,
        expected_start=START,
    )


def test_complete_historical_coverage():
    report = assess(sample_dataset())

    assert report["status"] == "PASSED"
    assert len(report["indicators"]) == 5

    for indicator in report["indicators"].values():
        assert indicator["weekday_coverage_pct"] == 100.0

    enforce_coverage(report)


def test_empty_dataset():
    df = sample_dataset().iloc[0:0]

    with pytest.raises(ValueError, match="empty dataset"):
        assess(df)


def test_missing_indicator():
    df = sample_dataset()

    df = df.loc[df["series_id"] != "FXUSDCAD"]

    report = assess(df)

    assert report["status"] == "FAILED"

    with pytest.raises(ValueError):
        enforce_coverage(report)


def test_low_weekday_coverage():
    df = sample_dataset()

    remove = (
        (df["series_id"] == "FXUSDCAD")
        & (df["date"].dt.day_of_week == 2)
    )

    report = assess(df.loc[~remove])

    assert report["status"] == "FAILED"

    assert (
        report["indicators"]["FXUSDCAD"]
        ["weekday_coverage_pct"] < 94.0
    )


def test_historical_start_delay():
    df = sample_dataset()

    df = df.loc[
        df["date"] >= pd.Timestamp("2025-02-01")
    ]

    report = assess(df)

    assert report["status"] == "FAILED"

    assert any(
        "start date" in failure
        for failure in report["failures"]
    )


def test_large_observation_gap():
    df = sample_dataset()

    remove = df["date"].between(
        "2025-06-01",
        "2025-06-20",
    )

    report = assess(df.loc[~remove])

    assert report["status"] == "FAILED"

    assert any(
        "gap exceeds" in failure
        for failure in report["failures"]
    )


def test_freshness_warning():
    report = assess(
        sample_dataset(),
        as_of="2026-01-06",
    )

    assert report["status"] == "WARNING"
    assert len(report["warnings"]) == 5

    enforce_coverage(report)


def test_stale_data_failure():
    report = assess(
        sample_dataset(),
        as_of="2026-01-15",
    )

    assert report["status"] == "FAILED"

    with pytest.raises(
        ValueError,
        match="Historical coverage validation failed",
    ):
        enforce_coverage(report)


def test_future_observation():
    report = assess(
        sample_dataset(),
        as_of="2025-12-30",
    )

    assert report["status"] == "FAILED"

    assert any(
        "Future observation" in failure
        for failure in report["failures"]
    )


def test_missing_weekday_is_not_automatic_failure():
    df = sample_dataset()

    df = df.loc[
        df["date"] != pd.Timestamp("2025-07-01")
    ]

    report = assess(df)

    assert report["status"] == "PASSED"

    assert (
        report["indicators"]["FXUSDCAD"]
        ["missing_weekdays"] == 1
    )


def test_weekend_observation_warning():
    df = sample_dataset()

    extra = pd.DataFrame([{
        "date": pd.Timestamp("2025-01-04"),
        "series_id": "FXUSDCAD",
        "indicator": "FXUSDCAD",
    }])

    df = pd.concat(
        [df, extra],
        ignore_index=True,
    )

    report = assess(df)

    assert report["status"] == "WARNING"

    assert (
        report["indicators"]["FXUSDCAD"]
        ["weekend_observations"] == 1
    )


def test_duplicate_dates_not_counted_twice():
    df = sample_dataset()

    duplicated = pd.concat(
        [df, df.iloc[[0]]],
        ignore_index=True,
    )

    original = assess(df)
    report = assess(duplicated)

    assert report["indicators"] == original["indicators"]
