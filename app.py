import io
from datetime import date

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

st.set_page_config(
    page_title="INR–USD Parity & Misalignment Tracker",
    page_icon="💱",
    layout="wide",
)

SERIES = {
    "spot_inr_per_usd": "EXINUS",
    "india_cpi": "INDCPIALLMINMEI",
    "us_cpi": "CPIAUCNS",
    "india_rate": "INDIR3TIB01STM",
    "us_rate": "IR3TIB01USM156N",
}
SERIES_LABELS = {
    "spot_inr_per_usd": "INR per USD spot rate",
    "india_cpi": "India CPI index (2015=100)",
    "us_cpi": "US CPI index (1982–84=100)",
    "india_rate": "India 3-month interbank rate (% p.a.)",
    "us_rate": "US 3-month interbank rate (% p.a.)",
}
FRED_URLS = {name: f"https://fred.stlouisfed.org/series/{sid}" for name, sid in SERIES.items()}


@st.cache_data(ttl=24 * 60 * 60, show_spinner="Fetching monthly data from FRED…")
def fetch_fred_series(series_id: str, output_name: str) -> pd.DataFrame:
    """Fetch one FRED series using FRED's public graph CSV export."""
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    headers = {"User-Agent": "Mozilla/5.0 (compatible; StudentFXDashboard/1.0)"}
    response = requests.get(url, headers=headers, timeout=40)
    response.raise_for_status()
    df = pd.read_csv(io.StringIO(response.text))
    if df.empty or len(df.columns) < 2:
        raise ValueError(f"FRED returned no usable CSV data for {series_id}.")

    # FRED CSV exports normally use observation_date as the first column.
    date_col = next((c for c in df.columns if str(c).strip().lower() in {"observation_date", "date"}), df.columns[0])
    value_col = series_id if series_id in df.columns else next(c for c in df.columns if c != date_col)
    out = df[[date_col, value_col]].copy()
    out.columns = ["date", output_name]
    out["date"] = pd.to_datetime(out["date"], errors="coerce")
    out[output_name] = pd.to_numeric(out[output_name].replace(".", np.nan), errors="coerce")
    out = out.dropna(subset=["date"]).copy()
    out["date"] = out["date"].dt.to_period("M").dt.to_timestamp()
    return out.drop_duplicates("date").sort_values("date")


@st.cache_data(ttl=24 * 60 * 60, show_spinner=False)
def load_all_data() -> pd.DataFrame:
    parts = [fetch_fred_series(series_id, name) for name, series_id in SERIES.items()]
    data = parts[0]
    for part in parts[1:]:
        data = data.merge(part, on="date", how="outer")
    return data.sort_values("date").reset_index(drop=True)


def add_calculations(raw: pd.DataFrame, base_month: pd.Timestamp) -> pd.DataFrame:
    df = raw.copy().sort_values("date").reset_index(drop=True)

    # Relative PPP: normalize both national CPI indexes to the chosen base month.
    base_row = df.loc[df["date"].eq(base_month)]
    if base_row.empty:
        raise ValueError("The selected PPP base month is not available in all three required series.")
    base_row = base_row.iloc[0]
    base_values = [base_row["spot_inr_per_usd"], base_row["india_cpi"], base_row["us_cpi"]]
    if any(pd.isna(v) or v == 0 for v in base_values):
        raise ValueError("The selected PPP base month has missing or zero source values.")

    df["ppp_implied_inr_per_usd"] = (
        base_row["spot_inr_per_usd"]
        * (df["india_cpi"] / base_row["india_cpi"])
        / (df["us_cpi"] / base_row["us_cpi"])
    )
    df["ppp_misalignment_pct"] = (
        (df["spot_inr_per_usd"] / df["ppp_implied_inr_per_usd"]) - 1
    ) * 100
    df["ppp_status"] = np.select(
        [df["ppp_misalignment_pct"] > 1, df["ppp_misalignment_pct"] < -1],
        ["INR Undervalued", "INR Overvalued"],
        default="Near PPP / Fairly Valued",
    )
    df.loc[df["ppp_misalignment_pct"].isna(), "ppp_status"] = np.nan

    # Realized year-on-year inflation from monthly CPI index levels.
    df["india_inflation_yoy_pct"] = df["india_cpi"].pct_change(12) * 100
    df["us_inflation_yoy_pct"] = df["us_cpi"].pct_change(12) * 100
    df["inflation_differential_pp"] = df["india_inflation_yoy_pct"] - df["us_inflation_yoy_pct"]

    # Interest-rate spread and rolling one-year FX movement.
    df["nominal_yield_differential_pp"] = df["india_rate"] - df["us_rate"]
    df["india_rate_12m_avg_pct"] = df["india_rate"].rolling(12, min_periods=12).mean()
    df["us_rate_12m_avg_pct"] = df["us_rate"].rolling(12, min_periods=12).mean()
    df["yield_differential_12m_avg_pp"] = df["india_rate_12m_avg_pct"] - df["us_rate_12m_avg_pct"]
    df["spot_change_12m_pct"] = (df["spot_inr_per_usd"] / df["spot_inr_per_usd"].shift(12) - 1) * 100
    df["inr_carry_profitability_pct"] = (
        ((1 + df["india_rate_12m_avg_pct"] / 100)
         / (1 + df["us_rate_12m_avg_pct"] / 100))
        * (df["spot_inr_per_usd"].shift(12) / df["spot_inr_per_usd"])
        - 1
    ) * 100
    return df


