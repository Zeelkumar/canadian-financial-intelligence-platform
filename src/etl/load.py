
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from sqlalchemy import MetaData, Table
from sqlalchemy.dialects.postgresql import insert

from src.database.connection import get_engine
from src.etl.load_validation import validate_load_inputs


ROOT_DIR = Path(__file__).resolve().parents[2]
PROCESSED_DIR = ROOT_DIR / "data" / "processed"

BATCH_SIZE = 1000

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


def bulk_upsert(
    connection,
    table,
    records,
    conflict_columns,
    update_columns=None,
    protect_timestamp=False,
):
    """Execute batch upserts and report affected records."""

    if not records:
        return {
            "attempted": 0,
            "affected": 0,
            "skipped": 0,
        }

    total = len(records)
    affected = 0
    rowcount_available = True

    for start in range(0, total, BATCH_SIZE):

        batch = records[start:start + BATCH_SIZE]

        statement = insert(table).values(batch)

        if update_columns:

            updates = {
                column: statement.excluded[column]
                for column in update_columns
            }

            if protect_timestamp:

                statement = statement.on_conflict_do_update(
                    index_elements=conflict_columns,
                    set_=updates,
                    where=(
                        statement.excluded.extracted_at
                        > table.c.extracted_at
                    ),
                )

            else:

                statement = statement.on_conflict_do_update(
                    index_elements=conflict_columns,
                    set_=updates,
                )

        else:

            statement = statement.on_conflict_do_nothing(
                index_elements=conflict_columns,
            )

        result = connection.execute(statement)

        if result.rowcount is None or result.rowcount < 0:
            rowcount_available = False
        else:
            affected += result.rowcount

        logger.info(
            "%s: Processed %s of %s records",
            table.name,
            min(start + BATCH_SIZE, total),
            total,
        )

    stats = {
        "attempted": total,
        "affected": affected if rowcount_available else None,
        "skipped": total - affected if rowcount_available else None,
    }

    logger.info(
        "%s load statistics: %s",
        table.name,
        stats,
    )

    return stats


def load_data(
    started_at=None,
    started_monotonic=None,
):

    start_time = time.monotonic()

    if started_at is None:
        started_at = datetime.now(timezone.utc)

    if started_monotonic is None:
        started_monotonic = start_time

    logger.info("Starting optimized PostgreSQL data load")

    df = pd.read_csv(
        PROCESSED_DIR / "financial_data.csv"
    )

    report = json.loads(
        (
            PROCESSED_DIR / "data_quality_report.json"
        ).read_text()
    )

    df = validate_load_inputs(df, report)

    logger.info(
        "Pre-load validation passed for %s observations",
        len(df),
    )

    # Prepare indicator dimension
    indicators = (
        df[
            [
                "series_id",
                "indicator",
                "category",
                "unit",
                "source",
            ]
        ]
        .drop_duplicates()
        .rename(columns={"indicator": "indicator_name"})
    )

    # Prepare calendar dimension
    dates = pd.DataFrame({
        "date": pd.date_range(
            df["date"].min(),
            df["date"].max(),
            freq="D",
        )
    })

    dates["year"] = dates["date"].dt.year
    dates["quarter"] = dates["date"].dt.quarter
    dates["month"] = dates["date"].dt.month
    dates["day_of_week"] = dates["date"].dt.day_of_week + 1
    dates["date"] = dates["date"].dt.date

    # Prepare financial observations
    facts = df[
        [
            "series_id",
            "date",
            "value",
            "extracted_at",
        ]
    ].copy()

    facts["date"] = facts["date"].dt.date

    engine = get_engine()

    try:

        with engine.begin() as connection:

            metadata = MetaData()

            # Read existing PostgreSQL table definitions
            dim_indicator = Table(
                "dim_indicator",
                metadata,
                schema="financial",
                autoload_with=connection,
            )

            dim_date = Table(
                "dim_date",
                metadata,
                schema="financial",
                autoload_with=connection,
            )

            fact_observations = Table(
                "fact_financial_observations",
                metadata,
                schema="financial",
                autoload_with=connection,
            )

            etl_runs = Table(
                "etl_runs",
                metadata,
                schema="financial",
                autoload_with=connection,
            )

            # Bulk load indicator dimension
            bulk_upsert(
                connection,
                dim_indicator,
                indicators.to_dict("records"),
                conflict_columns=["series_id"],
                update_columns=[
                    "indicator_name",
                    "category",
                    "unit",
                    "source",
                ],
            )

            logger.info("Indicator dimension loaded")

            # Bulk load calendar dimension
            bulk_upsert(
                connection,
                dim_date,
                dates.to_dict("records"),
                conflict_columns=["date"],
            )

            logger.info("Calendar dimension loaded")

            # Bulk load financial observations
            fact_stats = bulk_upsert(
                connection,
                fact_observations,
                facts.to_dict("records"),
                conflict_columns=["series_id", "date"],
                update_columns=[
                    "value",
                    "extracted_at",
                ],
                protect_timestamp=True,
            )

            logger.info("Financial observations loaded")

            # Record successful pipeline execution
            connection.execute(
                insert(etl_runs).values(
                    raw_records=report["total_raw_records"],
                    clean_records=report["total_clean_records"],
                    records_removed=report["records_removed"],
                    retention_pct=report["record_retention_pct"],
                    status="SUCCESS",
                    started_at=started_at,
                    duration_seconds=round(
                        time.monotonic() - started_monotonic,
                        3,
                    ),
                    attempted_fact_rows=fact_stats["attempted"],
                    affected_fact_rows=fact_stats["affected"],
                    skipped_fact_rows=fact_stats["skipped"],
                    records_by_indicator=report[
                        "records_by_indicator"
                    ],
                    coverage_status=report[
                        "historical_coverage"
                    ]["status"],
                )
            )

        duration = time.monotonic() - start_time

        logger.info("Database load completed successfully")

        logger.info(
            "Database loading time: %.2f seconds",
            duration,
        )

    except Exception:
        logger.exception("Database load failed")
        raise

    finally:
        engine.dispose()


if __name__ == "__main__":
    load_data()


