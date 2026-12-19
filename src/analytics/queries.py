
import pandas as pd
from sqlalchemy import text


QUERIES = {
    "overview": """
        SELECT *
        FROM financial.vw_financial_overview
        ORDER BY date
    """,

    "latest": """
        SELECT *
        FROM financial.vw_latest_indicators
        ORDER BY category, indicator_name
    """,

    "daily_changes": """
        SELECT *
        FROM financial.vw_daily_changes
        ORDER BY date
    """,

    "rolling_averages": """
        SELECT *
        FROM financial.vw_rolling_averages
        ORDER BY date
    """,

    "monthly_summary": """
        SELECT *
        FROM financial.vw_monthly_summary
        ORDER BY month_start
    """,

    "volatility": """
        SELECT *
        FROM financial.vw_currency_volatility
        ORDER BY date
    """,

    "annual_comparison": """
        SELECT *
        FROM financial.vw_annual_comparison
        ORDER BY year
    """,

    "pipeline": """
        SELECT *
        FROM financial.etl_runs
        ORDER BY run_timestamp DESC, run_id DESC
    """,

    "warehouse_summary": """
        SELECT
            (SELECT COUNT(*)
             FROM financial.dim_indicator)
                AS total_indicators,

            (SELECT COUNT(*)
             FROM financial.dim_date)
                AS calendar_days,

            (SELECT COUNT(*)
             FROM financial.fact_financial_observations)
                AS total_observations,

            (SELECT COUNT(*)
             FROM financial.etl_runs
             WHERE status = 'SUCCESS')
                AS successful_etl_runs
    """,
}


def fetch_data(engine, query_name):
    """Retrieve data from an approved SQL query."""

    if query_name not in QUERIES:
        raise ValueError("Unknown query name")

    with engine.connect() as connection:
        df = pd.read_sql(
            text(QUERIES[query_name]),
            connection,
        )

    for column in [
        "date",
        "month_start",
        "previous_date",
        "first_observation_date",
        "last_observation_date",
    ]:
        if column in df.columns:
            df[column] = pd.to_datetime(df[column])

    return df
