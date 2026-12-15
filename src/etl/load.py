
import json
import logging
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from src.database.connection import get_engine


ROOT_DIR = Path(__file__).resolve().parents[2]
PROCESSED_DIR = ROOT_DIR / "data" / "processed"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


def load_data():

    logger.info("Starting PostgreSQL data load")

    df = pd.read_csv(
        PROCESSED_DIR / "financial_data.csv"
    )

    report = json.loads(
        (PROCESSED_DIR / "data_quality_report.json")
        .read_text()
    )

    if df.empty:
        raise ValueError("Financial dataset is empty")

    df["date"] = pd.to_datetime(df["date"])

    df["extracted_at"] = pd.to_datetime(
        df["extracted_at"], utc=True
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

            # Load indicator dimension
            connection.execute(
                text("""
                    INSERT INTO financial.dim_indicator (
                        series_id,
                        indicator_name,
                        category,
                        unit,
                        source
                    )
                    VALUES (
                        :series_id,
                        :indicator_name,
                        :category,
                        :unit,
                        :source
                    )
                    ON CONFLICT (series_id)
                    DO UPDATE SET
                        indicator_name = EXCLUDED.indicator_name,
                        category = EXCLUDED.category,
                        unit = EXCLUDED.unit,
                        source = EXCLUDED.source
                """),
                indicators.to_dict("records"),
            )

            logger.info("Indicator dimension loaded")

            # Load calendar dimension
            connection.execute(
                text("""
                    INSERT INTO financial.dim_date (
                        date,
                        year,
                        quarter,
                        month,
                        day_of_week
                    )
                    VALUES (
                        :date,
                        :year,
                        :quarter,
                        :month,
                        :day_of_week
                    )
                    ON CONFLICT (date) DO NOTHING
                """),
                dates.to_dict("records"),
            )

            logger.info("Calendar dimension loaded")

            # Load observations in batches
            records = facts.to_dict("records")
            batch_size = 1000

            for start in range(0, len(records), batch_size):

                batch = records[start:start + batch_size]

                connection.execute(
                    text("""
                        INSERT INTO
                            financial.fact_financial_observations
                            AS existing (
                                series_id,
                                date,
                                value,
                                extracted_at
                            )
                        VALUES (
                            :series_id,
                            :date,
                            :value,
                            :extracted_at
                        )
                        ON CONFLICT (series_id, date)
                        DO UPDATE SET
                            value = EXCLUDED.value,
                            extracted_at = EXCLUDED.extracted_at
                        WHERE EXCLUDED.extracted_at >=
                            existing.extracted_at
                    """),
                    batch,
                )

                logger.info(
                    "Processed %s of %s observations",
                    min(start + batch_size, len(records)),
                    len(records),
                )

            # Record successful ETL execution
            connection.execute(
                text("""
                    INSERT INTO financial.etl_runs (
                        raw_records,
                        clean_records,
                        records_removed,
                        retention_pct,
                        status
                    )
                    VALUES (
                        :raw_records,
                        :clean_records,
                        :records_removed,
                        :retention_pct,
                        'SUCCESS'
                    )
                """),
                {
                    "raw_records": report["total_raw_records"],
                    "clean_records": report["total_clean_records"],
                    "records_removed": report["records_removed"],
                    "retention_pct": report["record_retention_pct"],
                },
            )

        logger.info("Database load completed successfully")

    except Exception:
        logger.exception("Database load failed")
        raise

    finally:
        engine.dispose()


if __name__ == "__main__":
    load_data()