def fmt(value, suffix="", decimals=2):
    if pd.isna(value):
        return "N/A"
    return f"{value:,.{decimals}f}{suffix}"


st.title("INR–USD: International Parity & Currency Misalignment Tracker")
st.caption("Monthly FRED data • Relative PPP • Interest-rate differential & carry • International Fisher Effect")

try:
    raw = load_all_data()
except Exception as exc:
    st.error("The dashboard could not retrieve the FRED CSV data. Check your internet connection or retry later.")
    st.exception(exc)
    st.stop()

if raw.empty:
    st.error("No observations were returned by FRED.")
    st.stop()

st.sidebar.header("Dashboard controls")
st.sidebar.caption("Source data refreshes every 24 hours while the app is running.")
ppp_candidates = raw.dropna(subset=["spot_inr_per_usd", "india_cpi", "us_cpi"])["date"].tolist()
if not ppp_candidates:
    st.error("No overlapping exchange-rate and CPI observations were found.")
    st.stop()
preferred_base = pd.Timestamp("2012-01-01")
base_idx = next((i for i, d in enumerate(ppp_candidates) if d >= preferred_base), 0)
base_choice = st.sidebar.selectbox(
    "PPP base month",
    options=ppp_candidates,
    index=base_idx,
    format_func=lambda d: d.strftime("%b %Y"),
)
base_month = pd.Timestamp(base_choice)

try:
    df = add_calculations(raw, base_month)
except Exception as exc:
    st.error(str(exc))
    st.stop()

# Dashboard tabs
ppp_tab, irp_tab, ife_tab, data_tab = st.tabs([
    "A · PPP & Misalignment",
    "B · Interest Parity & Carry",
    "C · International Fisher Effect",
    "Dataset & Sources",
])

with ppp_tab:
    ppp = df.dropna(subset=["spot_inr_per_usd", "ppp_implied_inr_per_usd", "ppp_misalignment_pct"])
    ppp = ppp[ppp["date"] >= base_month]
    if ppp.empty:
        st.info("No PPP observations are available for the selected base month.")
    else:
        latest = ppp.iloc[-1]
        c1, c2, c3 = st.columns(3)
        c1.metric("Latest actual spot", f"₹{latest['spot_inr_per_usd']:.2f} / USD")
        c2.metric("PPP-implied spot", f"₹{latest['ppp_implied_inr_per_usd']:.2f} / USD")
        c3.metric("INR misalignment", f"{latest['ppp_misalignment_pct']:+.2f}%")
        if latest["ppp_misalignment_pct"] > 1:
            st.error("INR is undervalued relative to this relative-PPP benchmark.")
        elif latest["ppp_misalignment_pct"] < -1:
            st.success("INR is overvalued relative to this relative-PPP benchmark.")
        else:
            st.info("INR is within the ±1% near-PPP band.")

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=ppp["date"], y=ppp["spot_inr_per_usd"], name="Actual spot", mode="lines"))
        fig.add_trace(go.Scatter(x=ppp["date"], y=ppp["ppp_implied_inr_per_usd"], name="PPP-implied spot", mode="lines"))
        fig.update_layout(title="Actual INR/USD Spot vs Relative-PPP-Implied Rate", xaxis_title="Month", yaxis_title="INR per USD", hovermode="x unified", legend=dict(orientation="h"))
        st.plotly_chart(fig, use_container_width=True)
        st.caption(f"PPP base month: {base_month:%B %Y}. Positive misalignment means actual INR/USD is above PPP, so INR is weaker/undervalued versus the benchmark. A ±1% band is treated as near PPP.")

