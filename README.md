
# Canadian Financial Intelligence Platform

An end-to-end financial analytics platform that collects, transforms, stores and visualizes Canadian financial market data using automated ETL pipelines, PostgreSQL and interactive business intelligence dashboards.

## Live Dashboard

[Explore the Live Dashboard](https://zeelkumar-financial-intelligence.streamlit.app/)

[![ETL Pipeline](https://github.com/Zeelkumar/canadian-financial-intelligence-platform/actions/workflows/financial-etl.yml/badge.svg)](https://github.com/Zeelkumar/canadian-financial-intelligence-platform/actions/workflows/financial-etl.yml)

![Python](https://img.shields.io/badge/Python-3.11-3776AB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-4169E1)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B)
![SQL](https://img.shields.io/badge/SQL-Advanced-orange)
![License](https://img.shields.io/badge/License-MIT-green)

## Project Overview

This project provides a centralized platform for monitoring Canadian financial indicators, analyzing historical market trends and evaluating currency risk.

The platform retrieves financial data directly from the Bank of Canada API, applies automated data quality checks, loads validated observations into a cloud-hosted PostgreSQL database and presents analytical insights through an interactive Streamlit dashboard.

The project demonstrates the complete data analytics lifecycle, from data acquisition and transformation to database design, business intelligence, automation and public deployment.

## Key Project Metrics

| Metric | Result |
|---|---|
| Financial observations extracted | 12,513 |
| Financial indicators | 5 |
| Historical coverage | 2017 onward |
| Advanced SQL views | 7 |
| Interactive dashboard pages | 5 |
| Automated data quality tests | 6 |
| Observed data retention | 100% |
| Successful automated workflow duration | 46 seconds |
| Scheduled data refresh | Daily |

Metrics reflect recorded pipeline executions and may change as new financial observations become available.

## Business Objectives

- Monitor Canadian monetary policy and financial market movements.
- Analyze historical exchange rate trends.
- Evaluate currency volatility and historical market risk.
- Compare interest rates and government bond yields.
- Track monthly and annual financial performance.
- Automate financial data collection and reporting.
- Monitor data quality, coverage and pipeline execution.

## System Architecture

```mermaid
flowchart TD
    A[Bank of Canada Valet API] --> B[Python Data Extraction]
    B --> C[Data Transformation]
    C --> D[Data Quality Validation]
    D --> E[PostgreSQL Data Warehouse]
    E --> F[Advanced SQL Analytics Views]
    F --> G[Streamlit and Plotly Dashboard]
    H[GitHub Actions Scheduler] --> B
    D --> I[Data Quality Report]
    E --> J[ETL Audit Table]
    J --> G
```

## Dashboard Features

### 1. Executive Overview

Provides a consolidated view of the latest financial indicators, exchange rates, interest rates and government bond yields.

- Financial KPI monitoring
- Historical trend visualization
- Interactive date filters
- CSV data export

![Executive Overview](assets/executive-overview.png)

### 2. Monetary Policy and Fixed Income

Analyzes Canadian monetary policy decisions and government bond yield movements.

- Overnight policy rate trends
- 10-year government bond yields
- Historical interest rate changes
- Basis point analysis
- Yield-policy rate spread

![Monetary Policy](assets/monetary-policy.png)

### 3. Currency Markets and Risk Analytics

Evaluates historical exchange rate movements and currency market variability.

- USD/CAD, EUR/CAD and GBP/CAD analysis
- 30-observation moving averages
- 90-observation moving averages
- Rolling annualized volatility
- Historical log return distributions

![Currency Markets](assets/currency-markets.png)

### 4. Historical Financial Analysis

Provides monthly and annual comparisons of financial indicators.

- Monthly financial summaries
- Annual average comparisons
- Year-over-year changes
- Historical minimum and maximum values
- Downloadable analytical datasets

![Historical Analysis](assets/historical-analysis.png)

### 5. Data Pipeline and Quality Monitoring

Tracks financial data coverage, data retention and ETL execution history.

- Warehouse observation counts
- Indicator-level data coverage
- Data freshness monitoring
- Raw and cleaned record counts
- Successful and failed execution auditing

![Pipeline Health](assets/pipeline-health.png)

## Data Sources

All financial observations are retrieved from the official Bank of Canada Valet API.

| Indicator | Series ID |
|---|---|
| USD/CAD Exchange Rate | FXUSDCAD |
| EUR/CAD Exchange Rate | FXEURCAD |
| GBP/CAD Exchange Rate | FXGBPCAD |
| Overnight Policy Interest Rate | V39079 |
| 10-Year Government Bond Yield | BD.CDN.10YR.DQ.YLD |

Source: [Bank of Canada Valet API](https://www.bankofcanada.ca/valet/docs)

The platform uses actual published financial observations rather than synthetic financial datasets.

## Technology Stack

| Technology | Application |
|---|---|
| Python | ETL development and data processing |
| Pandas and NumPy | Data transformation and validation |
| REST API | Financial data extraction |
| PostgreSQL | Cloud data warehouse |
| Supabase | Database hosting |
| SQLAlchemy | Database connectivity and loading |
| SQL | Advanced financial analytics |
| Streamlit | Interactive dashboard development |
| Plotly | Financial data visualization |
| GitHub Actions | Automated pipeline execution |
| Pytest | Automated data quality testing |
| Git and GitHub | Version control |

## Data Warehouse Design

The platform uses a dimensional star schema to organize financial observations and support analytical reporting.

```mermaid
erDiagram
    DIM_INDICATOR ||--o{ FACT_FINANCIAL_OBSERVATIONS : contains
    DIM_DATE ||--o{ FACT_FINANCIAL_OBSERVATIONS : records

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
        timestamp extracted_at
    }
```

An independent `etl_runs` table records pipeline execution status and data quality metrics.

## Advanced SQL Analytics

Seven reusable SQL views provide the analytical foundation for the dashboard.

| SQL View | Purpose |
|---|---|
| vw_financial_overview | Consolidated financial observations |
| vw_latest_indicators | Latest financial KPI values |
| vw_daily_changes | Observation-level financial changes |
| vw_rolling_averages | Rolling financial trends |
| vw_monthly_summary | Monthly financial reporting |
| vw_currency_volatility | Historical currency risk analysis |
| vw_annual_comparison | Annual performance comparisons |

SQL techniques implemented:

- Common Table Expressions (CTEs)
- Window functions
- ROW_NUMBER and LAG
- Rolling averages
- Conditional aggregations
- Standard deviation
- Year-over-year comparisons
- Primary and foreign key constraints
- PostgreSQL UPSERT operations

## Automated ETL Pipeline

The pipeline is scheduled through GitHub Actions to refresh financial observations daily.

### Extract

- Retrieve historical observations from the Bank of Canada API.
- Automatically retry temporary API failures.
- Preserve source metadata and extraction timestamps.

### Transform

- Standardize dates and numerical data types.
- Remove invalid and missing observations.
- Detect duplicate and conflicting records.
- Validate exchange rate values.
- Generate data quality reports.

### Load

- Populate dimension and fact tables.
- Perform bulk PostgreSQL UPSERT operations.
- Prevent duplicate financial observations.
- Preserve transaction integrity.
- Record ETL execution metrics.

## ETL Performance Optimization

The original database loading process experienced significant network overhead from repeated SQL executions.

The loading process was redesigned using multi-row PostgreSQL UPSERT statements with batches of 1,000 records.

| Execution Metric | Observed Duration |
|---|---:|
| Original calendar dimension loading | 244 seconds |
| Optimized complete GitHub Actions workflow | 46 seconds |
| Optimized workflow job | 41 seconds |

The optimized complete workflow finished in less time than the original calendar loading stage alone.

These measurements represent different execution scopes and are not a controlled like-for-like runtime benchmark.

## Automated Data Quality Testing

Six automated tests validate the transformation process:

- Clean dataset generation
- Invalid date detection
- Missing value handling
- Duplicate record removal
- Invalid exchange rate detection
- Conflicting duplicate detection

Tests run before scheduled database updates.

## Repository Structure

```text
canadian-financial-intelligence-platform/
├── .github/
│   └── workflows/
│       └── financial-etl.yml
├── .streamlit/
│   └── config.toml
├── assets/
├── dashboard/
│   └── app.py
├── data/
│   ├── raw/
│   └── processed/
├── sql/
│   ├── schema.sql
│   └── analysis.sql
├── src/
│   ├── analytics/
│   │   └── queries.py
│   ├── database/
│   │   └── connection.py
│   └── etl/
│       ├── extract.py
│       ├── transform.py
│       ├── load.py
│       └── pipeline.py
├── tests/
│   └── test_transform.py
├── .env.example
├── .gitignore
├── requirements.txt
├── LICENSE
└── README.md
```

## Local Installation

Clone the repository:

```bash
git clone https://github.com/Zeelkumar/canadian-financial-intelligence-platform.git
cd canadian-financial-intelligence-platform
```

Create a Python virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Create an environment configuration file:

```bash
cp .env.example .env
```

Configure your PostgreSQL connection details in the `.env` file.

Initialize the database by executing `sql/schema.sql` followed by `sql/analysis.sql` in PostgreSQL.

Run the automated tests:

```bash
python -m pytest tests/ -v
```

Execute the ETL pipeline:

```bash
python -m src.etl.pipeline
```

Launch the dashboard:

```bash
python -m streamlit run dashboard/app.py
```

Open `http://localhost:8501` in your browser.

## Security and Configuration

- Database credentials are excluded from version control.
- GitHub Actions uses encrypted repository secrets.
- PostgreSQL connections require SSL.
- Public dashboard deployment is designed to use a dedicated read-only database account.

## Analytical Assumptions and Limitations

- Financial observations follow their original publication frequency.
- Moving averages use observation counts rather than calendar days.
- Currency volatility uses 30 observed returns and a 252-trading-day annualization assumption.
- Partial-year averages are not directly comparable with full-year averages.
- The current pipeline performs a full historical refresh.
- Failed-run auditing requires database availability.
- Financial indicators are limited to the five implemented Bank of Canada series.

## Future Enhancements

- Integrate Statistics Canada inflation and unemployment data.
- Implement incremental data extraction.
- Add additional Canadian financial indicators.
- Introduce automated anomaly detection.
- Expand economic indicator correlation analysis.
- Improve pipeline performance benchmarking and monitoring.

## Skills Demonstrated

Data Analytics | Advanced SQL | Python | ETL Development | PostgreSQL | Data Warehousing | Business Intelligence | Financial Analytics | REST APIs | Data Quality | Dashboard Development | GitHub Actions | Automation | Cloud Deployment

## Author

**Zeelkumar Patel**

Data Analytics | Business Intelligence | Data Engineering

- [LinkedIn](https://www.linkedin.com/in/zeelkumar-patel-zp11113138)
- [GitHub](https://github.com/Zeelkumar)
- [Live Dashboard](https://zeelkumar-financial-intelligence.streamlit.app/)

## License

This project is available under the MIT License.

This platform is developed for educational and analytical purposes and does not provide financial or investment advice.
