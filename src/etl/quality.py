
"""Historical coverage and freshness validation."""

import logging

import pandas as pd


logger = logging.getLogger(__name__)

EXPECTED_START_DATE = "2017-01-01"

START_TOLERANCE_DAYS = 7
MAX_GAP_DAYS = 10
FRESHNESS_WARNING_DAYS = 5
FRESHNESS_FAILURE_DAYS = 10

MIN_COVERAGE = {
    "FXUSDCAD": 94.0,
    "FXEURCAD": 94.0,
    "FXGBPCAD": 94.0,
    "V39079": 98.0,
    "BD.CDN.10YR.DQ.YLD": 94.0,
}


def assess_coverage(
    df,
    as_of=None,
    expected_start=EXPECTED_START_DATE,
):
    """Calculate indicator-level historical data quality."""

    if df.empty:
        raise ValueError("Cannot assess an empty dataset")

    if as_of is None:
        as_of = pd.Timestamp.now(tz="UTC")

    as_of = pd.Timestamp(as_of)

    if as_of.tzinfo is not None:
        as_of = as_of.tz_convert("UTC").tz_localize(None)

    as_of = as_of.normalize()
    expected_start = pd.Timestamp(expected_start).normalize()

    results = {}
    warnings = []
    failures = []

    for series_id, threshold in MIN_COVERAGE.items():

        group = df.loc[df["series_id"] == series_id]

        if group.empty:
            failures.append(
                f"{series_id}: indicator is missing"
            )
            continue

        dates = pd.DatetimeIndex(
            pd.to_datetime(
                group["date"],
                errors="raise",
            )
        ).normalize().unique().sort_values()

        first_date = dates.min()
        latest_date = dates.max()

        expected_weekdays = pd.bdate_range(
            expected_start,
            latest_date,
        )

        observed_weekdays = expected_weekdays.intersection(
            dates
        )

        missing_weekdays = expected_weekdays.difference(
            dates
        )

        coverage_pct = (
            len(observed_weekdays)
            / len(expected_weekdays)
            * 100
            if len(expected_weekdays)
            else 0.0
        )

        days_since_latest = int(
            (as_of - latest_date).days
        )

        start_delay = int(
            (first_date - expected_start).days
        )

        largest_gap = (
            int(dates.to_series().diff().dt.days.max())
            if len(dates) > 1
            else 0
        )

        weekend_count = int(
            (dates.day_of_week >= 5).sum()
        )

        series_warnings = []
        series_failures = []

        if start_delay > START_TOLERANCE_DAYS:
            series_failures.append(
                "Historical start date is too late"
            )

        if first_date < expected_start:
            series_failures.append(
                "Observation precedes expected start date"
            )

        if coverage_pct < threshold:
            series_failures.append(
                f"Weekday coverage below {threshold}%"
            )

        if largest_gap > MAX_GAP_DAYS:
            series_failures.append(
                "Historical observation gap exceeds limit"
            )

        if days_since_latest < 0:
            series_failures.append(
                "Future observation detected"
            )

        elif days_since_latest > FRESHNESS_FAILURE_DAYS:
            series_failures.append(
                "Latest observation exceeds freshness limit"
            )

        elif days_since_latest > FRESHNESS_WARNING_DAYS:
            series_warnings.append(
                "Latest observation is approaching freshness limit"
            )

        if weekend_count:
            series_warnings.append(
                "Weekend observations require review"
            )

        if series_failures:
            status = "FAILED"

        elif series_warnings:
            status = "WARNING"

        else:
            status = "PASSED"

        results[series_id] = {
            "indicator": str(group["indicator"].iloc[0]),
            "observation_count": int(len(dates)),
            "first_observation": first_date.strftime("%Y-%m-%d"),
            "latest_observation": latest_date.strftime("%Y-%m-%d"),
            "days_since_latest": days_since_latest,
            "historical_start_delay_days": start_delay,
            "expected_weekdays": int(len(expected_weekdays)),
            "observed_weekdays": int(len(observed_weekdays)),
            "missing_weekdays": int(len(missing_weekdays)),
            "weekday_coverage_pct": round(coverage_pct, 2),
            "minimum_coverage_pct": threshold,
            "largest_gap_days": largest_gap,
            "weekend_observations": weekend_count,
            "status": status,
            "warnings": series_warnings,
            "failures": series_failures,
        }

        warnings.extend(
            f"{series_id}: {message}"
            for message in series_warnings
        )

        failures.extend(
            f"{series_id}: {message}"
            for message in series_failures
        )

    if failures:
        overall_status = "FAILED"

    elif warnings:
        overall_status = "WARNING"

    else:
        overall_status = "PASSED"

    return {
        "as_of_date": as_of.strftime("%Y-%m-%d"),
        "expected_start_date": expected_start.strftime("%Y-%m-%d"),
        "status": overall_status,
        "indicators": results,
        "warnings": warnings,
        "failures": failures,
    }


def enforce_coverage(report):
    """Stop the pipeline when coverage checks fail."""

    for warning in report["warnings"]:
        logger.warning(warning)

    if report["failures"]:
        raise ValueError(
            "Historical coverage validation failed: "
            + "; ".join(report["failures"])
        )

    logger.info(
        "Historical coverage validation: %s",
        report["status"],
    )
