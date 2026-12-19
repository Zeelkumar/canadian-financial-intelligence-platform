
# Canadian Financial Intelligence Platform

[![Live Dashboard](https://img.shields.io/badge/Live_Dashboard-Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://zeelkumar-financial-intelligence.streamlit.app/)

[![Continuous Integration](https://github.com/Zeelkumar/canadian-financial-intelligence-platform/actions/workflows/financial-ci.yml/badge.svg)](https://github.com/Zeelkumar/canadian-financial-intelligence-platform/actions/workflows/financial-ci.yml)
[![Automated ETL](https://github.com/Zeelkumar/canadian-financial-intelligence-platform/actions/workflows/financial-etl.yml/badge.svg)](https://github.com/Zeelkumar/canadian-financial-intelligence-platform/actions/workflows/financial-etl.yml)
![License](https://img.shields.io/badge/License-MIT-green)

[Live Dashboard](https://zeelkumar-financial-intelligence.streamlit.app/) · [Data Validation](VALIDATION.md) · [Metric Dictionary](MEASURES.md) · [Project Runbook](RUNBOOK.md)

**Developed by Zeelkumar Patel**

Python · PostgreSQL · SQL · Supabase · Streamlit · Plotly · Docker · GitHub Actions

## Project Overview

An end-to-end financial intelligence platform designed to monitor Canadian monetary policy, foreign exchange markets, government bond yields and historical financial risk.

The platform automatically extracts official Bank of Canada financial data, performs transformation and validation, loads a cloud-hosted PostgreSQL data warehouse and delivers interactive financial analytics through a Streamlit dashboard.

![Executive Financial Dashboard](assets/executive-overview.png)

## Project at a Glance

| Metric | Result |
|---|---:|
| Validated financial observations | 12,513 |
| Historical coverage | 2017–2026 |
| Financial indicators | 5 |
| Recorded data retention | 100% |
| Analytical SQL views | 7 |
| Interactive dashboard pages | 5 |
| ETL automation | Daily |
| Database integration environment | PostgreSQL 16 |

These metrics represent the validated historical snapshot ending December 15, 2026. The live dashboard may contain newer observations.

## Business Objectives

- Monitor Canadian interest rates and monetary policy changes.
- Analyze historical foreign exchange movements.
- Compare currency volatility and historical exposure.
- Examine government bond yields and borrowing conditions.
- Automate financial data collection and reporting.
- Maintain reliable, validated and reproducible analytical data.

## Key Financial Findings

### 1. Monetary Policy and Borrowing Conditions

The Canadian policy rate ranged from 0.25% to 5.00% during the analyzed period.

- Combined increase of 475 basis points during 2022–2023.
- Combined decrease of 275 basis points during 2024–2025.
- Recorded policy rate of 2.75% on December 14, 2026.

**Business relevance:** Provides historical context for borrowing conditions, financial planning and interest-rate scenario analysis.

![Monetary Policy Dashboard](assets/monetary-policy.png)

### 2. Foreign Exchange Performance

The Canadian dollar weakened against all three analyzed foreign currencies between the matched starting and ending observation dates.

| Currency pair | Starting rate | Ending rate | Quote change |
|---|---:|---:|---:|
| USD/CAD | 1.3435 | 1.4412 | +7.27% |
| EUR/CAD | 1.3973 | 1.5505 | +10.96% |
| GBP/CAD | 1.6459 | 1.8508 | +12.45% |

Comparison period: January 3, 2017 – December 15, 2026.

Exchange rates represent CAD per unit of foreign currency.

**Business relevance:** Supports historical currency exposure analysis for organizations with international revenue or expenses.

### 3. Historical Currency Volatility

| Currency pair | Full-period annualized volatility | Peak rolling volatility |
|---|---:|---:|
| GBP/CAD | 6.85% | 16.28% |
| EUR/CAD | 5.96% | 13.97% |
| USD/CAD | 5.83% | 13.52% |

GBP/CAD exhibited the highest historical volatility, approximately 17.6% higher than USD/CAD over the comparable observation period.

The analysis uses 2,482 matched-date log returns per currency. Rolling volatility is calculated using 30 observed returns and a 252-trading-day annualization assumption.

![Currency Markets Dashboard](assets/currency-markets.png)

### 4. Government Bond Yield and Policy Rate Relationship

Analysis of 2,480 matched financial observations produced the following historical results:

| Metric | Result |
|---|---:|
| Average spread | 31.37 bps |
| Minimum spread | -194 bps |
| Maximum spread | 220 bps |
| Negative spread frequency | 32.74% |
| Latest matched spread | 80 bps |

On December 14, 2026, the recorded 10-year government bond yield was 3.55%, compared with a policy rate of 2.75%.

This measures the difference between the 10-year government bond yield and the policy rate. It is not a conventional government bond yield-curve spread.

![Historical Analysis Dashboard](assets/historical-analysis.png)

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

The architecture separates data ingestion, transformation, validation, storage, analytical calculations and presentation.

## Database Design

The PostgreSQL warehouse uses dimensional modeling with two dimension tables, one financial observations fact table and a separate ETL audit table.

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

The financial fact table uses a composite primary key consisting of the financial series identifier and observation date.

Batch upserts preserve observation uniqueness and prevent older extraction timestamps from overwriting newer records.

## Advanced SQL Analytics

| Analytical view | Purpose |
|---|---|
| `vw_financial_overview` | Financial fact and dimension integration |
| `vw_latest_indicators` | Latest financial values and data freshness |
| `vw_daily_changes` | Absolute, percentage and basis-point changes |
| `vw_rolling_averages` | Complete 30- and 90-observation moving averages |
| `vw_monthly_summary` | Monthly financial statistics |
| `vw_currency_volatility` | Log returns and annualized rolling volatility |
| `vw_annual_comparison` | Historical annual financial comparisons |

SQL techniques demonstrated:

- Common table expressions (CTEs)
- Window functions
- ROW_NUMBER and LAG
- Rolling aggregations
- Conditional calculations
- Historical trend analysis
- Sample standard deviation
- Dimensional data modeling

Reproducible analytical queries are available in [sql/insights.sql](sql/insights.sql).

## Interactive Dashboard

| Dashboard page | Business purpose |
|---|---|
| Executive Overview | Monitor latest financial indicators and historical trends |
| Monetary Policy | Analyze interest-rate movements and bond-policy spreads |
| Currency Markets | Compare exchange rates and historical volatility |
| Historical Analysis | Explore monthly and annual financial trends |
| Pipeline Health | Monitor ETL execution, data quality and freshness |

The dashboard supports interactive date selection, currency selection, cached database queries and CSV downloads.

[Explore the Live Dashboard](https://zeelkumar-financial-intelligence.streamlit.app/)

## Data Quality and Reliability

| Financial indicator | Validated records | Weekday coverage |
|---|---:|---:|
| USD/CAD | 2,483 | 95.61% |
| EUR/CAD | 2,483 | 95.61% |
| GBP/CAD | 2,483 | 95.61% |
| Policy interest rate | 2,582 | 99.46% |
| 10-year government bond yield | 2,482 | 95.61% |
| **Total** | **12,513** | — |

The recorded historical dataset achieved 100% record retention during validation, and all five indicators passed the historical coverage assessment.

Validation procedures include:

- API response and JSON structure validation
- Missing and invalid financial values
- Metadata and timestamp checks
- Duplicate and conflicting observations
- Data freshness and historical coverage
- Record reconciliation
- Transactional loading and foreign key constraints

Weekday coverage does not exclude all official financial holidays and should not be interpreted as exact publication completeness.

![Pipeline Health and Data Quality](assets/pipeline-health.png)

See [VALIDATION.md](VALIDATION.md) for detailed validation results and limitations.

## ETL Automation and Continuous Integration

The project implements two separate GitHub Actions workflows:

| Workflow | Purpose |
|---|---|
| Financial ETL | Scheduled daily data extraction, validation and database loading |
| Financial CI | Automated code validation and database integration testing |

The automated ETL workflow runs daily at 23:30 UTC and uploads a data quality report.

Continuous integration uses an isolated PostgreSQL 16 environment without accessing production credentials.

Automated testing covers:

- API extraction and failure handling
- Transformation and reconciliation
- Historical coverage and freshness
- Database loading
- Financial calculation accuracy
- Idempotent upserts
- Transaction rollback
- Pipeline orchestration
- ETL monitoring

[View GitHub Actions](https://github.com/Zeelkumar/canadian-financial-intelligence-platform/actions)

## Technical Implementation

| Area | Technology |
|---|---|
| Data source | Bank of Canada Valet API |
| Programming | Python, pandas |
| Database | PostgreSQL, Supabase |
| Data engineering | Automated ETL pipelines |
| Data modeling | Facts and dimensions |
| Analytical processing | Advanced SQL |
| Visualization | Streamlit, Plotly |
| Automated testing | pytest |
| Integration testing | Docker, PostgreSQL 16 |
| CI/CD | GitHub Actions |
| Deployment | Streamlit Community Cloud |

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

For database setup, environment configuration, Docker integration testing and full ETL reproduction, follow [RUNBOOK.md](RUNBOOK.md).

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

## Project Documentation

| Document | Purpose |
|---|---|
| [VALIDATION.md](VALIDATION.md) | Data quality, automated testing and limitations |
| [MEASURES.md](MEASURES.md) | Financial and operational metric definitions |
| [RUNBOOK.md](RUNBOOK.md) | Setup, reproduction and troubleshooting |
| [sql/insights.sql](sql/insights.sql) | Reproducible financial analysis |
| [GitHub Actions](https://github.com/Zeelkumar/canadian-financial-intelligence-platform/actions) | Automation and testing history |

## Data Source and Limitations

Financial observations are sourced from the official [Bank of Canada Valet API](https://www.bankofcanada.ca/valet/docs).

Historical observations may be revised by the source. Historical volatility does not predict future financial risk. Observed relationships are descriptive and do not establish causation.

Dashboard screenshots may represent earlier data snapshots than the live application.

This platform is intended for educational, analytical and portfolio demonstration purposes.

## Author

**Zeelkumar Patel**

Computer Engineering | Master of Data Analytics

- [GitHub Portfolio](https://github.com/Zeelkumar)
- [LinkedIn](https://www.linkedin.com/in/zeelkumar-patel-zp11113138/)

## License

MIT License. See [LICENSE](LICENSE).

---

Developed as an independent portfolio project demonstrating financial analytics, data engineering, advanced SQL, automated ETL and business intelligence.
