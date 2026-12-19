import math
import os
from datetime import date, timedelta
from statistics import stdev

import pytest
from sqlalchemy import create_engine, text


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_SQL_INTEGRATION") != "1",
    reason="Local PostgreSQL integration tests are opt-in",
)


@pytest.fixture(scope="module")
def engine():
    # Deliberately isolated from production credentials.
    engine = create_engine(
        "postgresql+psycopg2://financial_test:"
        "local_test_only@127.0.0.1:5433/financial_test"
    )

    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def db(engine):
    with engine.connect() as connection:
        transaction = connection.begin()

        try:
            database = connection.execute(
                text("SELECT current_database()")
            ).scalar_one()

            assert database == "financial_test"

            connection.execute(text("""
                TRUNCATE TABLE
                    financial.fact_financial_observations,
                    financial.dim_indicator,
                    financial.dim_date
            """))

            yield connection

        finally:
            transaction.rollback()


def seed(db, series_id, observations, currency=True):
    category = (
        "Currency Markets" if currency
        else "Monetary Policy"
    )

    unit = "CAD per USD" if currency else "Percent"

    db.execute(
        text("""
            INSERT INTO financial.dim_indicator
                (series_id, indicator_name,
                 category, unit, source)
            VALUES
                (:series, :series, :category,
                 :unit, 'Bank of Canada')
            ON CONFLICT (series_id) DO NOTHING
        """),
        {
            "series": series_id,
            "category": category,
            "unit": unit,
        },
    )

    for day, value in observations:
        db.execute(
            text("""
                INSERT INTO financial.dim_date
                    (date, year, quarter, month,
                     day_of_week)
                VALUES
                    (:date, :year, :quarter,
                     :month, :weekday)
                ON CONFLICT (date) DO NOTHING
            """),
            {
                "date": day,
                "year": day.year,
                "quarter": (day.month - 1) // 3 + 1,
                "month": day.month,
                "weekday": day.isoweekday(),
            },
        )

        db.execute(
            text("""
                INSERT INTO
                    financial.fact_financial_observations
                    (series_id, date, value, extracted_at)
                VALUES
                    (:series, :date, :value, NOW())
            """),
            {
                "series": series_id,
                "date": day,
                "value": value,
            },
        )


def rows(db, view, series_id):
    allowed = {
        "vw_financial_overview",
        "vw_latest_indicators",
        "vw_daily_changes",
        "vw_rolling_averages",
        "vw_monthly_summary",
        "vw_currency_volatility",
        "vw_annual_comparison",
    }

    assert view in allowed

    order = {
        "vw_monthly_summary": "month_start",
        "vw_annual_comparison": "year",
    }.get(view, "date")

    return db.execute(
        text(f"""
            SELECT *
            FROM financial.{view}
            WHERE series_id = :series
            ORDER BY {order}
        """),
        {"series": series_id},
    ).mappings().all()


def sequence(count, start=date(2020, 1, 1)):
    return [
        (start + timedelta(days=i), i + 1)
        for i in range(count)
    ]


# 1. Overview and latest observations

def test_overview_join(db):
    seed(db, "FXUSDCAD", sequence(3))

    result = rows(
        db, "vw_financial_overview", "FXUSDCAD"
    )

    assert len(result) == 3
    assert result[0]["source"] == "Bank of Canada"
    assert result[0]["year"] == 2020


def test_latest_observation(db):
    seed(db, "FXUSDCAD", sequence(3))

    result = rows(
        db, "vw_latest_indicators", "FXUSDCAD"
    )

    assert len(result) == 1
    assert result[0]["value"] == 3


# 2. Financial changes

def test_first_observation_has_no_change(db):
    seed(db, "FXUSDCAD", sequence(1))

    result = rows(
        db, "vw_daily_changes", "FXUSDCAD"
    )[0]

    assert result["previous_value"] is None
    assert result["absolute_change"] is None
    assert result["percentage_change"] is None


def test_percentage_change(db):
    seed(db, "FXUSDCAD", [
        (date(2020, 1, 1), 1.25),
        (date(2020, 1, 2), 1.50),
    ])

    result = rows(
        db, "vw_daily_changes", "FXUSDCAD"
    )[-1]

    assert float(result["percentage_change"]) == 20.0


def test_zero_previous_value(db):
    seed(db, "V39079", [
        (date(2020, 1, 1), 0),
        (date(2020, 1, 2), 0.25),
    ], currency=False)

    result = rows(
        db, "vw_daily_changes", "V39079"
    )[-1]

    assert result["percentage_change"] is None