with irp_tab:
    irp = df.dropna(subset=["yield_differential_12m_avg_pp", "spot_change_12m_pct", "inr_carry_profitability_pct"])
    if irp.empty:
        st.info("At least 12 months of complete spot and interest-rate observations are needed.")
    else:
        latest = irp.iloc[-1]
        c1, c2, c3 = st.columns(3)
        c1.metric("12-month average yield differential", fmt(latest["yield_differential_12m_avg_pp"], " pp"))
        c2.metric("12-month INR/USD spot change", fmt(latest["spot_change_12m_pct"], "%"))
        c3.metric("Uncovered INR carry return", fmt(latest["inr_carry_profitability_pct"], "%"))
        if latest["inr_carry_profitability_pct"] > 0:
            st.success("The historical USD-funded INR carry estimate is positive for the latest completed 12-month window.")
        else:
            st.warning("The historical USD-funded INR carry estimate is negative for the latest completed 12-month window.")

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=irp["date"], y=irp["yield_differential_12m_avg_pp"], name="Average yield differential (India − US)", mode="lines"))
        fig.add_trace(go.Scatter(x=irp["date"], y=irp["spot_change_12m_pct"], name="INR/USD spot change (12m)", mode="lines"))
        fig.add_hline(y=0, line_dash="dash", line_color="gray")
        fig.update_layout(title="Yield Differential vs 12-Month INR/USD Change", xaxis_title="Month", yaxis_title="Percent / percentage points", hovermode="x unified", legend=dict(orientation="h"))
        st.plotly_chart(fig, use_container_width=True)
        st.caption("Positive INR/USD change means INR depreciation. The carry estimate assumes the trailing average annualised 3-month interbank rates represent the one-year holding-period yields; it is an approximation, not a tradable backtest.")
        st.warning("CIP limitation: a covered interest parity test requires forward exchange rates for matching maturities. This dashboard does not contain those forward rates, so it reports an uncovered-parity / carry diagnostic only.")

with ife_tab:
    ife = df.dropna(subset=["inflation_differential_pp", "nominal_yield_differential_pp"])
    if ife.empty:
        st.info("No overlapping inflation and interest-rate observations are available.")
    else:
        x = ife["inflation_differential_pp"].astype(float).to_numpy()
        y = ife["nominal_yield_differential_pp"].astype(float).to_numpy()
        corr = float(np.corrcoef(x, y)[0, 1]) if len(x) > 1 and np.std(x) > 0 and np.std(y) > 0 else np.nan
        slope, intercept = np.polyfit(x, y, 1) if len(x) > 1 and np.std(x) > 0 else (np.nan, np.nan)
        yhat = slope * x + intercept if pd.notna(slope) else np.full_like(y, np.nan)
        ss_tot = float(np.sum((y - np.mean(y)) ** 2))
        r2 = 1 - float(np.sum((y - yhat) ** 2)) / ss_tot if ss_tot > 0 and pd.notna(slope) else np.nan
        c1, c2, c3 = st.columns(3)
        c1.metric("Correlation", fmt(corr, "", 3))
        c2.metric("OLS slope", fmt(slope, "", 3))
        c3.metric("R²", fmt(r2, "", 3))

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=x, y=y, mode="markers", name="Monthly observations", text=ife["date"].dt.strftime("%b %Y"), hovertemplate="%{text}<br>Inflation differential: %{x:.2f} pp<br>Interest differential: %{y:.2f} pp<extra></extra>"))
        if pd.notna(slope):
            xs = np.linspace(float(np.min(x)), float(np.max(x)), 100)
            fig.add_trace(go.Scatter(x=xs, y=slope * xs + intercept, mode="lines", name="OLS trendline"))
        fig.update_layout(title="Inflation Differential vs Nominal Interest-Rate Differential", xaxis_title="India CPI inflation − US CPI inflation (percentage points)", yaxis_title="India − US 3-month interbank rate (percentage points)", hovermode="closest", legend=dict(orientation="h"))
        st.plotly_chart(fig, use_container_width=True)
        st.caption("IFE predicts a positive relationship, with a slope around 1 under simplifying assumptions. This is an ex-post diagnostic: realised CPI inflation is used as a proxy for expected inflation, and the short-term interbank rates are nominal market rates.")

with data_tab:
    st.subheader("Merged monthly FRED dataset")
    st.write("The table combines all five source series and the calculated variables used by the dashboard. Missing values are retained where a source series has not started or has not yet been updated.")
    st.dataframe(df.tail(30), use_container_width=True, hide_index=True)
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download compiled dataset (CSV)",
        data=csv_bytes,
        file_name="INR_USD_FRED_merged_dataset.csv",
        mime="text/csv",
        type="primary",
    )
    st.markdown("### FRED source mapping")
    for name, series_id in SERIES.items():
        st.markdown(f"- **{SERIES_LABELS[name]}** — [{series_id}]({FRED_URLS[name]})")
    st.markdown("### Sample and methodology notes")
    st.markdown(
        "- All source series are monthly. CPI source series are not seasonally adjusted.\n"
        "- India CPI (`INDCPIALLMINMEI`) currently ends in March 2025; PPP and inflation-based IFE calculations therefore stop when the India CPI observations stop.\n"
        "- Interest-rate and FX calculations continue as long as the India/US rates and spot rate overlap.\n"
        "- The CPI indexes have different published base years, but the relative-PPP calculation normalizes each index to the same selected base month, so their published index bases do not distort the growth comparison.\n"
        "- The OECD-sourced India CPI and interbank-rate series should be cited as OECD data retrieved through FRED."
    )
    st.markdown("### Source citations")
    st.markdown("FRED is the retrieval platform. Underlying sources include the Federal Reserve Board (INR/USD), OECD Main Economic Indicators (India CPI and interbank rates), and the U.S. Bureau of Labor Statistics (US CPI).")

st.divider()
st.caption("Academic diagnostic, not investment advice. All calculations are transparent in the exported dataset.")
