-- Canadian Financial Intelligence Platform
-- Reproducible financial business insights

\pset pager off

BEGIN READ ONLY;

-- 1. Historical dataset coverage

\echo '1. DATASET COVERAGE'

SELECT
    series_id,
    indicator_name,
    COUNT(*) AS observations,
    MIN(date) AS first_observation,
    MAX(date) AS latest_observation,
    ROUND(MIN(value), 4) AS minimum_value,
    ROUND(MAX(value), 4) AS maximum_value,
    ROUND(AVG(value), 4) AS average_value
FROM financial.vw_financial_overview
GROUP BY series_id, indicator_name
ORDER BY series_id;


-- 2. Latest available observations

\echo '2. LATEST FINANCIAL INDICATORS'

SELECT
    indicator_name,
    date,
    ROUND(value, 4) AS latest_value,
    unit
FROM financial.vw_latest_indicators
ORDER BY category, indicator_name;


-- 3. Historical policy rate movements

\echo '3. MONETARY POLICY CHANGES'

SELECT
    EXTRACT(YEAR FROM date)::INTEGER AS year,

    COUNT(*) FILTER (
        WHERE absolute_change > 0
    ) AS rate_increases,

    COUNT(*) FILTER (
        WHERE absolute_change < 0
    ) AS rate_decreases,

    SUM(change_basis_points) AS net_change_bps

FROM financial.vw_daily_changes
WHERE series_id = 'V39079'
GROUP BY EXTRACT(YEAR FROM date)
ORDER BY year;


-- 4. Historical policy rate extremes

\echo '4. POLICY RATE HISTORICAL EXTREMES'

WITH policy AS (
    SELECT date, value
    FROM financial.vw_financial_overview
    WHERE series_id = 'V39079'
)
SELECT
    MIN(value) AS lowest_policy_rate,

    MAX(value) AS highest_policy_rate,

    ROUND(
        (MAX(value) - MIN(value)) * 100,
        2
    ) AS historical_range_bps

FROM policy;


-- 5. Currency performance
-- Use observation dates shared by all three currencies.

\echo '5. COMPARABLE CURRENCY PERFORMANCE'

WITH common_dates AS (
    SELECT date
    FROM financial.vw_financial_overview
    WHERE category = 'Currency Markets'
    GROUP BY date
    HAVING COUNT(DISTINCT series_id) = 3
),
ranked AS (
    SELECT
        f.*,

        ROW_NUMBER() OVER (
            PARTITION BY series_id
            ORDER BY f.date
        ) AS first_rank,

        ROW_NUMBER() OVER (
            PARTITION BY series_id
            ORDER BY f.date DESC
        ) AS last_rank

    FROM financial.vw_financial_overview f
    JOIN common_dates d ON f.date = d.date
    WHERE category = 'Currency Markets'
),
endpoints AS (
    SELECT
        series_id,
        indicator_name,

        MAX(date) FILTER (
            WHERE first_rank = 1
        ) AS start_date,

        MAX(date) FILTER (
            WHERE last_rank = 1
        ) AS end_date,

        MAX(value) FILTER (
            WHERE first_rank = 1
        ) AS starting_rate,

        MAX(value) FILTER (
            WHERE last_rank = 1
        ) AS ending_rate

    FROM ranked
    GROUP BY series_id, indicator_name
)
SELECT
    *,
    ROUND(
        100.0 * (ending_rate - starting_rate)
        / NULLIF(starting_rate, 0),
        2
    ) AS exchange_rate_change_pct,

    CASE
        WHEN ending_rate > starting_rate
        THEN 'CAD weakened'
        WHEN ending_rate < starting_rate
        THEN 'CAD strengthened'
        ELSE 'Unchanged'
    END AS cad_direction

FROM endpoints
ORDER BY series_id;


-- 6. Comparable currency volatility
-- Calculate returns using common observation dates.

\echo '6. CURRENCY VOLATILITY COMPARISON'

WITH common_dates AS (
    SELECT date
    FROM financial.vw_financial_overview
    WHERE category = 'Currency Markets'
    GROUP BY date
    HAVING COUNT(DISTINCT series_id) = 3
),
aligned AS (
    SELECT
        f.date,
        f.series_id,
        f.indicator_name,
        f.value
    FROM financial.vw_financial_overview f
    JOIN common_dates d ON f.date = d.date
    WHERE f.category = 'Currency Markets'
),
returns AS (
    SELECT
        *,
        LN(
            value / NULLIF(
                LAG(value) OVER (
                    PARTITION BY series_id
                    ORDER BY date
                ),
                0
            )
        ) AS log_return
    FROM aligned
)
SELECT
    indicator_name,

    MIN(date) FILTER (
        WHERE log_return IS NOT NULL
    ) AS first_return_date,

    MAX(date) AS latest_return_date,

    COUNT(log_return) AS return_count,

    ROUND(
        (
            STDDEV_SAMP(log_return)
            * SQRT(252) * 100
        )::NUMERIC,
        4
    ) AS annualized_volatility_pct

FROM returns
GROUP BY indicator_name
ORDER BY annualized_volatility_pct DESC;


-- 7. Maximum rolling currency volatility

\echo '7. PEAK ROLLING VOLATILITY'

WITH ranked AS (
    SELECT
        series_id,
        indicator_name,
        date,
        annualized_volatility_pct,

        ROW_NUMBER() OVER (
            PARTITION BY series_id
            ORDER BY annualized_volatility_pct DESC,
                     date
        ) AS ranking

    FROM financial.vw_currency_volatility
    WHERE annualized_volatility_pct IS NOT NULL
)
SELECT
    indicator_name,
    date AS peak_volatility_date,
    annualized_volatility_pct
FROM ranked
WHERE ranking = 1
ORDER BY annualized_volatility_pct DESC;


-- 8. Bond yield versus policy rate
-- Compare only matching observation dates.

\echo '8. BOND YIELD AND POLICY RATE SPREAD'

WITH matched AS (
    SELECT
        p.date,
        p.value AS policy_rate,
        b.value AS bond_yield,

        (b.value - p.value) * 100
            AS spread_bps

    FROM financial.vw_financial_overview p
    JOIN financial.vw_financial_overview b
        ON p.date = b.date

    WHERE p.series_id = 'V39079'
      AND b.series_id = 'BD.CDN.10YR.DQ.YLD'
)
SELECT
    COUNT(*) AS matched_observations,
    MIN(date) AS first_date,
    MAX(date) AS last_date,

    ROUND(AVG(spread_bps), 2) AS average_spread_bps,

    ROUND(MIN(spread_bps), 2) AS minimum_spread_bps,

    ROUND(MAX(spread_bps), 2) AS maximum_spread_bps,

    COUNT(*) FILTER (
        WHERE spread_bps < 0
    ) AS observations_with_negative_spread

FROM matched;


-- 9. Latest matched bond-policy spread

\echo '9. LATEST MATCHED INTEREST RATE SPREAD'

SELECT
    p.date,
    p.value AS policy_rate,
    b.value AS bond_yield,

    ROUND(
        (b.value - p.value) * 100,
        2
    ) AS spread_bps

FROM financial.vw_financial_overview p
JOIN financial.vw_financial_overview b
    ON p.date = b.date

WHERE p.series_id = 'V39079'
  AND b.series_id = 'BD.CDN.10YR.DQ.YLD'

ORDER BY p.date DESC
LIMIT 1;

COMMIT;
