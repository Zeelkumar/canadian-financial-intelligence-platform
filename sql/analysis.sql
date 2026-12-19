
-- =====================================================
-- CANADIAN FINANCIAL INTELLIGENCE PLATFORM
-- Advanced SQL Analytics Layer
-- =====================================================


-- 1. FINANCIAL OVERVIEW
-- Combine fact and dimension tables

CREATE OR REPLACE VIEW financial.vw_financial_overview AS
SELECT
    f.date,
    f.series_id,
    i.indicator_name,
    i.category,
    i.unit,
    i.source,
    f.value,
    d.year,
    d.quarter,
    d.month,
    d.day_of_week,
    f.extracted_at
FROM financial.fact_financial_observations f
JOIN financial.dim_indicator i
    ON f.series_id = i.series_id
JOIN financial.dim_date d
    ON f.date = d.date;


-- 2. LATEST FINANCIAL INDICATORS
-- Retrieve the most recent observation for each series

CREATE OR REPLACE VIEW financial.vw_latest_indicators AS
WITH ranked_data AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY series_id
            ORDER BY date DESC
        ) AS row_num
    FROM financial.vw_financial_overview
)
SELECT
    series_id,
    indicator_name,
    category,
    date,
    value,
    unit,
    source,
    extracted_at,

    CURRENT_DATE - date AS days_since_observation,

    CASE
        WHEN date > CURRENT_DATE THEN 'Invalid future date'
        WHEN CURRENT_DATE - date > 10 THEN 'Stale'
        WHEN CURRENT_DATE - date > 5 THEN 'Warning'
        ELSE 'Current'
    END AS freshness_status

FROM ranked_data
WHERE row_num = 1;


-- 3. DAILY FINANCIAL CHANGES
-- Compare each observation with its previous observation

CREATE OR REPLACE VIEW financial.vw_daily_changes AS
WITH previous_values AS (
    SELECT
        date,
        series_id,
        indicator_name,
        category,
        unit,
        value,
        LAG(value) OVER (
            PARTITION BY series_id
            ORDER BY date
        ) AS previous_value,
        LAG(date) OVER (
            PARTITION BY series_id
            ORDER BY date
        ) AS previous_date
    FROM financial.vw_financial_overview
)
SELECT
    *,
    ROUND(value - previous_value, 6)
        AS absolute_change,

    ROUND(
        100.0 * (value - previous_value)
        / NULLIF(previous_value, 0),
        4
    ) AS percentage_change,

    CASE
        WHEN unit = 'Percent'
        THEN ROUND(
            (value - previous_value) * 100,
            2
        )
    END AS change_basis_points,

    date - previous_date AS observation_gap_days,

    CASE
        WHEN category <> 'Currency Markets' THEN NULL
        WHEN previous_value IS NULL THEN NULL
        WHEN value > previous_value THEN 'CAD weakened'
        WHEN value < previous_value THEN 'CAD strengthened'
        ELSE 'Unchanged'
    END AS cad_direction

FROM previous_values;


-- 4. ROLLING FINANCIAL TRENDS
-- 30 and 90 observation moving averages

CREATE OR REPLACE VIEW financial.vw_rolling_averages AS
WITH rolling_data AS (
    SELECT
        date,
        series_id,
        indicator_name,
        category,
        unit,
        value,

        AVG(value) OVER w30 AS average_30,
        AVG(value) OVER w90 AS average_90,

        COUNT(value) OVER w30 AS count_30,
        COUNT(value) OVER w90 AS count_90

    FROM financial.vw_financial_overview

    WINDOW
        w30 AS (
            PARTITION BY series_id
            ORDER BY date
            ROWS BETWEEN 29 PRECEDING AND CURRENT ROW
        ),
        w90 AS (
            PARTITION BY series_id
            ORDER BY date
            ROWS BETWEEN 89 PRECEDING AND CURRENT ROW
        )
)
SELECT
    date,
    series_id,
    indicator_name,
    category,
    unit,
    value,

    CASE
        WHEN count_30 = 30
        THEN ROUND(average_30, 6)
    END AS moving_avg_30,

    CASE
        WHEN count_90 = 90
        THEN ROUND(average_90, 6)
    END AS moving_avg_90,

    count_30 AS window_count_30,
    count_90 AS window_count_90

FROM rolling_data;


-- 5. MONTHLY FINANCIAL SUMMARY

