cat > VALIDATION.md <<'MD'
# Data Validation and Quality Assurance

This document describes the validation procedures,
financial calculation methods, test coverage and
analytical limitations of the Canadian Financial
Intelligence Platform.

## 1. Dataset scope

- Source: Bank of Canada Valet API
- Historical period: January 2, 2017 to December 15, 2026
- Financial indicators: 5
- Raw observations: 12,513
- Validated observations: 12,513
- Records removed: 0
- Record retention: 100%
- Recorded coverage assessment: December 19, 2026

## 2. Data quality results

| Indicator | Records | Weekday coverage | Maximum gap |
|---|---:|---:|---:|
| USD/CAD | 2,483 | 95.61% | 5 days |
| EUR/CAD | 2,483 | 95.61% | 5 days |
| GBP/CAD | 2,483 | 95.61% | 5 days |
| Policy interest rate | 2,582 | 99.46% | 5 days |
| 10-year bond yield | 2,482 | 95.61% | 5 days |

All five indicators passed the recorded historical
coverage assessment.

A weekday without an observation is not automatically
a data quality failure. Financial holidays and source
publication schedules must be considered.

## 3. Extraction validation

The extraction layer verifies HTTP responses, JSON
structure, expected series identifiers and observation
fields.

Automatic retries and request timeouts handle transient
network failures. Individual raw files are replaced
atomically after successful validation and serialization.

## 4. Transformation validation

The transformation layer checks:

- Required columns and metadata consistency
- Invalid and missing observation dates
- Missing and non-finite financial values
- Invalid exchange rates
- Extraction timestamps
- Identical and conflicting duplicate observations
- Missing configured financial indicators
- Future observation dates
- Record count reconciliation

Conflicting observations cause validation to fail.
Identical observations retain the latest extraction.

## 5. Historical coverage and freshness

| Validation rule | Threshold |
|---|---:|
| Currency and bond weekday coverage | Minimum 94% |
| Policy rate weekday coverage | Minimum 98% |
| Historical start tolerance | 7 calendar days |
| Maximum observation gap | 10 calendar days |
| Freshness warning | More than 5 days |
| Freshness failure | More than 10 days |

These thresholds are configurable operational heuristics.
They are not official Bank of Canada publication standards.

## 6. Database integrity

PostgreSQL uses a composite primary key consisting of
series_id and date to enforce observation uniqueness.

Foreign keys maintain relationships with indicator and
calendar dimensions. Fact observations are loaded using
transactional batch upserts.

Older or equal extraction timestamps cannot overwrite
existing observations. Newer extraction timestamps
allow historical revisions to be applied.

Database loading verifies the processed dataset against
the quality report before writing records.

## 7. Financial metric validation

### Monetary policy

Basis-point changes are calculated from differences
between consecutive available percentage-rate observations.

One percentage point equals 100 basis points.

### Currency performance

Exchange rates represent CAD per unit of foreign currency.
Increasing exchange rates indicate Canadian dollar
weakening against the quoted foreign currency.

Historical currency comparisons use shared observation
dates to reduce differences in coverage.

### Moving averages

The 30-observation and 90-observation moving averages
require complete windows before returning a value.

These are observation-based windows rather than
calendar-day windows.

### Currency volatility

Log returns are calculated from consecutive available
exchange-rate observations.

Rolling annualized volatility uses the sample standard
deviation of 30 valid log returns multiplied by the
square root of 252 and by 100.

Historical full-period volatility comparisons use
common currency observation dates.

Volatility describes historical variability rather than
forecasting future risk.

### Annual comparisons

Year-over-year changes are suppressed for the current
calendar year and for nonconsecutive historical years.

Historical year labels do not guarantee complete
publication coverage.

### Bond-policy spread

The spread equals the 10-year government bond yield
minus the policy interest rate, multiplied by 100.

Only matching observation dates are compared.

This is not a conventional government bond yield-curve
spread.

## 8. Verified analytical results

| Metric | Result |
|---|---:|
| Historical policy rate minimum | 0.25% |
| Historical policy rate maximum | 5.00% |
| Policy rate increase during 2022-2023 | 475 bps |
| GBP/CAD historical annualized volatility | 6.8526% |
| EUR/CAD historical annualized volatility | 5.9582% |
| USD/CAD historical annualized volatility | 5.8267% |
| Matched bond-policy observations | 2,480 |
| Mean historical bond-policy spread | 31.37 bps |
| Latest matched bond-policy spread | 80 bps |

The results are reproducible using sql/insights.sql
and the financial analytical views.

## 9. Automated testing

The test suite covers API extraction, transformation,
data quality, historical coverage, load validation,
pipeline orchestration, PostgreSQL calculations,
upsert behaviour, transaction rollback and audit monitoring.

Run offline tests:

    python -m pytest -q

Run offline and PostgreSQL integration tests:

    RUN_SQL_INTEGRATION=1 python -m pytest -q

Integration tests require an isolated local PostgreSQL
16 database with the project schema and analytical views.

See GitHub Actions for recorded CI test results.

## 10. Known limitations

- The processed dataset represents a historical snapshot.
- Financial observations may be revised by the source.
- Weekday coverage does not use an official holiday calendar.
- Full-period extraction prioritizes historical revisions
  over incremental processing efficiency.
- Annualized volatility assumes 252 trading days per year.
- Daily changes compare consecutive available observations.
- Separate processed files are not replaced as one
  atomic transaction.
- Quality report reconciliation does not establish
  cryptographic matching between processed files.
- Audit records depend on database availability.
- Recorded successful execution duration excludes
  the final transaction commit.
- Older audit records may lack newer monitoring fields.
- Financial findings are descriptive and do not establish
  causal relationships or future market outcomes.
MD