def test_basis_points(db):
    seed(db, "V39079", [
        (date(2020, 1, 1), 4.00),
        (date(2020, 1, 2), 4.25),
    ], currency=False)

    result = rows(
        db, "vw_daily_changes", "V39079"
    )[-1]

    assert float(result["change_basis_points"]) == 25.0


def test_currency_direction(db):
    seed(db, "FXUSDCAD", [
        (date(2020, 1, 1), 1.35),
        (date(2020, 1, 2), 1.40),
        (date(2020, 1, 3), 1.30),
        (date(2020, 1, 4), 1.30),
    ])

    result = rows(
        db, "vw_daily_changes", "FXUSDCAD"
    )

    assert result[1]["cad_direction"] == "CAD weakened"
    assert result[2]["cad_direction"] == "CAD strengthened"
    assert result[3]["cad_direction"] == "Unchanged"


def test_observation_gap(db):
    seed(db, "FXUSDCAD", [
        (date(2020, 1, 3), 1.35),
        (date(2020, 1, 6), 1.40),
    ])

    result = rows(
        db, "vw_daily_changes", "FXUSDCAD"
    )[-1]

    assert result["observation_gap_days"] == 3


# 3. Moving averages

@pytest.mark.parametrize(
    "count,column,expected",
    [
        (29, "moving_avg_30", None),
        (30, "moving_avg_30", 15.5),
        (89, "moving_avg_90", None),
        (90, "moving_avg_90", 45.5),
        (91, "moving_avg_90", 46.5),
    ],
)
def test_moving_average_windows(
    db, count, column, expected
):
    seed(db, "FXUSDCAD", sequence(count))

    result = rows(
        db, "vw_rolling_averages", "FXUSDCAD"
    )[-1][column]

    if expected is None:
        assert result is None
    else:
        assert float(result) == pytest.approx(expected)


def test_series_are_calculated_independently(db):
    seed(db, "FXUSDCAD", sequence(30))
    seed(db, "FXEURCAD", sequence(10))

    usd = rows(
        db, "vw_rolling_averages", "FXUSDCAD"
    )[-1]

    eur = rows(
        db, "vw_rolling_averages", "FXEURCAD"
    )[-1]

    assert usd["window_count_30"] == 30
    assert eur["window_count_30"] == 10
    assert eur["moving_avg_30"] is None


# 4. Monthly financial summaries

def test_monthly_summary(db):
    seed(db, "FXUSDCAD", [
        (date(2020, 1, 1), 1),
        (date(2020, 1, 2), 2),
        (date(2020, 1, 3), 3),
    ])

    result = rows(
        db, "vw_monthly_summary", "FXUSDCAD"
    )[0]

    assert result["observation_count"] == 3
    assert float(result["average_value"]) == 2.0
    assert float(result["minimum_value"]) == 1.0
    assert float(result["maximum_value"]) == 3.0
    assert float(result["standard_deviation"]) == 1.0
    assert result["month_status"] == "Historical month"
    assert result["first_observation_date"] == date(2020, 1, 1)
    assert result["last_observation_date"] == date(2020, 1, 3)


def test_current_month_status(db):
    today = db.execute(
        text("SELECT CURRENT_DATE")
    ).scalar_one()

    seed(db, "FXUSDCAD", [(today, 1.4)])

    result = rows(
        db, "vw_monthly_summary", "FXUSDCAD"
    )[0]

    assert result["month_status"] == "Partial month"


# 5. Currency volatility

def test_log_return(db):
    seed(db, "FXUSDCAD", [
        (date(2020, 1, 1), 1.25),
        (date(2020, 1, 2), 1.50),
    ])

    result = rows(
        db, "vw_currency_volatility", "FXUSDCAD"
    )[-1]

    expected = math.log(1.50 / 1.25) * 100

    assert float(
        result["daily_log_return_pct"]
    ) == pytest.approx(expected, abs=0.000001)


def test_incomplete_volatility_window(db):
    seed(db, "FXUSDCAD", sequence(30))

    result = rows(
        db, "vw_currency_volatility", "FXUSDCAD"
    )[-1]

    assert result["rolling_return_count"] == 29
    assert result["annualized_volatility_pct"] is None


def test_constant_currency_volatility(db):
    seed(db, "FXUSDCAD", [
        (date(2020, 1, 1) + timedelta(days=i), 1.4)
        for i in range(31)
    ])

    result = rows(
        db, "vw_currency_volatility", "FXUSDCAD"
    )[-1]

    assert result["rolling_return_count"] == 30
    assert float(result["annualized_volatility_pct"]) == 0


