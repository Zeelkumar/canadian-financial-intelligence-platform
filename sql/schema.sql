
CREATE SCHEMA IF NOT EXISTS financial;

-- Indicator dimension table
CREATE TABLE IF NOT EXISTS financial.dim_indicator (
    series_id VARCHAR(50) PRIMARY KEY,
    indicator_name VARCHAR(150) NOT NULL,
    category VARCHAR(100) NOT NULL,
    unit VARCHAR(50) NOT NULL,
    source VARCHAR(100) NOT NULL
);

-- Calendar dimension table
CREATE TABLE IF NOT EXISTS financial.dim_date (
    date DATE PRIMARY KEY,
    year INTEGER NOT NULL,
    quarter INTEGER NOT NULL,
    month INTEGER NOT NULL,
    day_of_week INTEGER NOT NULL,
    CHECK (quarter BETWEEN 1 AND 4),
    CHECK (month BETWEEN 1 AND 12),
    CHECK (day_of_week BETWEEN 1 AND 7)
);

-- Financial observations fact table
CREATE TABLE IF NOT EXISTS financial.fact_financial_observations (
    series_id VARCHAR(50) NOT NULL,
    date DATE NOT NULL,
    value NUMERIC(18, 8) NOT NULL,
    extracted_at TIMESTAMPTZ NOT NULL,

    PRIMARY KEY (series_id, date),

    FOREIGN KEY (series_id)
        REFERENCES financial.dim_indicator(series_id),

    FOREIGN KEY (date)
        REFERENCES financial.dim_date(date)
);

-- ETL audit table
CREATE TABLE IF NOT EXISTS financial.etl_runs (
    run_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_timestamp TIMESTAMPTZ DEFAULT NOW(),
    raw_records INTEGER,
    clean_records INTEGER,
    records_removed INTEGER,
    retention_pct NUMERIC(5, 2),
    status VARCHAR(20) NOT NULL
);

-- Index for faster date-based analysis
CREATE INDEX IF NOT EXISTS idx_financial_date
ON financial.fact_financial_observations(date);



-- ETL monitoring enhancements
ALTER TABLE financial.etl_runs
    ADD COLUMN IF NOT EXISTS started_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS duration_seconds NUMERIC(12, 3),
    ADD COLUMN IF NOT EXISTS failure_stage VARCHAR(30),
    ADD COLUMN IF NOT EXISTS error_type VARCHAR(100),
    ADD COLUMN IF NOT EXISTS attempted_fact_rows INTEGER,
    ADD COLUMN IF NOT EXISTS affected_fact_rows INTEGER,
    ADD COLUMN IF NOT EXISTS skipped_fact_rows INTEGER,
    ADD COLUMN IF NOT EXISTS records_by_indicator JSONB,
    ADD COLUMN IF NOT EXISTS coverage_status VARCHAR(20);
