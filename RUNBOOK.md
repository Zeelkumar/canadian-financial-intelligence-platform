cat > RUNBOOK.md <<'MD'
# Project Runbook

This guide describes how to install, reproduce, test,
operate and troubleshoot the Canadian Financial
Intelligence Platform.

## 1. Prerequisites

- Python 3.11
- Git
- Docker
- Internet access to the Bank of Canada Valet API
- PostgreSQL 16 for local integration testing
- Supabase account only if deploying to a cloud database

## 2. Clone the repository

```bash
git clone https://github.com/Zeelkumar/canadian-financial-intelligence-platform.git

cd canadian-financial-intelligence-platform
```

All commands should be executed from the repository root.

## 3. Configure the Python environment

Create and activate a virtual environment:

```bash
python3.11 -m venv .venv

source .venv/bin/activate
```

Install the locked dependencies:

```bash
python -m pip install --require-hashes -r requirements.txt

python -m pip check
```

Direct dependencies are maintained in requirements.in.
Resolved dependencies and package hashes are stored
in requirements.txt.

To regenerate the requirements lock using uv:

```bash
python -m pip install uv

python -m uv pip compile requirements.in \
  --universal \
  --python-version 3.11 \
  --generate-hashes \
  --output-file requirements.txt
```

Dependency updates should be tested before committing.

## 4. Run offline automated tests

```bash
python -m pytest -q
```

Offline tests do not require Bank of Canada API access
or a production database connection.

PostgreSQL integration tests are intentionally skipped
unless explicitly enabled.

## 5. Configure a local PostgreSQL database

Start an isolated PostgreSQL container:

```bash
docker run \
  --name financial-postgres-test \
  -e POSTGRES_USER=financial_test \
  -e POSTGRES_PASSWORD=local_test_only \
  -e POSTGRES_DB=financial_test \
  -p 127.0.0.1:5433:5432 \
  -d postgres:16
```

If the container already exists, start it instead:

```bash
docker start financial-postgres-test
```

Verify database readiness:

```bash
docker exec financial-postgres-test \
pg_isready -U financial_test -d financial_test
```

The database credentials above are intended only for
disposable local development and testing.

## 6. Initialize the database

Create tables, constraints, indexes and audit columns:

```bash
docker exec -i financial-postgres-test \
psql -U financial_test -d financial_test \
-v ON_ERROR_STOP=1 \
--single-transaction < sql/schema.sql
```

Create analytical SQL views:

```bash
docker exec -i financial-postgres-test \
psql -U financial_test -d financial_test \
-v ON_ERROR_STOP=1 \
--single-transaction < sql/analysis.sql
```

Run PostgreSQL integration tests:

```bash
RUN_SQL_INTEGRATION=1 python -m pytest -v
```

Integration tests use synthetic observations inside
transactions that are rolled back after testing.

Never configure these tests to use a production database.

## 7. Reproduce the financial ETL pipeline

The pipeline retrieves historical observations from
the Bank of Canada Valet API beginning January 1, 2017.

Run the complete pipeline against the local database:

```bash
env DB_HOST=127.0.0.1 \
DB_PORT=5433 \
DB_NAME=financial_test \
DB_USER=financial_test \
DB_PASSWORD=local_test_only \
DB_SSLMODE=disable \
python -m src.etl.pipeline
```

The pipeline performs:

1. API extraction
2. JSON response validation
3. Financial data transformation
4. Data quality reconciliation
5. Historical coverage and freshness checks
6. Transactional PostgreSQL loading
7. ETL execution auditing

The resulting dataset may differ from historical
documented results because Bank of Canada observations
can be updated or revised.

## 8. Independent ETL stages

The extraction stage can be executed separately:

```bash
python -m src.etl.extract
```

Transform downloaded raw observations:

```bash
python -m src.etl.transform
```

Inspect the generated quality report:

```bash
cat data/processed/data_quality_report.json
```

Load the validated dataset into the local database:

```bash
env DB_HOST=127.0.0.1 \
DB_PORT=5433 \
DB_NAME=financial_test \
DB_USER=financial_test \
DB_PASSWORD=local_test_only \
DB_SSLMODE=disable \
python -m src.etl.load
```