def test_annualized_volatility_formula(db):
    observations = sequence(31)

    seed(db, "FXUSDCAD", observations)

    values = [value for _, value in observations]

    returns = [
        math.log(current / previous)
        for previous, current in zip(
            values[:-1], values[1:]
        )
    ]

    expected = stdev(returns) * math.sqrt(252) * 100

    result = rows(
        db, "vw_currency_volatility", "FXUSDCAD"
    )[-1]

    assert float(
        result["annualized_volatility_pct"]
    ) == pytest.approx(expected, abs=0.0001)


# 6. Annual financial comparisons

def test_historical_annual_comparison(db):
    seed(db, "FXUSDCAD", [
        (date(2020, 1, 1), 1.25),
        (date(2021, 1, 1), 1.50),
    ])

    result = rows(
        db, "vw_annual_comparison", "FXUSDCAD"
    )[-1]

    assert result["year_status"] == "Historical year"
    assert float(result["annual_absolute_change"]) == 0.25
    assert float(result["year_over_year_change_pct"]) == 20


def test_partial_year_comparison(db):
    today = db.execute(
        text("SELECT CURRENT_DATE")
    ).scalar_one()

    seed(db, "FXUSDCAD", [
        (date(today.year - 1, 1, 1), 1.25),
        (date(today.year, 1, 1), 1.50),
    ])

    result = rows(
        db, "vw_annual_comparison", "FXUSDCAD"
    )[-1]

    assert result["year_status"] == "Partial year"
    assert result["annual_absolute_change"] is None
    assert result["year_over_year_change_pct"] is None


def test_nonconsecutive_years(db):
    seed(db, "FXUSDCAD", [
        (date(2020, 1, 1), 1.25),
        (date(2022, 1, 1), 1.50),
    ])

    result = rows(
        db, "vw_annual_comparison", "FXUSDCAD"
    )[-1]

    assert result["year_over_year_change_pct"] is None


# 7. Financial observation freshness

@pytest.mark.parametrize(
    "age,expected",
    [
        (0, "Current"),
        (5, "Current"),
        (6, "Warning"),
        (10, "Warning"),
        (11, "Stale"),
        (-1, "Invalid future date"),
    ],
)
def test_freshness_thresholds(db, age, expected):
    today = db.execute(
        text("SELECT CURRENT_DATE")
    ).scalar_one()

    seed(db, "FXUSDCAD", [
        (today - timedelta(days=age), 1.4)
    ])

    result = rows(
        db, "vw_latest_indicators", "FXUSDCAD"
    )[0]

    assert result["days_since_observation"] == age
    assert result["freshness_status"] == expected


# 8. PostgreSQL loading and transaction integrity

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import MetaData, Table
from sqlalchemy.exc import IntegrityError

from src.etl import load


def prepare_upsert(db):

    observation_date = date(2020, 1, 1)

    seed(db, "FXUSDCAD", [
        (observation_date, 1.40)
    ])

    db.execute(
        text("""
            DELETE FROM financial.fact_financial_observations
            WHERE series_id = 'FXUSDCAD'
        """)
    )

    table = Table(
        "fact_financial_observations",
        MetaData(),
        schema="financial",
        autoload_with=db,
    )

    record = {
        "series_id": "FXUSDCAD",
        "date": observation_date,
        "value": 1.40,
        "extracted_at": datetime(
            2025, 1, 1, 12, 0,
            tzinfo=timezone.utc,
        ),
    }

    return table, record


def execute_upsert(db, table, records):

    return load.bulk_upsert(
        db,
        table,
        records,
        conflict_columns=["series_id", "date"],
        update_columns=["value", "extracted_at"],
        protect_timestamp=True,
    )


def test_postgres_idempotent_upsert(db):

    table, record = prepare_upsert(db)

    first = execute_upsert(db, table, [record])
    second = execute_upsert(db, table, [record])

    assert first["affected"] == 1
    assert second["affected"] == 0
    assert second["skipped"] == 1

    result = rows(
        db, "vw_financial_overview", "FXUSDCAD"
    )

    assert len(result) == 1
    assert float(result[0]["value"]) == 1.40


def test_postgres_older_extraction_is_skipped(db):

    table, record = prepare_upsert(db)

    execute_upsert(db, table, [record])

    older = {
        **record,
        "value": 9.99,
        "extracted_at": (
            record["extracted_at"] - timedelta(days=1)
        ),
    }

    stats = execute_upsert(db, table, [older])

    assert stats["affected"] == 0
    assert stats["skipped"] == 1

    result = rows(
        db, "vw_financial_overview", "FXUSDCAD"
    )[0]

    assert float(result["value"]) == 1.40


