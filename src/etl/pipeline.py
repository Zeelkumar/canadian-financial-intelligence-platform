
import logging
import time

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


def record_failed_run():
    """Record unsuccessful pipeline executions."""

    engine = None

    try:
        engine = get_engine()

        with engine.begin() as connection:
            connection.execute(
                text("""
                    INSERT INTO financial.etl_runs (status)
                    VALUES ('FAILED')
                """)
            )

    except Exception:
        logger.exception("Unable to record failed execution")

    finally:
        if engine is not None:
            try:
                engine.dispose()
            except Exception:
                logger.exception("Unable to dispose audit database engine")


def run_pipeline():
    """Execute the complete financial ETL pipeline."""

    start_time = time.monotonic()

    logger.info("=" * 50)
    logger.info("CANADIAN FINANCIAL ETL PIPELINE")
    logger.info("=" * 50)

    try:
        logger.info("STAGE 1: DATA EXTRACTION")
        run_extraction()

        logger.info("STAGE 2: DATA TRANSFORMATION")
        run_transformation()

        logger.info("STAGE 3: DATABASE LOADING")
        load_data()

    except Exception:
        logger.exception("ETL pipeline failed")
        try:
            record_failed_run()
        except Exception:
            logger.exception("Failure auditing encountered an error")

        raise

    duration = time.monotonic() - start_time

    logger.info("=" * 50)
    logger.info("PIPELINE COMPLETED SUCCESSFULLY")
    logger.info("Execution time: %.2f seconds", duration)
    logger.info("=" * 50)


if __name__ == "__main__":
    run_pipeline()
