
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from src.database.connection import get_engine
from src.analytics.queries import fetch_data


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Canadian Financial Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

COLORS = [
    "#159A80",
    "#3765A3",
    "#D69E36",
    "#805AD5",
    "#D65A6F",
]

st.markdown("""
<style>
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
        max-width: 1500px;
    }

    [data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #DEE6EF;
        border-radius: 12px;
        padding: 18px;
    }

    [data-testid="stMetricValue"] {
        color: #172B4D;
    }

    [data-testid="stMetricLabel"] {
        color: #52657D;
    }

    h1, h2, h3 {
        letter-spacing: -0.5px;
    }
</style>
""", unsafe_allow_html=True)


# --------------------------------------------------
# DATABASE CONNECTION AND CACHING
# --------------------------------------------------

@st.cache_resource
def database_engine():
    return get_engine()


@st.cache_data(ttl=600, show_spinner=False)
def cached_query(query_name):
    return fetch_data(
        database_engine(),
        query_name,
    )


def load_data(query_name):
    try:
        return cached_query(query_name)
    except Exception:
        st.error(
            "Financial data could not be retrieved. "
            "Please refresh and try again."
        )
        st.stop()


try:
    overview = load_data("overview")
    latest = load_data("latest")
    warehouse = load_data("warehouse_summary")

except Exception:
    st.error(
        "Unable to connect to the financial database. "
        "Please verify the database configuration."
    )
    st.stop()


if overview.empty:
    st.warning("No financial observations available.")
    st.stop()


# --------------------------------------------------
# SIDEBAR
# --------------------------------------------------