def test_postgres_newer_extraction_updates_value(db):

    table, record = prepare_upsert(db)

    execute_upsert(db, table, [record])

    newer = {
        **record,
        "value": 1.45,
        "extracted_at": (
            record["extracted_at"] + timedelta(days=1)
        ),
    }

    stats = execute_upsert(db, table, [newer])

    assert stats["affected"] == 1

    result = rows(
        db, "vw_financial_overview", "FXUSDCAD"
    )

    assert len(result) == 1
    assert float(result[0]["value"]) == 1.45
    assert (
        result[0]["extracted_at"]
        == newer["extracted_at"]
    )


def test_postgres_transaction_rollback(
    engine, monkeypatch
):

    monkeypatch.setattr(load, "BATCH_SIZE", 1)

    series_id = "TEST_" + uuid4().hex
    invalid_series = "INVALID_" + uuid4().hex
    observation_date = date(2020, 1, 1)

    with pytest.raises(IntegrityError):

        with engine.begin() as connection:

            seed(connection, series_id, [
                (observation_date, 1.40)
            ])

            connection.execute(
                text("""
                    DELETE FROM
                        financial.fact_financial_observations
                    WHERE series_id = :series
                """),
                {"series": series_id},
            )

            table = Table(
                "fact_financial_observations",
                MetaData(),
                schema="financial",
                autoload_with=connection,
            )

            valid = {
                "series_id": series_id,
                "date": observation_date,
                "value": 1.40,
                "extracted_at": datetime.now(
                    timezone.utc
                ),
            }

            invalid = {
                **valid,
                "series_id": invalid_series,
            }

            # First batch succeeds.
            # Second batch violates a foreign key.
            execute_upsert(
                connection,
                table,
                [valid, invalid],
            )

    # Verify that the earlier successful writes
    # were also rolled back.
    with engine.connect() as connection:

        fact_count = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM financial.fact_financial_observations
                WHERE series_id = :series
            """),
            {"series": series_id},
        ).scalar_one()

        indicator_count = connection.execute(
            text("""
                SELECT COUNT(*)
                FROM financial.dim_indicator
                WHERE series_id = :series
            """),
            {"series": series_id},
        ).scalar_one()

        assert fact_count == 0
        assert indicator_count == 0


# 9. ETL execution monitoring

def test_failed_run_monitoring(db, monkeypatch):

    from unittest.mock import MagicMock

    from src.etl import pipeline

    audit_engine = MagicMock()

    audit_engine.begin.return_value.__enter__.return_value = db

    monkeypatch.setattr(
        pipeline,
        "get_engine",
        lambda: audit_engine,
    )

    pipeline.record_failed_run(
        started_at=datetime.now(timezone.utc),
        duration_seconds=2.500,
        failure_stage="TRANSFORMATION",
        error_type="ValueError",
    )

    result = db.execute(
        text("""
            SELECT *
            FROM financial.etl_runs
            ORDER BY run_id DESC
            LIMIT 1
        """)
    ).mappings().one()

    assert result["status"] == "FAILED"
    assert result["failure_stage"] == "TRANSFORMATION"
    assert result["error_type"] == "ValueError"
    assert float(result["duration_seconds"]) == 2.5
    assert result["started_at"] is not None


def test_successful_load_monitoring(
    db, tmp_path, monkeypatch
):

    import json
    import time

    from unittest.mock import MagicMock

    from test_load import sample_inputs

    df, report = sample_inputs()

    df.to_csv(
        tmp_path / "financial_data.csv",
        index=False,
    )

    (tmp_path / "data_quality_report.json").write_text(
        json.dumps(report)
    )

    audit_engine = MagicMock()

    audit_engine.begin.return_value.__enter__.return_value = db

    monkeypatch.setattr(
        load,
        "PROCESSED_DIR",
        tmp_path,
    )

    monkeypatch.setattr(
        load,
        "get_engine",
        lambda: audit_engine,
    )

    load.load_data(
        started_at=datetime.now(timezone.utc),
        started_monotonic=time.monotonic(),
    )

    result = db.execute(
        text("""
            SELECT *
            FROM financial.etl_runs
            ORDER BY run_id DESC
            LIMIT 1
        """)
    ).mappings().one()

    assert result["status"] == "SUCCESS"
    assert result["attempted_fact_rows"] == 5
    assert result["affected_fact_rows"] == 5
    assert result["skipped_fact_rows"] == 0
    assert result["coverage_status"] == "PASSED"
    assert result["records_by_indicator"] == (
        report["records_by_indicator"]
    )
    assert result["duration_seconds"] >= 0
