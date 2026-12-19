# Financial Metric Dictionary

This document defines the financial and operational
metrics used in the Canadian Financial Intelligence
Platform.

## 1. Source financial indicators

| Series ID | Indicator | Unit |
|---|---|---|
| V39079 | Overnight policy interest rate | Percent |
| BD.CDN.10YR.DQ.YLD | 10-Year government bond yield | Percent |
| FXUSDCAD | USD/CAD exchange rate | CAD per USD |
| FXEURCAD | EUR/CAD exchange rate | CAD per EUR |
| FXGBPCAD | GBP/CAD exchange rate | CAD per GBP |

All source indicators are obtained from the Bank of
Canada Valet API.

## 2. Financial overview metrics

| Metric | Definition | Unit |
|---|---|---|
| Latest observation | Most recent available value for each indicator | Source unit |
| Observation count | Number of financial observations | Records |
| Average value | Arithmetic mean of available observations | Source unit |
| Minimum value | Lowest observed value | Source unit |
| Maximum value | Highest observed value | Source unit |
| Historical range | Maximum value minus minimum value | Source unit |

SQL views:

- financial.vw_financial_overview
- financial.vw_latest_indicators

Latest-value KPIs use the complete available dataset.
Historical charts respond to the selected date range.

## 3. Monetary policy metrics

### Absolute change

Formula:

    Current value - Previous observed value

For interest rates, the result is measured in
percentage points.

### Percentage change

Formula:

    ((Current value - Previous value)
    / Previous value) * 100

Returns NULL when the previous value is zero or missing.

### Basis-point change

Formula:

    (Current rate - Previous rate) * 100

Unit: basis points.

One percentage point equals 100 basis points.

### Annual net policy rate change

Formula:

    SUM(Observed basis-point changes within the year)

The first observation of the dataset has no previous
observation and does not contribute a change.

### Rate increases and decreases

Rate increases count positive observed policy rate
changes. Rate decreases count negative changes.

These metrics represent observed rate movements,
not the number of official policy announcements.

SQL view:

- financial.vw_daily_changes

## 4. Currency performance metrics

### Exchange rate

Exchange rates represent Canadian dollars required
to purchase one unit of foreign currency.

A rising exchange rate indicates Canadian dollar
weakening against the quoted currency.

A falling exchange rate indicates Canadian dollar
strengthening against the quoted currency.

### Historical exchange rate change

Formula:

    ((Ending exchange rate - Starting exchange rate)
    / Starting exchange rate) * 100

Currency comparisons use common observation dates
to ensure comparable analysis periods.

This measures the change in the quoted exchange rate,
not the percentage change in its inverse.

### Currency direction

| Observation comparison | Interpretation |
|---|---|
| Current rate greater than previous rate | CAD weakened |
| Current rate less than previous rate | CAD strengthened |
| Equal rates | Unchanged |

SQL view:

- financial.vw_daily_changes

## 5. Moving-average metrics

### 30-observation moving average

Formula:

    SUM(latest 30 observation values) / 30

The metric returns NULL until 30 observations
are available.

### 90-observation moving average

Formula:

    SUM(latest 90 observation values) / 90

The metric returns NULL until 90 observations
are available.

### Window observation counts

The associated window counts report how many
observations are included in each moving average.

Moving averages use observation-based windows,
not calendar-day windows.

SQL view:

- financial.vw_rolling_averages

## 6. Currency volatility metrics

### Log return

Formula:

    LN(Current exchange rate / Previous exchange rate)

The return is undefined for the first observation.

### Log return percentage

Formula:

    LN(Current rate / Previous rate) * 100

### Rolling annualized volatility

Formula:

    STDDEV_SAMP(Latest 30 decimal log returns)
    * SQRT(252) * 100

Unit: percent.

A minimum of 30 valid returns is required.

The calculation assumes 252 trading days per year
and compares consecutive available observations.

### Full-period annualized volatility

Formula:

    STDDEV_SAMP(All matched-period decimal log returns)
    * SQRT(252) * 100

Common observation dates are used to compare
currency pairs over equivalent periods.

### Peak rolling volatility

Formula:

    MAX(Rolling annualized volatility)

The associated observation date identifies the
historical peak within the analyzed period.

Historical volatility is not a forecast of future risk.

SQL sources:

- financial.vw_currency_volatility
- sql/insights.sql

## 7. Fixed-income metrics

### Bond-policy spread

Formula:

    (10-Year government bond yield - Policy rate) * 100

Unit: basis points.

Only matching observation dates are compared.