with st.sidebar:

    st.title("Financial Intelligence")

    st.caption(
        "Canadian Economic & Market Analytics"
    )

    st.divider()

    page = st.radio(
        "Navigation",
        [
            "Executive Overview",
            "Monetary Policy",
            "Currency Markets",
            "Historical Analysis",
            "Pipeline Health",
        ],
    )

    st.divider()

    min_date = overview["date"].min().date()
    max_date = overview["date"].max().date()

    date_range = st.date_input(
        "Analysis date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )

    if st.button(
        "Refresh database data",
        use_container_width=True,
    ):
        st.cache_data.clear()
        st.rerun()

    st.divider()

    st.markdown("**Data source**")

    st.markdown(
        "[Bank of Canada Valet API]"
        "(https://www.bankofcanada.ca/valet/docs)"
    )

    st.caption(
        "Python ETL · PostgreSQL · Plotly"
    )

    st.markdown("**Developed by Zeelkumar Patel**")

    st.markdown(
        "[GitHub Repository]"
        "(https://github.com/Zeelkumar/"
        "canadian-financial-intelligence-platform)"
    )


if not isinstance(date_range, (tuple, list)) or len(date_range) != 2:
    st.info("Please select a start and end date.")
    st.stop()


start_date = pd.Timestamp(date_range[0])
end_date = pd.Timestamp(date_range[1])


def filter_dates(df, column="date"):
    return df.loc[
        df[column].between(start_date, end_date)
    ].copy()


filtered = filter_dates(overview)

if filtered.empty and page != "Pipeline Health":
    st.info(
        "No financial observations are available "
        "for the selected date range. "
        "Please select a different period."
    )
    st.stop()


# --------------------------------------------------
# CHART AND KPI HELPERS
# --------------------------------------------------

def display_chart(fig):

    fig.update_layout(
        template="plotly_white",
        colorway=COLORS,
        height=400,
        margin=dict(l=20, r=20, t=65, b=20),
        legend_title_text="",
        font=dict(
            family="Arial",
            color="#172B4D",
        ),
        hovermode="x unified",
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        config={"displaylogo": False},
    )


def line_chart(
    data,
    x,
    y,
    title,
    color=None,
    y_label=None,
):

    fig = px.line(
        data.sort_values(x),
        x=x,
        y=y,
        color=color,
        title=title,
        color_discrete_sequence=COLORS,
        labels={
            x: "Date",
            y: y_label or y,
        },
    )

    fig.update_traces(line_width=2)

    return fig


def metric_for_series(series_id, label):

    row = latest.loc[
        latest["series_id"] == series_id
    ]

    if row.empty:
        st.metric(label, "N/A")
        return

    row = row.iloc[0]

    if row["unit"] == "Percent":
        value = f"{row['value']:.2f}%"
    else:
        value = f"{row['value']:.4f}"

    st.metric(label, value)

    st.caption(
        f"As of {row['date']:%b %d, %Y}"
    )

    today = (
        pd.Timestamp.now(tz="UTC")
        .tz_localize(None)
        .normalize()
    )

    age = (
        today - pd.Timestamp(row["date"]).normalize()
    ).days

    if age < 0:
        st.error("Invalid future observation")
    elif age > 10:
        st.error(f"Stale data: {age} days old")
    elif age > 5:
        st.warning(f"Data is {age} days old")


def download_table(data, filename):

    st.download_button(
        "Download CSV",
        data=data.to_csv(index=False),
        file_name=filename,
        mime="text/csv",
    )


# --------------------------------------------------
# HEADER
# --------------------------------------------------

st.title("Canadian Financial Intelligence")

st.markdown(
    "An interactive platform for monitoring Canadian "
    "interest rates, currency markets, bond yields "
    "and financial data quality."
)

st.caption(
    f"Selected analysis period: "
    f"{start_date:%b %d, %Y} — "
    f"{end_date:%b %d, %Y}"
)

st.divider()


# --------------------------------------------------
# PAGE 1: EXECUTIVE OVERVIEW
# --------------------------------------------------

if page == "Executive Overview":

    st.header("Executive Overview")

    st.caption(
        "Latest available observations across all dates. "
        "Historical charts follow the selected date range."
    )

    k1, k2, k3, k4, k5 = st.columns(5)

    with k1:
        metric_for_series(
            "V39079", "Policy Rate"
        )

    with k2:
        metric_for_series(
            "FXUSDCAD", "USD/CAD"
        )

    with k3:
        metric_for_series(
            "FXEURCAD", "EUR/CAD"
        )

    with k4:
        metric_for_series(
            "FXGBPCAD", "GBP/CAD"
        )

    with k5:
        metric_for_series(
            "BD.CDN.10YR.DQ.YLD",
            "10-Year Yield",
        )

    st.divider()

    left, right = st.columns(2)

    with left:

        currencies = filtered.loc[
            filtered["category"] == "Currency Markets"
        ]

        display_chart(
            line_chart(
                currencies,
                "date",
                "value",
                "Currency Exchange Rate Trends",
                color="indicator_name",
                y_label="CAD per foreign currency",
            )
        )

    with right:

        rates = filtered.loc[
            filtered["unit"] == "Percent"
        ]

        display_chart(
            line_chart(
                rates,
                "date",
                "value",
                "Interest Rates and Bond Yields",
                color="indicator_name",
                y_label="Rate (%)",
            )
        )

    st.subheader("Latest Financial Observations")

    st.dataframe(
        latest[
            [
                "indicator_name",
                "date",
                "value",
                "unit",
                "source",
            ]
        ],
        hide_index=True,
        use_container_width=True,
    )

    download_table(
        filtered,
        "canadian_financial_observations.csv",
    )


# --------------------------------------------------
# PAGE 2: MONETARY POLICY
# --------------------------------------------------

elif page == "Monetary Policy":

    st.header("Monetary Policy & Fixed Income")

    c1, c2 = st.columns(2)

    with c1:
        metric_for_series(
            "V39079", "Overnight Policy Rate"
        )

    with c2:
        metric_for_series(
            "BD.CDN.10YR.DQ.YLD",
            "10-Year Government Bond Yield",
        )

    rates = filtered.loc[
        filtered["unit"] == "Percent"
    ]

    display_chart(
        line_chart(
            rates,
            "date",
            "value",
            "Monetary Policy and Bond Yield Trends",
            color="indicator_name",
            y_label="Rate (%)",
        )
    )

    changes = filter_dates(
        load_data("daily_changes")
    )

    policy_changes = changes.loc[
        (changes["series_id"] == "V39079")
        & changes["absolute_change"].notna()
        & (changes["absolute_change"] != 0)
    ].copy()

    policy_changes["direction"] = (
        policy_changes["absolute_change"]
        .apply(
            lambda value:
            "Rate Increase"
            if value > 0
            else "Rate Decrease"
        )
    )

    fig = px.bar(
        policy_changes,
        x="date",
        y="change_basis_points",
        color="direction",
        title="Observed Policy Rate Changes",
        color_discrete_map={
            "Rate Increase": "#D65A6F",
            "Rate Decrease": "#159A80",
        },
        labels={
            "change_basis_points": "Change (bps)",
            "date": "Date",
        },
    )

    display_chart(fig)

    # Compare rates only on matching dates
    spread = rates.pivot(
        index="date",
        columns="series_id",
        values="value",
    )

    required = {
        "V39079",
        "BD.CDN.10YR.DQ.YLD",
    }

    if required.issubset(spread.columns):

        spread = spread.dropna(
            subset=list(required)
        ).copy()

        spread["spread_bps"] = (
            (
                spread["BD.CDN.10YR.DQ.YLD"]
                - spread["V39079"]
            ) * 100
        )

        spread = spread.reset_index()

        display_chart(
            line_chart(
                spread,
                "date",
                "spread_bps",
                "10-Year Yield minus Policy Rate",
                y_label="Spread (basis points)",
            )
        )

    st.subheader("Policy Rate Change History")

    st.dataframe(
        policy_changes[
            [
                "date",
                "previous_value",
                "value",
                "change_basis_points",
                "direction",
            ]
        ].sort_values("date", ascending=False),
        hide_index=True,
        use_container_width=True,
    )

    st.caption(
        "One basis point equals 0.01 percentage points. "
        "The yield-policy spread is not the same as "
        "a traditional government bond yield-curve spread."
    )


# --------------------------------------------------
# PAGE 3: CURRENCY MARKETS
# --------------------------------------------------

elif page == "Currency Markets":

    st.header("Currency Markets & Risk Analytics")

    selected_currency = st.selectbox(
        "Select currency",
        ["FXUSDCAD", "FXEURCAD", "FXGBPCAD"],
        format_func=lambda value: {
            "FXUSDCAD": "USD/CAD",
            "FXEURCAD": "EUR/CAD",
            "FXGBPCAD": "GBP/CAD",
        }[value],
    )

    metric_for_series(
        selected_currency,
        "Latest Exchange Rate",
    )

    moving = filter_dates(
        load_data("rolling_averages")
    )

    moving = moving.loc[
        moving["series_id"] == selected_currency
    ].sort_values("date")

    fig = go.Figure()

    for column, label, color in [
        ("value", "Exchange Rate", "#3765A3"),
        ("moving_avg_30", "30-observation MA", "#159A80"),
        ("moving_avg_90", "90-observation MA", "#D69E36"),
    ]:

        fig.add_trace(
            go.Scatter(
                x=moving["date"],
                y=moving[column],
                name=label,
                mode="lines",
                line=dict(color=color, width=2),
            )
        )

    fig.update_layout(
        title="Exchange Rate and Moving Averages",
        yaxis_title="CAD per foreign currency",
    )

    display_chart(fig)

    volatility = filter_dates(
        load_data("volatility")
    )

    volatility = volatility.loc[
        volatility["series_id"] == selected_currency
    ]

    left, right = st.columns(2)

    with left:

        display_chart(
            line_chart(
                volatility,
                "date",
                "annualized_volatility_pct",
                "Rolling Annualized Volatility",
                y_label="Volatility (%)",
            )
        )

    with right:

        fig = px.histogram(
            volatility,
            x="daily_log_return_pct",
            nbins=50,
            title="Exchange Rate Return Distribution",
            color_discrete_sequence=COLORS,
            labels={
                "daily_log_return_pct":
                    "Log return (%)"
            },
        )

        display_chart(fig)

    st.caption(
        "Exchange rates are quoted as CAD per unit "
        "of foreign currency. A rising exchange rate "
        "indicates a weaker Canadian dollar against "
        "the selected currency; a falling rate "
        "indicates a stronger Canadian dollar."
    )

    st.info(
        "Volatility measures historical exchange-rate "
        "variability using 30 observed returns and "
        "a 252-trading-day annualization assumption. "
        "Returns compare consecutive available observations, "
        "which may be separated by weekends or holidays. "
        "Moving averages require complete 30- and "
        "90-observation windows. "
        "Volatility is not a forecast of future risk."
    )

    st.subheader("Currency Risk Dataset")

    st.dataframe(
        volatility.sort_values(
            "date", ascending=False
        ),
        hide_index=True,
        use_container_width=True,
    )

    download_table(
        volatility,
        "currency_risk_analysis.csv",
    )


# --------------------------------------------------
# PAGE 4: HISTORICAL ANALYSIS
# --------------------------------------------------

elif page == "Historical Analysis":

    st.header("Historical Financial Analysis")

    options = (
        overview[
            ["series_id", "indicator_name"]
        ]
        .drop_duplicates()
        .set_index("series_id")["indicator_name"]
        .to_dict()
    )

    selected = st.selectbox(
        "Financial indicator",
        list(options),
        format_func=lambda value: options[value],
    )

    monthly = load_data("monthly_summary")

    monthly = monthly.loc[
        (monthly["series_id"] == selected)
        & monthly["month_start"].between(
            start_date.to_period("M").start_time,
            end_date.to_period("M").start_time,
        )
    ].sort_values("month_start")

    display_chart(
        line_chart(
            monthly,
            "month_start",
            "average_value",
            "Monthly Average Financial Values",
            y_label="Monthly average",
        )
    )

    st.caption(
        "Monthly summaries use all available observations "
        "in each included calendar month."
    )

    annual = load_data("annual_comparison")

    annual = annual.loc[
        (annual["series_id"] == selected)
        & annual["year"].between(
            start_date.year,
            end_date.year,
        )
    ].sort_values("year")

    fig = px.bar(
        annual,
        x="year",
        y="annual_average",
        color="year_status",
        title="Annual Average Comparison",
        color_discrete_map={
            "Historical year": "#3765A3",
            "Partial year": "#D69E36",
        },
        labels={
            "annual_average": "Annual average",
            "year": "Year",
            "year_status": "Coverage",
        },
    )

    fig.update_xaxes(type="category")

    display_chart(fig)

    st.warning(
        "Annual and monthly summaries use complete "
        "available periods, not exact daily filter "
        "boundaries. Partial-year results are not "
        "directly comparable to full-year results. "
        "Historical period labels do not guarantee that "
        "every expected observation was published."
    )

    st.subheader("Annual Financial Summary")

    st.dataframe(
        annual,
        hide_index=True,
        use_container_width=True,
    )

    download_table(
        annual,
        "annual_financial_analysis.csv",
    )


# --------------------------------------------------
# PAGE 5: PIPELINE HEALTH
# --------------------------------------------------

elif page == "Pipeline Health":

    st.header("Data Pipeline & Quality Monitoring")

    st.caption(
        "Warehouse-wide metrics, independent of "
        "the historical date filter."
    )

    summary = warehouse.iloc[0]

    a, b, c, d = st.columns(4)

    a.metric(
        "Financial Observations",
        f"{int(summary['total_observations']):,}",
    )

    b.metric(
        "Financial Indicators",
        int(summary["total_indicators"]),
    )

    c.metric(
        "Calendar Days",
        f"{int(summary['calendar_days']):,}",
    )

    d.metric(
        "Successful ETL Runs",
        int(summary["successful_etl_runs"]),
    )

    pipeline = load_data("pipeline")

    successful_runs = pipeline.loc[
        pipeline["status"] == "SUCCESS"
    ]

    failed_runs = pipeline.loc[
        pipeline["status"] == "FAILED"
    ]

    if not pipeline.empty:

        m1, m2, m3 = st.columns(3)

        m1.metric(
            "Recorded ETL Runs",
            len(pipeline),
        )

        m2.metric(
            "Failed ETL Runs",
            len(failed_runs),
        )

        m3.metric(
            "Recorded Success Rate",
            f"{len(successful_runs) / len(pipeline) * 100:.1f}%",
        )

        st.caption(
            "Success rate is calculated from recorded "
            "audit executions, not all attempted workflows."
        )

        latest_run = pipeline.iloc[0]

        if latest_run["status"] == "FAILED":

            stage = latest_run.get("failure_stage")
            error = latest_run.get("error_type")

            stage = stage if pd.notna(stage) else "Not recorded"
            error = error if pd.notna(error) else "Not recorded"

            st.error(
                f"Latest recorded run failed. "
                f"Stage: {stage}. Error type: {error}."
            )

    if not pipeline.empty:
        st.caption(
            f"Latest pipeline status: "
            f"{pipeline.iloc[0]['status']}"
        )

    if not successful_runs.empty:

        last_run = successful_runs.iloc[0]

        st.subheader("Latest Recorded ETL Run")

        p1, p2, p3, p4 = st.columns(4)

        p1.metric(
            "Raw Records",
            f"{int(last_run['raw_records']):,}",
        )

        p2.metric(
            "Clean Records",
            f"{int(last_run['clean_records']):,}",
        )

        p3.metric(
            "Removed Records",
            int(last_run["records_removed"]),
        )

        p4.metric(
            "Record Retention",
            f"{last_run['retention_pct']:.2f}%",
        )

        st.caption(
            f"Recorded status: {last_run['status']} | "
            f"Last recorded run: {last_run['run_timestamp']}"
        )

    if not successful_runs.empty:

        last_run = successful_runs.iloc[0]

        st.subheader("Latest Load Performance")

        def audit_metric(key, suffix=""):

            value = last_run.get(key)

            if value is None or pd.isna(value):
                return "N/A"

            if key == "duration_seconds":
                return f"{float(value):.2f}{suffix}"

            return f"{int(value):,}{suffix}"

        l1, l2, l3, l4 = st.columns(4)

        l1.metric(
            "Duration Before Commit",
            audit_metric("duration_seconds", "s"),
        )

        l2.metric(
            "Rows Submitted",
            audit_metric("attempted_fact_rows"),
        )

        l3.metric(
            "Rows Affected",
            audit_metric("affected_fact_rows"),
        )

        l4.metric(
            "Rows Skipped",
            audit_metric("skipped_fact_rows"),
        )

        coverage_status = last_run.get("coverage_status")

        if pd.notna(coverage_status):
            st.caption(
                f"Historical coverage status: {coverage_status}"
            )

        st.caption(
            "Affected rows include inserts and updates. "
            "Skipped rows include observations whose "
            "extraction timestamps are not newer."
        )

    if "duration_seconds" in pipeline.columns:

        performance = pipeline.copy()

        performance["duration_seconds"] = pd.to_numeric(
            performance["duration_seconds"],
            errors="coerce",
        )

        performance["run_timestamp"] = pd.to_datetime(
            performance["run_timestamp"],
            utc=True,
        )

        performance = performance.dropna(
            subset=["duration_seconds", "run_timestamp"]
        ).sort_values("run_timestamp")

        if not performance.empty:

            fig = px.scatter(
                performance,
                x="run_timestamp",
                y="duration_seconds",
                color="status",
                title="ETL Execution Duration",
                color_discrete_map={
                    "SUCCESS": "#159A80",
                    "FAILED": "#D65A6F",
                },
                labels={
                    "run_timestamp": "Execution date",
                    "duration_seconds": "Duration (seconds)",
                },
            )

            display_chart(fig)

        else:
            st.info(
                "Execution duration history will appear "
                "after monitored pipeline runs."
            )

    coverage = (
        overview.groupby("indicator_name")
        .agg(
            observations=("value", "count"),
            first_date=("date", "min"),
            last_date=("date", "max"),
        )
        .reset_index()
    )

    fig = px.bar(
        coverage,
        x="observations",
        y="indicator_name",
        orientation="h",
        title="Data Coverage by Financial Indicator",
        color_discrete_sequence=["#159A80"],
        labels={
            "observations": "Observation count",
            "indicator_name": "Indicator",
        },
    )

    display_chart(fig)

    today = (
        pd.Timestamp.now(tz="UTC")
        .tz_localize(None)
        .normalize()
    )

    coverage["days_since_latest"] = (
        today - pd.to_datetime(coverage["last_date"])
    ).dt.days

    def freshness_status(age):
        if age < 0:
            return "Invalid future date"
        if age > 10:
            return "Stale"
        if age > 5:
            return "Warning"
        return "Current"

    coverage["freshness_status"] = (
        coverage["days_since_latest"]
        .apply(freshness_status)
    )

    st.subheader("Source Data Freshness")

    st.dataframe(
        coverage,
        hide_index=True,
        use_container_width=True,
    )

    st.subheader("ETL Execution History")

    st.dataframe(
        pipeline,
        hide_index=True,
        use_container_width=True,
    )

    st.caption(
        "The audit table records successful loads and "
        "failed executions when database access is available. "
        "Older records may not contain newer monitoring "
        "metrics. Freshness thresholds are operational "
        "heuristics rather than official publication rules."
    )

    download_table(
        pipeline,
        "etl_execution_history.csv",
    )


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "Canadian Financial Intelligence Platform | "
    "Developed by Zeelkumar Patel | "
    "Source: Bank of Canada | "
    "Educational and analytical purposes."
)
