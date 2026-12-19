
import json
import logging
from pathlib import Path
from datetime import datetime, timezone
from tempfile import NamedTemporaryFile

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


def validate_payload(payload, series_id):
    """Validate the API response before saving raw data."""

    if not isinstance(payload, dict):
        raise ValueError(
            f"Invalid JSON structure for {series_id}"
        )

    observations = payload.get("observations")

    if not isinstance(observations, list) or not observations:
        raise ValueError(
            f"No valid observations list for {series_id}"
        )

    matching_records = 0

    for observation in observations:

        if not isinstance(observation, dict):
            raise ValueError(
                f"Invalid observation structure for {series_id}"
            )

        if not isinstance(observation.get("d"), str):
            raise ValueError(
                f"Missing observation date for {series_id}"
            )

        if series_id not in observation:
            continue

        series_value = observation[series_id]

        if not isinstance(series_value, dict):
            raise ValueError(
                f"Invalid series value structure for {series_id}"
            )

        if "v" not in series_value:
            raise ValueError(
                f"Missing value field for {series_id}"
            )

        matching_records += 1

    if matching_records == 0:
        raise ValueError(
            f"Expected series {series_id} not found"
        )

    return observations


def save_payload(payload, output_file):
    """Write JSON safely without replacing valid data on failure."""

    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temp_path = None

    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=output_file.parent,
            suffix=".tmp",
            delete=False,
        ) as file:

            temp_path = Path(file.name)

            json.dump(
                payload,
                file,
                indent=2,
                allow_nan=False,
            )

        temp_path.replace(output_file)

    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def extract_series(session, series_id):
    """Extract historical data for one financial indicator."""

    if series_id not in SERIES:
        raise ValueError(
            f"Unknown financial series: {series_id}"
        )

    url = f"{BASE_URL}/observations/{series_id}/json"

    logger.info("Extracting %s", SERIES[series_id])

    response = session.get(
        url,
        params={"start_date": START_DATE},
        timeout=(10, 60),
    )

    response.raise_for_status()

    try:
        payload = response.json()

    except ValueError as exc:
        raise ValueError(
            f"Invalid JSON response for {series_id}"
        ) from exc

    observations = validate_payload(
        payload,
        series_id,
    )

    payload["extraction_metadata"] = {
        "source": "Bank of Canada",
        "series_id": series_id,
        "source_url": response.url,
        "extracted_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "record_count": len(observations),
    }

    output_file = RAW_DIR / f"{series_id}.json"

    save_payload(
        payload,
        output_file,
    )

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
                    session,
                    series_id,
                )

            except Exception:
                logger.exception(
                    "Extraction failed for %s",
                    series_id,
                )

                failed_series.append(series_id)

    logger.info(
        "Total records extracted: %s",
        total_records,
    )

    if failed_series:
        raise RuntimeError(
            f"Failed series: {', '.join(failed_series)}"
        )

    logger.info(
        "Extraction completed successfully"
    )


if __name__ == "__main__":
    run_extraction()
