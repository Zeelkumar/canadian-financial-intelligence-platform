import logging
import time
from datetime import datetime, timezone

from sqlalchemy import text

from src.etl.extract import run_extraction
from src.etl.transform import run_transformation
from src.etl.load import load_data
from src.database.connection import get_engine


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


def record_failed_run(
    started_at=None,
    duration_seconds=None,
    failure_stage=None,
    error_type=None,
):
    """Record unsuccessful pipeline executions."""

    engine = None

    try:
        engine = get_engine()

        with engine.begin() as connection:

            connection.execute(
                text("""
                    INSERT INTO financial.etl_runs (
                        status,
                        started_at,
                        duration_seconds,
                        failure_stage,
                        error_type
                    )
                    VALUES (
                        'FAILED',
                        :started_at,
                        :duration_seconds,
                        :failure_stage,
                        :error_type
                    )
                """),
                {
                    "started_at": started_at,
                    "duration_seconds": duration_seconds,
                    "failure_stage": failure_stage,
                    "error_type": error_type,
                },
            )

        logger.info("Failed execution recorded")

    except Exception:
        logger.exception(
            "Unable to record failed execution"
        )

    finally:
        if engine is not None:
            try:
                engine.dispose()
            except Exception:
                logger.exception(
                    "Unable to dispose audit database engine"
                )


def run_pipeline():
    """Execute the complete monitored financial ETL pipeline."""

    start_time = time.monotonic()
    started_at = datetime.now(timezone.utc)

    stage = "INITIALIZATION"

    logger.info("=" * 50)
    logger.info("CANADIAN FINANCIAL ETL PIPELINE")
    logger.info("=" * 50)

    try:

        stage = "EXTRACTION"

        logger.info("STAGE 1: DATA EXTRACTION")

        run_extraction()

        stage = "TRANSFORMATION"

        logger.info("STAGE 2: DATA TRANSFORMATION")

        run_transformation()

        stage = "LOADING"

        logger.info("STAGE 3: DATABASE LOADING")

        load_data(
            started_at=started_at,
            started_monotonic=start_time,
        )

    except Exception as exc:

        logger.exception(
            "ETL pipeline failed during %s",
            stage,
        )

        try:

            record_failed_run(
                started_at=started_at,
                duration_seconds=round(
                    time.monotonic() - start_time,
                    3,
                ),
                failure_stage=stage,
                error_type=type(exc).__name__,
            )

        except Exception:
            logger.exception(
                "Failure auditing encountered an error"
            )

        raise

    duration = time.monotonic() - start_time

    logger.info("=" * 50)
    logger.info("PIPELINE COMPLETED SUCCESSFULLY")
    logger.info("Execution time: %.2f seconds", duration)
    logger.info("=" * 50)


if __name__ == "__main__":
    run_pipeline()