Generated outputs are excluded from version control.

| Output | Location |
|---|---|
| Raw API responses | data/raw/ |
| Validated financial observations | data/processed/financial_data.csv |
| Data quality report | data/processed/data_quality_report.json |
| ETL logs | logs/etl.log |

## 9. Launch the Streamlit dashboard

```bash
env DB_HOST=127.0.0.1 \
DB_PORT=5433 \
DB_NAME=financial_test \
DB_USER=financial_test \
DB_PASSWORD=local_test_only \
DB_SSLMODE=disable \
python -m streamlit run dashboard/app.py
```

Open:

http://localhost:8501

The dashboard provides five analytical pages:

- Executive Overview
- Monetary Policy
- Currency Markets
- Historical Analysis
- Pipeline Health

The dashboard caches database queries for ten minutes.
Use the refresh button to clear cached query results.

## 10. Reproduce business findings

Execute the read-only business analysis queries:

```bash
docker exec -i financial-postgres-test \
psql -U financial_test -d financial_test \
-v ON_ERROR_STOP=1 < sql/insights.sql
```

The analysis covers monetary policy changes, currency
performance, annualized volatility, historical data
coverage and matched bond-policy spreads.

Historical findings and calculation limitations are
documented in VALIDATION.md.

## 11. Cloud database configuration

For Supabase deployment, configure local environment
variables using .env.example as a reference.

```bash
cp -n .env.example .env
```

Required configuration:

- DB_HOST
- DB_PORT
- DB_NAME
- DB_USER
- DB_PASSWORD

Keep credentials private and never commit .env files.

Remote PostgreSQL connections require SSL. Disabling
SSL is permitted only for local loopback connections.

Use least-privilege database roles where possible,
including a read-only role for dashboard access.

## 12. GitHub Actions

The repository contains two workflows.

### Financial Platform CI

- Runs on configured pushes and pull requests
- Installs locked dependencies
- Checks Python syntax
- Runs offline tests
- Creates a temporary PostgreSQL service
- Executes the SQL schema and views
- Runs PostgreSQL integration tests
- Uploads test results

The CI workflow does not require Supabase credentials.

### Canadian Financial ETL Pipeline

- Scheduled daily at 23:30 UTC
- Supports manual execution from main
- Runs data quality tests
- Executes the financial ETL pipeline
- Uploads the generated data quality report

Cloud credentials must be stored as GitHub Actions secrets.

## 13. Production deployment

Before deploying changes:

1. Verify local tests and GitHub Actions results.
2. Review database schema changes.
3. Back up the production database.
4. Apply required additive schema migrations.
5. Apply compatible analytical SQL view changes.
6. Merge the approved pull request.
7. Verify the Streamlit deployment.
8. Trigger and verify a production ETL execution.
9. Inspect observation freshness and audit history.

Do not deploy updated loading code before the required
database schema is available.

## 14. Troubleshooting

| Problem | Recommended check |
|---|---|
| Database connection failure | Verify host, port, credentials and SSL |
| Docker unavailable | Start Docker Desktop |
| PostgreSQL tests skipped | Set RUN_SQL_INTEGRATION=1 |
| Missing raw files | Run the extraction stage |
| Historical validation failure | Inspect source coverage and freshness |
| Duplicate observations | Review series_id and date keys |
| Loading failure | Inspect quality report and ETL logs |
| Stale dashboard values | Check latest observation dates and refresh |
| Failed scheduled workflow | Inspect GitHub Actions execution logs |
| Dependency conflict | Reinstall in a clean virtual environment |

A failed audit record may not be available when the
database itself is unreachable.

## 15. Stop local services

Stop Streamlit using Ctrl+C.

Stop the local PostgreSQL container:

```bash
docker stop financial-postgres-test
```

Restart the container when needed. Stopping the container
does not delete its stored observations.

## 16. Additional documentation

- README.md: Project overview and business findings
- VALIDATION.md: Data quality and analytical validation
- sql/insights.sql: Reproducible financial analysis
- requirements.in: Direct project dependencies
- requirements.txt: Locked project dependencies

MD