### Average historical spread

Formula:

    AVG(Bond-policy spread)

### Negative spread frequency

Formula:

    (Matched observations with negative spread
    / Total matched observations) * 100

The bond-policy spread is not a conventional
government bond yield-curve spread.

SQL source:

- financial.vw_financial_overview
- sql/insights.sql

## 8. Historical reporting metrics

| Metric | Calculation |
|---|---|
| Monthly average | AVG(value) grouped by calendar month |
| Monthly minimum | MIN(value) grouped by calendar month |
| Monthly maximum | MAX(value) grouped by calendar month |
| Monthly standard deviation | STDDEV_SAMP(value) |
| Annual average | AVG(value) grouped by calendar year |
| Annual minimum | MIN(value) grouped by calendar year |
| Annual maximum | MAX(value) grouped by calendar year |

### Annual absolute change

Formula:

    Current annual average - Previous annual average

### Annual percentage change

Formula:

    ((Current annual average - Previous annual average)
    / Previous annual average) * 100

Annual changes require consecutive years.

Current calendar-year comparisons are suppressed
because partial-year averages are not directly
comparable with full-year averages.

Historical calendar-period labels do not establish
complete source observation coverage.

SQL views:

- financial.vw_monthly_summary
- financial.vw_annual_comparison

## 9. Data quality metrics

### Raw record count

Total number of records entering transformation.

### Clean record count

Number of records remaining after transformation
and duplicate handling.

### Records removed

Formula:

    Raw record count - Clean record count

### Record retention percentage

Formula:

    (Clean record count / Raw record count) * 100

### Duplicate observations

Observations sharing the same series ID and date.

Identical values retain the latest extraction.
Conflicting values cause validation to fail.

### Weekday coverage percentage

Formula:

    (Observed weekdays / Expected weekdays) * 100

Expected weekdays are calculated from the configured
historical start date to the latest available
observation date for each series.

The calculation does not exclude all official
financial market holidays.

### Largest observation gap

Maximum calendar-day difference between consecutive
available observation dates.

### Observation age

Formula:

    Assessment date - Latest observation date

Unit: calendar days.

| Observation age | Status |
|---|---|
| Negative | Invalid future date |
| 0-5 days | Current |
| 6-10 days | Warning |
| More than 10 days | Stale |

Freshness and historical coverage thresholds are
operational heuristics rather than official
publication standards.

## 10. ETL performance metrics

| Metric | Definition |
|---|---|
| Recorded ETL runs | Number of audit records |
| Successful runs | Audit records with SUCCESS status |
| Failed runs | Audit records with FAILED status |
| Recorded success rate | Successful runs / Recorded runs * 100 |
| Execution duration | Elapsed pipeline time before successful audit insertion, or elapsed time at failure |
| Attempted fact rows | Rows submitted to the upsert operation |
| Affected fact rows | Rows inserted or updated |
| Skipped fact rows | Submitted rows not affected |
| Failure stage | ETL stage where execution failed |
| Error type | Exception class associated with failure |
| Coverage status | Historical coverage assessment result |

Affected rows do not distinguish inserts from updates.

Equal or older extraction timestamps are skipped
during protected fact upserts.

Affected and skipped counts may be unavailable when
database row-count information is unavailable.

Recorded success rate may exclude failures that could
not be written to the audit database.

SQL source:

- financial.etl_runs

## 11. Historical analysis reference

Recorded dataset: January 2017 to December 2026.

| Metric | Historical result |
|---|---:|
| Financial observations | 12,513 |
| Record retention | 100% |
| Policy rate minimum | 0.25% |
| Policy rate maximum | 5.00% |
| Policy rate range | 475 bps |
| GBP/CAD full-period volatility | 6.8526% |
| EUR/CAD full-period volatility | 5.9582% |
| USD/CAD full-period volatility | 5.8267% |
| Average matched bond-policy spread | 31.37 bps |
| Latest matched bond-policy spread | 80 bps |

These figures represent a recorded historical
snapshot. Updated source observations may change
the results.

## 12. Reporting and interpretation

- Latest financial KPIs are independent of historical
  chart filters.
- Monthly and annual summaries include all available
  observations within selected calendar periods.
- Pipeline Health metrics describe the complete
  recorded warehouse and audit history.
- Historical averages are observation-weighted,
  not continuous calendar-day weighted averages.
- All monetary and currency findings are descriptive
  and do not establish causal relationships.

For detailed validation procedures, see VALIDATION.md.

For reproducibility instructions, see RUNBOOK.md.

