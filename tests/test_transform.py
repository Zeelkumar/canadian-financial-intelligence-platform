
import pandas as pd
import pytest

from src.etl.transform import clean_data


def sample_data():
    return pd.DataFrame({
        "date": [
            "2025-01-02",
            "2025-01-03",
            "2025-01-03",
            "invalid-date",
            "2025-01-06",
            "2025-01-07",
        ],
        "series_id": ["FXUSDCAD"] * 6,
        "indicator": ["USD/CAD Exchange Rate"] * 6,
        "category": ["Currency Markets"] * 6,
        "value": [1.40, 1.42, 1.42, 1.43, None, -1.0],
        "unit": ["CAD per USD"] * 6,
        "source": ["Bank of Canada"] * 6,
        "extracted_at": [
            "2025-02-01T12:00:00Z"
        ] * 6,
    })


def test_clean_data():
    cleaned, report = clean_data(sample_data())

    assert len(cleaned) == 2
    assert report["total_raw_records"] == 6
    assert report["total_clean_records"] == 2


def test_invalid_dates():
    _, report = clean_data(sample_data())
    assert report["invalid_dates"] == 1


def test_missing_values():
    cleaned, report = clean_data(sample_data())

    assert cleaned["value"].isna().sum() == 0
    assert report["missing_or_invalid_values"] == 1


def test_duplicate_records():
    cleaned, report = clean_data(sample_data())

    assert not cleaned.duplicated(
        ["date", "series_id"]
    ).any()

    assert report["duplicate_records"] == 1


def test_invalid_exchange_rates():
    cleaned, report = clean_data(sample_data())

    assert (cleaned["value"] > 0).all()
    assert report["invalid_exchange_rates"] == 1


def test_conflicting_duplicates():
    df = sample_data()
    df.loc[2, "value"] = 1.50

    with pytest.raises(ValueError):
        clean_data(df)
