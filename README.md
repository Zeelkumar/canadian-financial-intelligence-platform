# Canadian Financial Intelligence Platform

End-to-end financial analytics platform for monitoring
Canadian monetary policy, foreign exchange markets,
government bond yields and historical financial risk.

**[Live Dashboard](https://zeelkumar-financial-intelligence.streamlit.app/)**
| **[Data Validation](VALIDATION.md)**
| **[Metric Dictionary](MEASURES.md)**
| **[Project Runbook](RUNBOOK.md)**

**Developed by Zeelkumar Patel**

Python | PostgreSQL | SQL | Supabase | Streamlit | Plotly |
Docker | GitHub Actions

![Executive financial dashboard](assets/executive-overview.png)

## Project Overview

Financial analysts need reliable historical data to
understand interest-rate movements, currency exposure
and borrowing conditions.

I built an automated ETL and analytics platform that
extracts official Bank of Canada financial observations,
validates data quality, loads a PostgreSQL warehouse and
presents financial insights through an interactive
Streamlit dashboard.

The platform separates data ingestion, transformation,
storage, analytical calculations and reporting.

## Project Highlights

| Metric | Result |
|---|---:|
| Validated financial observations | 12,513 |
| Historical coverage | 2017-2026 |
| Financial indicators | 5 |
| Recorded data retention | 100% |
| Analytical SQL views | 7 |
| Interactive dashboard pages | 5 |
| Scheduled ETL frequency | Daily |
| Database integration environment | PostgreSQL 16 |

These results represent the recorded historical snapshot
ending December 15, 2026. The live dashboard may contain
newer observations.

## Financial Findings and Business Implications

### 1. Monetary policy and borrowing conditions

The Canadian policy rate ranged from 0.25% to 5.00%
during the analyzed period.

Observed rate movements included:

- A combined increase of 475 basis points during 2022-2023.
- A combined decrease of 275 basis points during 2024-2025.
- A latest recorded policy rate of 2.75% on December 14, 2026.

These changes provide historical context for borrowing
costs, financial planning and interest-rate scenario
analysis.

![Monetary policy analysis](assets/monetary-policy.png)

### 2. Currency performance and foreign exchange exposure

The Canadian dollar weakened against all three foreign
currencies between the matched starting and ending
observation dates.

| Currency pair | Starting rate | Ending rate | Quote change |
|---|---:|---:|---:|
| USD/CAD | 1.3435 | 1.4412 | +7.27% |
| EUR/CAD | 1.3973 | 1.5505 | +10.96% |
| GBP/CAD | 1.6459 | 1.8508 | +12.45% |

Comparison period: January 3, 2017 to December 15, 2026.

The changes represent CAD per unit of foreign currency.
This analysis supports monitoring of historical currency
exposure for businesses with international revenue
or expenses.

### 3. Historical currency volatility

GBP/CAD exhibited the highest annualized historical
volatility among the three analyzed currency pairs.

| Currency pair | Full-period volatility | Peak rolling volatility |
|---|---:|---:|
| GBP/CAD | 6.85% | 16.28% |
| EUR/CAD | 5.96% | 13.97% |
| USD/CAD | 5.83% | 13.52% |

GBP/CAD volatility was approximately 17.6% higher
than USD/CAD over the comparable historical period.

The full-period comparison uses 2,482 matched-date
log returns per currency. Rolling volatility uses
30 observed returns and a 252-trading-day annualization
assumption.

![Currency market and volatility analysis](assets/currency-markets.png)

### 4. Government bond yield and policy rate relationship

Using 2,480 matched observations, the historical
10-year government bond yield minus policy rate spread
had the following characteristics:

| Metric | Result |
|---|---:|
| Average spread | 31.37 bps |
| Minimum spread | -194 bps |
| Maximum spread | 220 bps |
| Negative spread frequency | 32.74% |
| Latest matched spread | 80 bps |

On December 14, 2026, the recorded 10-year government
bond yield was 3.55%, compared with a policy rate
of 2.75%.

The spread provides context for the relationship
between longer-term government borrowing yields
and short-term monetary policy.

It is not a conventional government bond yield-curve
spread.

![Historical financial analysis](assets/historical-analysis.png)

## Data Architecture

```mermaid
flowchart TD
    A[Bank of Canada Valet API] --> B[Python Extraction]
    B --> C[Raw JSON]
    C --> D[Transformation and Cleaning]
    D --> E[Data Quality and Coverage Validation]
    E --> F[Processed Financial Dataset]
    F --> G[Transactional PostgreSQL Loading]
    G --> H[Supabase PostgreSQL Warehouse]
    H --> I[SQL Analytical Views]
    I --> J[Streamlit and Plotly Dashboard]
    G --> K[ETL Audit History]
    K --> J
    L[Scheduled GitHub Actions] --> B
```

## Database Design

The PostgreSQL warehouse uses a dimensional model
with two dimensions, one financial observations fact
table and a separate ETL audit table.

```mermaid
erDiagram
    DIM_INDICATOR ||--o{ FACT_FINANCIAL_OBSERVATIONS : describes
    DIM_DATE ||--o{ FACT_FINANCIAL_OBSERVATIONS : dates

    DIM_INDICATOR {
        varchar series_id PK
        varchar indicator_name
        varchar category
        varchar unit
        varchar source
    }

    DIM_DATE {
        date date PK
        integer year
        integer quarter
        integer month
        integer day_of_week
    }

    FACT_FINANCIAL_OBSERVATIONS {
        varchar series_id PK,FK
        date date PK,FK
        numeric value
        timestamptz extracted_at
    }

    ETL_RUNS {
        bigint run_id PK
        timestamptz run_timestamp
        integer raw_records
        integer clean_records
        numeric retention_pct
        numeric duration_seconds
        varchar status
        varchar failure_stage
    }
```

The fact table uses a composite primary key consisting
of the financial series identifier and observation date.

Batch upserts preserve observation uniqueness and prevent
older extraction timestamps from overwriting newer records.

## SQL Analytics Layer

| SQL view | Analytical purpose |
|---|---|
| vw_financial_overview | Fact and dimension integration |
| vw_latest_indicators | Latest values and freshness |
| vw_daily_changes | Absolute, percentage and basis-point changes |
| vw_rolling_averages | Complete 30- and 90-observation moving averages |
| vw_monthly_summary | Monthly financial statistics |
| vw_currency_volatility | Log returns and annualized rolling volatility |
| vw_annual_comparison | Historical annual financial comparisons |

SQL techniques include common table expressions, window
functions, ROW_NUMBER, LAG, rolling aggregations,
conditional calculations and sample standard deviation.

Reproducible business queries are available in
[sql/insights.sql](sql/insights.sql).

## Interactive Dashboard

| Page | Business purpose |
|---|---|
| Executive Overview | Monitor latest financial indicators and historical trends |
| Monetary Policy | Analyze observed rate movements and bond-policy spreads |
| Currency Markets | Compare exchange rates, moving averages and volatility |
| Historical Analysis | Explore monthly and annual financial trends |
| Pipeline Health | Monitor data quality, freshness and ETL execution history |

The dashboard supports date selection, currency
selection, cached queries and CSV downloads.

![Pipeline health and data quality monitoring](assets/pipeline-health.png)

## Data Quality and Reliability

The recorded historical dataset contains 12,513
validated observations with 100% record retention.

| Indicator | Records | Weekday coverage |
|---|---:|---:|
| USD/CAD | 2,483 | 95.61% |
| EUR/CAD | 2,483 | 95.61% |
| GBP/CAD | 2,483 | 95.61% |
| Policy interest rate | 2,582 | 99.46% |
| 10-year government bond yield | 2,482 | 95.61% |

All five indicators passed the recorded historical
coverage assessment.

Validation includes:

- HTTP response and JSON structure checks
- Missing and invalid financial values
- Metadata and timestamp validation
- Duplicate and conflicting observation detection
- Historical coverage and freshness checks
- Processed dataset and quality report reconciliation
- Transactional loading and foreign key constraints

Weekday coverage does not exclude all official
financial holidays and should not be interpreted
as exact publication completeness.

See [VALIDATION.md](VALIDATION.md) for documented
validation procedures and limitations.

## Automated Testing and CI/CD

The automated test suite covers:

- API extraction and failure handling
- Transformation and record reconciliation
- Historical coverage and freshness
- Database load validation
- PostgreSQL financial calculation accuracy
- Idempotent upserts and transaction rollback
- Pipeline orchestration
- ETL execution monitoring

A separate continuous integration workflow uses an
isolated PostgreSQL 16 service to test code changes
without accessing production credentials.

The scheduled ETL workflow runs daily at 23:30 UTC
and uploads a data quality report.

[View GitHub Actions](https://github.com/Zeelkumar/canadian-financial-intelligence-platform/actions)

## Reproduce the Project

Clone the repository:

```bash
git clone https://github.com/Zeelkumar/canadian-financial-intelligence-platform.git

cd canadian-financial-intelligence-platform
```

Configure the Python environment:

```bash
python3.11 -m venv .venv

source .venv/bin/activate

python -m pip install --require-hashes -r requirements.txt
```

Run offline tests:

```bash
python -m pytest -q
```

For PostgreSQL integration tests, local Docker
configuration and complete ETL reproduction, see
[RUNBOOK.md](RUNBOOK.md).

## Repository Structure

```text
canadian-financial-intelligence-platform/
├── .github/workflows/
├── assets/
├── dashboard/
│   └── app.py
├── sql/
│   ├── schema.sql
│   ├── analysis.sql
│   └── insights.sql
├── src/
│   ├── analytics/
│   ├── database/
│   └── etl/
├── tests/
├── MEASURES.md
├── VALIDATION.md
├── RUNBOOK.md
├── requirements.in
├── requirements.txt
└── README.md
```

## Technical Skills Demonstrated

- Advanced SQL and PostgreSQL
- Dimensional data modelling
- Python and pandas
- REST API integration
- ETL pipeline development
- Data quality engineering
- Financial trend and risk analytics
- Streamlit and Plotly reporting
- Cloud database integration using Supabase
- Docker-based integration testing
- GitHub Actions CI/CD
- Reproducible dependency management

## Documentation

| Document | Purpose |
|---|---|
| [VALIDATION.md](VALIDATION.md) | Data quality checks, testing and analytical limitations |
| [MEASURES.md](MEASURES.md) | Financial and operational metric definitions |
| [RUNBOOK.md](RUNBOOK.md) | Installation, reproduction and troubleshooting |
| [sql/insights.sql](sql/insights.sql) | Reproducible financial findings |

## Data Source and Limitations

Financial observations are sourced from the
[Bank of Canada Valet API](https://www.bankofcanada.ca/valet/docs).

Historical observations may be revised by the source.
Currency volatility is based on historical returns,
not future risk predictions. Financial relationships
are descriptive and do not establish causation.

The screenshots illustrate the dashboard interface and
may represent an earlier captured data snapshot.

This project is intended for educational and analytical
purposes.

## Author

**Zeelkumar Patel**

- GitHub: [Zeelkumar](https://github.com/Zeelkumar)
- LinkedIn: [Zeelkumar Patel](https://www.linkedin.com/in/zeelkumar-patel-zp11113138/)

## License

MIT License. See [LICENSE](LICENSE).

