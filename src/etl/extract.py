
import json
import logging
from pathlib import Path
from datetime import datetime, timezone

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


# Project configuration
BASE_URL = "https://www.bankofcanada.ca/valet"
START_DATE = "2017-01-01"

ROOT_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT_DIR / "data" / "raw"
LOG_DIR = ROOT_DIR / "logs"

RAW_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)


# Financial indicators
SERIES = {
    "FXUSDCAD": "USD/CAD Exchange Rate",
    "FXEURCAD": "EUR/CAD Exchange Rate",
    "FXGBPCAD": "GBP/CAD Exchange Rate",
    "V39079": "Policy Interest Rate",
    "BD.CDN.10YR.DQ.YLD": "10-Year Government Bond Yield",
}


# Logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "etl.log"),
        logging.StreamHandler(),
    ],
)

logger = logging.getLogger(__name__)


def create_session():
    """Create an HTTP session with automatic retries."""

    session = requests.Session()

    retry = Retry(
        total=3,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
        respect_retry_after_header=True,
    )

    session.mount(
        "https://",
        HTTPAdapter(max_retries=retry),
    )

    return session


def extract_series(session, series_id):
    """Extract historical data for one financial indicator."""

    url = f"{BASE_URL}/observations/{series_id}/json"

    logger.info("Extracting %s", SERIES[series_id])

    response = session.get(
        url,
        params={"start_date": START_DATE},
        timeout=60,
    )

    response.raise_for_status()

    payload = response.json()
    observations = payload.get("observations", [])

    if not observations:
        raise ValueError(f"No observations for {series_id}")

    # Preserve source and extraction details
    payload["extraction_metadata"] = {
        "source": "Bank of Canada",
        "series_id": series_id,
        "source_url": response.url,
        "extracted_at": datetime.now(timezone.utc).isoformat(),
        "record_count": len(observations),
    }

    output_file = RAW_DIR / f"{series_id}.json"
    temp_file = output_file.with_suffix(".tmp")

    with temp_file.open("w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2)

    temp_file.replace(output_file)

    logger.info(
        "Saved %s records to %s",
        len(observations),
        output_file.name,
    )

    return len(observations)


def run_extraction():
    """Run extraction for all configured indicators."""

    logger.info("Starting financial data extraction")

    total_records = 0
    failed_series = []

    with create_session() as session:

        for series_id in SERIES:

            try:
                total_records += extract_series(
                    session, series_id
                )

            except Exception:
                logger.exception(
                    "Extraction failed for %s",
                    series_id,
                )

                failed_series.append(series_id)

    logger.info("Total records extracted: %s", total_records)

    if failed_series:
        raise RuntimeError(
            f"Failed series: {', '.join(failed_series)}"
        )

    logger.info("Extraction completed successfully")


if __name__ == "__main__":
    run_extraction()
