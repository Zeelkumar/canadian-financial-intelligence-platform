
import json
import logging
import time
from pathlib import Path

import pandas as pd

from sqlalchemy import MetaData, Table
from sqlalchemy.dialects.postgresql import insert

from src.database.connection import get_engine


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
    """Execute efficient multi-row PostgreSQL inserts."""

    if not records:
        return

    total = len(records)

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
                        >= table.c.extracted_at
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

        connection.execute(statement)

        logger.info(
            "%s: Processed %s of %s records",
            table.name,
            min(start + BATCH_SIZE, total),
            total,
        )


def load_data():

    start_time = time.monotonic()

    logger.info("Starting optimized PostgreSQL data load")

    df = pd.read_csv(
        PROCESSED_DIR / "financial_data.csv"
    )

    report = json.loads(
        (
            PROCESSED_DIR / "data_quality_report.json"
        ).read_text()
    )

    if df.empty:
        raise ValueError("Financial dataset is empty")

    df["date"] = pd.to_datetime(df["date"])

    df["extracted_at"] = pd.to_datetime(
        df["extracted_at"],
        utc=True,
    )

    if df["extracted_at"].isna().any():
        raise ValueError("Missing extraction timestamps")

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
    dates["day_of_week"] = dates["date"].dt.dayofweek + 1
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
            bulk_upsert(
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