CREATE OR REPLACE VIEW financial.vw_monthly_summary AS
SELECT
    DATE_TRUNC('month', date)::date
        AS month_start,

    series_id,
    indicator_name,
    category,
    unit,

    COUNT(*) AS observation_count,

    ROUND(AVG(value), 6) AS average_value,

    ROUND(MIN(value), 6) AS minimum_value,

    ROUND(MAX(value), 6) AS maximum_value,

    ROUND(STDDEV_SAMP(value), 6)
        AS standard_deviation,

    MIN(date) AS first_observation_date,
    MAX(date) AS last_observation_date,

    CASE
        WHEN DATE_TRUNC('month', date)::date
             >= DATE_TRUNC('month', CURRENT_DATE)::date
        THEN 'Partial month'
        ELSE 'Historical month'
    END AS month_status

FROM financial.vw_financial_overview

GROUP BY
    DATE_TRUNC('month', date)::date,
    series_id,
    indicator_name,
    category,
    unit;


-- 6. CURRENCY VOLATILITY
-- Annualized volatility using log returns

CREATE OR REPLACE VIEW financial.vw_currency_volatility AS
WITH currency_returns AS (
    SELECT
        date,
        series_id,
        indicator_name,
        value,

        LN(
            value / NULLIF(
                LAG(value) OVER (
                    PARTITION BY series_id
                    ORDER BY date
                ),
                0
            )
        ) AS log_return,

        LAG(date) OVER (
            PARTITION BY series_id
            ORDER BY date
        ) AS previous_date

    FROM financial.vw_financial_overview
    WHERE category = 'Currency Markets'
      AND value > 0
),
rolling_risk AS (
    SELECT
        *,
        STDDEV_SAMP(log_return) OVER (
            PARTITION BY series_id
            ORDER BY date
            ROWS BETWEEN 29 PRECEDING
            AND CURRENT ROW
        ) AS rolling_volatility,

        COUNT(log_return) OVER (
            PARTITION BY series_id
            ORDER BY date
            ROWS BETWEEN 29 PRECEDING
            AND CURRENT ROW
        ) AS return_count

    FROM currency_returns
)
SELECT
    date,
    series_id,
    indicator_name,
    value,

    ROUND(log_return * 100, 6)
        AS daily_log_return_pct,

    CASE
    WHEN return_count = 30
    THEN ROUND(
        (rolling_volatility * SQRT(252) * 100)::NUMERIC,
        4
    )
END AS annualized_volatility_pct,

    return_count AS rolling_return_count,

    date - previous_date AS observation_gap_days

FROM rolling_risk;


-- 7. ANNUAL FINANCIAL COMPARISON
-- Compare completed and partial calendar years

CREATE OR REPLACE VIEW financial.vw_annual_comparison AS
WITH annual_data AS (
    SELECT
        year,
        series_id,
        indicator_name,
        category,
        unit,

        COUNT(*) AS observation_count,

        ROUND(AVG(value), 6)
            AS annual_average,

        ROUND(MIN(value), 6)
            AS annual_minimum,

        ROUND(MAX(value), 6)
            AS annual_maximum

    FROM financial.vw_financial_overview

    GROUP BY
        year,
        series_id,
        indicator_name,
        category,
        unit
),
annual_changes AS (
    SELECT
        *,
        LAG(annual_average) OVER (
            PARTITION BY series_id
            ORDER BY year
        ) AS previous_year_average,

        LAG(year) OVER (
            PARTITION BY series_id
            ORDER BY year
        ) AS previous_year

    FROM annual_data
)
SELECT
    *,
    CASE
        WHEN previous_year = year - 1
         AND year < EXTRACT(YEAR FROM CURRENT_DATE)
        THEN ROUND(
            annual_average - previous_year_average,
            6
        )
    END AS annual_absolute_change,

    CASE
        WHEN previous_year = year - 1
         AND year < EXTRACT(YEAR FROM CURRENT_DATE)
        THEN ROUND(
            100.0 *
            (annual_average - previous_year_average)
            / NULLIF(previous_year_average, 0),
            4
        )
    END AS year_over_year_change_pct,

    CASE
        WHEN year >= EXTRACT(YEAR FROM CURRENT_DATE)
        THEN 'Partial year'
        ELSE 'Historical year'
    END AS year_status

FROM annual_changes;
