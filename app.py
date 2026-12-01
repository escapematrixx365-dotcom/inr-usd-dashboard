"""Streamlit entry point for the INR–USD parity dashboard."""
from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from parity import DEFAULT_BASE, LEVELS, SERIES, calculate, download, fisher, snapshot, valuation

st.set_page_config(page_title="INR–USD | International Parity", layout="wide")
NAVY, TEAL, GREY = "#173452", "#087e78", "#657b91"
st.markdown("""
<style>
[data-testid="stMainBlockContainer"] { padding-top: 2.7rem; max-width: 1320px; }
[data-testid="stSidebar"] { border-right: 1px solid #dbe5ee; }
.hero { background: linear-gradient(110deg,#10243d,#153e56); padding: clamp(1.3rem,4vw,3rem);
  border-radius: 18px; color: white; margin-bottom: .6rem; }
.hero h1 { color: white; font-size: clamp(1.8rem,4vw,3.15rem); line-height: 1.05; padding: .55rem 0; }
.hero p { margin: 0; color: #d6e7f2; font-size: 1.05rem; }
.hero .label { color: #a4e3da; font-size:.78rem; font-weight:700; letter-spacing:.13em; }
[data-testid="stMetric"] { height:100%; background: white; border: 1px solid #dbe5ee;
  border-radius: 13px; padding: .85rem 1rem; }
[data-testid="stMetricValue"] { font-size: 1.75rem; }
[data-testid="stPlotlyChart"] { background:#fff; border:1px solid #dbe5ee; border-radius:14px; }
[role="tablist"] { gap: 1rem; overflow-x: auto; }
.badge { display:inline-block; font-weight:700; color:#075c58; background:#d7efec;
  padding:.25rem .65rem; border-radius:1rem; margin-bottom:.25rem; }
@media(max-width:650px) { [data-testid="stMainBlockContainer"] { padding-top: 2.5rem; }
  [data-testid="stMetricValue"] {font-size:1.45rem;} }
</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=3600, show_spinner=False)
def live_data():
    return download()[1]


@st.cache_data(ttl=300, show_spinner=False)
def dashboard_data():
    try:
        return live_data(), "Live FRED data"
    except (OSError, ValueError):
        return snapshot(), "Bundled FRED snapshot · 1 Dec 2026"


@st.cache_data(show_spinner=False)
def csv_bytes(frame):
    return frame.to_csv(date_format="%Y-%m-%d").encode("utf-8")


def fmt_date(value):
    return value.strftime("%b %Y") if pd.notna(value) else "Unavailable"


def latest(columns):
    rows = view[columns].dropna()
    return rows.iloc[-1] if not rows.empty else None


def badge(label):
    st.markdown(f'<span class="badge">{escape(label)}</span>', unsafe_allow_html=True)


def metrics(row, specs):
    for column, (label, field, unit, help_text) in zip(st.columns(len(specs)), specs):
        value = "—" if row is None else f"{row[field]:,.2f}{unit}"
        delta = None
        if row is not None:
            previous = results[field].get(row.name - pd.DateOffset(months=1))
            if pd.notna(previous):
                change = row[field] - previous
                if unit in ("%", " pp"):
                    delta = f"{change:+.2f} pp MoM"
                elif previous != 0:
                    delta = f"{(row[field] / previous - 1) * 100:+.2f}% MoM"
        column.metric(label, value, delta=delta, delta_color="off", help=help_text)


def figure(title, y, x=None):
    fig = go.Figure()
    fig.update_layout(
        title=dict(text=title, font=dict(size=17, color=NAVY)),
        yaxis_title=y, xaxis_title=x, template="plotly_white", height=345,
        margin=dict(l=48, r=28, t=51, b=48), font=dict(family="Arial", color=NAVY),
        legend=dict(orientation="h", y=1.02, x=1, xanchor="right", yanchor="bottom"),
        hovermode="closest",
    )
    fig.update_yaxes(gridcolor="#e7eef4", zeroline=False, automargin=True)
    fig.update_xaxes(gridcolor="#edf2f6", automargin=True)
    return fig


def line_chart(title, y, frame, series, reference=None, threshold_band=False):
    if frame.dropna(how="all").empty:
        st.info(f"No observations in the selected window for {title.lower()}.")
        return
    fig = figure(title, y)
    fig.update_layout(hovermode="x unified")
    if threshold_band:
        fig.add_hrect(y0=-1, y1=1, fillcolor="#ccebe6", opacity=.7, line_width=0)
    if reference is not None:
        fig.add_hline(y=reference, line_dash="dot", line_color=GREY)
    for field, label, color in series:
        fig.add_scatter(x=frame.index, y=frame[field].tolist(), name=label, mode="lines+markers",
                        line=dict(color=color, width=2.4), marker=dict(size=3),
                        connectgaps=False, hovertemplate="%{y:.2f}<extra>%{fullData.name}</extra>")
    st.plotly_chart(fig, width="stretch")


with st.spinner("Checking the latest monthly FRED observations…"):
    data, data_status = dashboard_data()

months = data.index
valid_bases = data.index[data[LEVELS].gt(0).all(axis=1)].tolist()
if not valid_bases:
    st.error("The dataset contains no month with spot and both CPI observations.")
    st.stop()
st.sidebar.header("Analysis filters")
start, end = st.sidebar.select_slider(
    "Observation window", options=months.tolist(), value=(months[0], months[-1]),
    format_func=fmt_date, help="Charts, statistics and latest KPI observations use this inclusive range.",
)
base = st.sidebar.selectbox(
    "PPP base month", valid_bases, index=valid_bases.index(DEFAULT_BASE) if DEFAULT_BASE in valid_bases else 0,
    format_func=fmt_date, help="Relative PPP is anchored to observed spot and CPI levels in this month.",
)
st.sidebar.caption("Each calculation uses its own valid observations. Earlier months can supply lags and the PPP anchor.")
st.sidebar.divider()
st.sidebar.caption(data_status)
st.sidebar.download_button("Download compiled CSV", csv_bytes(data), "compiled_fred_dataset.csv",
                           "text/csv", key="sidebar_csv")

results = calculate(data, base)
view = results.loc[start:end]
st.markdown("""
<div class="hero">
  <div class="label">INTERNATIONAL FINANCE</div>
  <h1>INR–USD: International Parity &amp; Currency Misalignment Dashboard</h1>
  <p>Currency misalignment, uncovered carry and the Fisher relationship.</p>
</div>
""", unsafe_allow_html=True)
st.caption(f"{data_status}  ·  {fmt_date(start)} to {fmt_date(end)}  ·  "
           "Spot is Indian rupees per U.S. dollar. A higher quote means INR depreciation.")

ppp_tab, carry_tab, fisher_tab, data_tab = st.tabs([
    "PPP & Misalignment", "Interest Parity & Carry", "International Fisher Effect", "Dataset & Methodology",
])

with ppp_tab:
    market = latest(["spot"])
    comparable = latest(["spot", "ppp", "misalignment"])
    heading = f"PPP anchor {fmt_date(base)}"
    if comparable is not None:
        heading += f" · Latest matched month {fmt_date(comparable.name)} · Actual spot {comparable['spot']:.2f}"
    st.subheader("Purchasing power parity")
    st.caption(heading)
    spot_col, ppp_col = st.columns([1, 2])
    with spot_col:
        metrics(market, [("Latest actual spot", "spot", "", "INR per USD. Latest observed spot in the window.")])
        if market is not None:
            st.caption(fmt_date(market.name))
    with ppp_col:
        metrics(comparable, [
            ("PPP-implied spot", "ppp", "", "INR per USD implied by relative CPI changes since the base month."),
            ("Currency misalignment", "misalignment", "%", "Actual spot relative to PPP-implied spot. Positive indicates a weaker INR."),
        ])
    if comparable is not None:
        gap = comparable["misalignment"]
        badge(valuation(gap))
        direction = "above" if gap >= 0 else "below"
        st.write(f"In {fmt_date(comparable.name)}, the spot quote was **{abs(gap):.2f}% {direction}** "
                 f"the PPP estimate anchored to {fmt_date(base)}.")
    else:
        st.info("The selected window has no matched spot and CPI observations.")
    left, right = st.columns(2)
    with left:
        line_chart("Actual vs. PPP-implied spot", "INR per USD", view[["spot", "ppp"]],
                   [("spot", "Actual", NAVY), ("ppp", "PPP-implied", TEAL)])
    with right:
        line_chart("Historical currency misalignment", "%", view[["misalignment"]],
                   [("misalignment", "Misalignment", TEAL)], 0, threshold_band=True)
    st.caption("The ±1% tolerance is an analytical assumption. Relative PPP depends on the selected base month.")

with carry_tab:
    st.subheader("Interest rates and currency carry")
    rate = latest(["india_rate", "us_rate", "yield_diff"])
    fx = latest(["annual_fx"])
    carry = latest(["carry_return", "carry_index"])
    st.caption(f"Rates {fmt_date(rate.name if rate is not None else pd.NaT)} · "
               f"Annual FX {fmt_date(fx.name if fx is not None else pd.NaT)} · "
               f"Carry {fmt_date(carry.name if carry is not None else pd.NaT)}")
    metrics(rate, [
        ("India 3M rate", "india_rate", "%", "Annualised 3-month interbank rate."),
        ("U.S. 3M rate", "us_rate", "%", "Annualised 3-month interbank rate."),
        ("Yield differential", "yield_diff", " pp", "Indian rate minus U.S. rate in percentage points."),
    ])
    left, right = st.columns(2)
    with left:
        metrics(fx, [("Annual FX change", "annual_fx", "%", "Positive means INR depreciation against USD.")])
        if fx is not None:
            change = fx["annual_fx"]
            st.caption("INR depreciation" if change > 0 else "INR appreciation" if change < 0 else "Unchanged spot")
    with right:
        metrics(carry, [("Carry profitability index", "carry_index", "", "100 represents an approximate break-even USD-funded position.")])
        if carry is not None:
            value = carry["carry_return"]
            badge("Profitable" if value > 0 else "Unprofitable" if value < 0 else "Break-even")
            st.write(f"Estimated 12-month USD carry return was **{value:+.2f}%** in {fmt_date(carry.name)}.")
    # Restrict the outcome date to the selected end month, as well as the start date.
    uip = view[["yield_diff", "uip_realised"]].copy()
    uip.loc[uip.index + pd.DateOffset(months=12) > end, "uip_realised"] = float("nan")
    paired_uip = uip.dropna()
    left, right = st.columns(2)
    with left:
        line_chart("Start yield spread vs. subsequent INR depreciation", "% or pp",
                   uip.where(uip.notna().all(axis=1)), [
                       ("yield_diff", "Start yield spread", NAVY),
                       ("uip_realised", "Next 12 months of FX", TEAL),
                   ], 0)
        if not paired_uip.empty:
            difference = (paired_uip.uip_realised - paired_uip.yield_diff).mean()
            st.caption(f"Across {len(paired_uip)} matched start months, realised depreciation minus "
                       f"the start-month spread averaged {difference:+.2f} pp.")
        st.caption("The chart dates refer to the start month. Both endpoints must fall within the selected window.")
    with right:
        line_chart("Historical carry profitability", "Index (break-even = 100)", view[["carry_index"]],
                   [("carry_index", "Carry index", TEAL)], 100)
    cip = latest(["cip_forward", "spot"])
    st.markdown("#### Theoretical covered interest parity")
    if cip is not None:
        st.write(f"The 3-month implied forward for {fmt_date(cip.name)} was "
                 f"**{cip['cip_forward']:.2f} INR/USD**, versus spot at **{cip['spot']:.2f} INR/USD**.")
    else:
        st.info("The selected window has no matched spot and rate observations.")
    st.caption("Uses simple interest over 0.25 years. An empirical CIP test requires observed forward quotes, "
               "which are unavailable in this dataset.")

with fisher_tab:
    st.subheader("Inflation and nominal yield differentials")
    inflation = latest(["india_inflation", "us_inflation", "inflation_diff", "yield_diff"])
    st.caption(f"Latest matched month {fmt_date(inflation.name if inflation is not None else pd.NaT)}")
    metrics(inflation, [
        ("India inflation", "india_inflation", "%", "12-month change in India's all-items CPI."),
        ("U.S. inflation", "us_inflation", "%", "12-month change in U.S. all-items CPI."),
        ("Inflation spread", "inflation_diff", " pp", "India inflation minus U.S. inflation."),
        ("Nominal rate spread", "yield_diff", " pp", "India 3-month interbank rate minus U.S. rate."),
    ])
    paired, fit = fisher(view)
    if not paired.empty:
        fig = figure("Nominal rate spread vs. inflation spread", "Nominal interest differential (pp)",
                     "Annual inflation differential (pp)")
        bounds = [float(paired.min().min()), float(paired.max().max())]
        x = [paired.inflation_diff.min(), paired.inflation_diff.max()]
        fig.add_scatter(x=bounds, y=bounds, mode="lines", name="One-to-one", line=dict(color=GREY, dash="dot"))
        if fit is not None:
            fig.add_scatter(x=x, y=[fit.intercept + fit.slope * point for point in x], mode="lines",
                            name="OLS fit", line=dict(color=NAVY))
        fig.add_scatter(x=paired.inflation_diff.tolist(), y=paired.yield_diff.tolist(), mode="markers",
                        name="Months", marker=dict(color=TEAL, size=7, opacity=.62),
                        text=paired.index.strftime("%b %Y").tolist(),
                        hovertemplate="%{text}<br>Inflation spread %{x:.2f} pp<br>Rate spread %{y:.2f} pp<extra></extra>")
        st.plotly_chart(fig, width="stretch")
    r, slope, r2, count = st.columns(4)
    r.metric("Pearson correlation", f"{fit.rvalue:.3f}" if fit else "—", help="Linear association between the paired spreads.")
    slope.metric("Regression slope", f"{fit.slope:.3f}" if fit else "—", help="Estimated change in rate spread for a 1 pp change in inflation spread.")
    r2.metric("R²", f"{fit.rvalue ** 2:.3f}" if fit else "—", help="Share of rate-spread variation explained by the fitted linear model.")
    count.metric("Matched months", len(paired))
    if fit is None:
        st.info("Regression requires at least three matched months and variation in both differentials.")
    else:
        direction = ("supports the predicted positive direction" if fit.slope > 0
                     else "does not support the predicted positive direction")
        steepness = "below" if fit.slope < 1 else "above" if fit.slope > 1 else "equal to"
        st.write(f"The fitted slope of **{fit.slope:.3f}** {direction} and is {steepness} one. "
                 f"The fitted intercept is **{fit.intercept:+.2f} pp**, compared with zero on the one-to-one line.")
    st.caption("Realised CPI inflation proxies expected inflation. The regression describes the inflation–interest "
               "relationship underlying the International Fisher Effect. It cannot establish causality.")

with data_tab:
    st.subheader("Monthly FRED dataset")
    st.caption("The full outer-joined dataset includes all calendar months from January 2011. "
               "Blank cells indicate missing observations. The table and download cover the entire dataset.")
    st.download_button("Download compiled CSV", csv_bytes(data), "compiled_fred_dataset.csv", "text/csv",
                       key="method_csv")
    st.dataframe(data, width="stretch")
    st.markdown("#### Source coverage")
    source_rows = []
    for series, (column, units, provider, origin) in SERIES.items():
        observed = data[column].dropna()
        source_rows.append(dict(Series=series, Publisher=provider, Units=units, Frequency="Monthly, NSA",
                                **{
                                    "FRED history starts": origin,
                                    "Dataset starts": fmt_date(observed.index.min()),
                                    "Latest observation": fmt_date(observed.index.max()),
                                    "Valid months": len(observed),
                                    "FRED link": f"https://fred.stlouisfed.org/series/{series}",
                                }))
    st.dataframe(source_rows, hide_index=True, width="stretch",
                 column_config={"FRED link": st.column_config.LinkColumn(display_text="Open FRED series")})
    st.caption("NSA means not seasonally adjusted. Sources are supplied by the listed publishers via FRED, Federal Reserve Bank of St. Louis.")
    st.markdown("#### Formulas")
    st.write("S is spot in INR/USD, b is the selected PPP anchor, t is a calendar month, "
             "and rates i are annualised percentages. Bars denote the 12-month mean over t−11 through t.")
    for label, formula in [
        ("Relative PPP", r"P_t=S_b\,\frac{C_{IN,t}/C_{IN,b}}{C_{US,t}/C_{US,b}}"),
        ("Currency misalignment", r"M_t=100(S_t/P_t-1)"),
        ("Yield differential and annual FX change", r"d_t=i_{IN,t}-i_{US,t},\quad X_t=100(S_t/S_{t-12}-1)"),
        ("Start-dated UIP outcome and comparison", r"U_t=100(S_{t+12}/S_t-1),\quad U_t\;\mathrm{vs.}\;d_t"),
        ("Uncovered USD carry return and index", r"R_t=100\left[\frac{1+\bar{i}_{IN,t}/100}{1+\bar{i}_{US,t}/100}\frac{S_{t-12}}{S_t}-1\right],\quad I_t=100(1+R_t/100)"),
        ("Three-month CIP-implied forward", r"F_t=S_t\,\frac{1+(i_{IN,t}/100)\times0.25}{1+(i_{US,t}/100)\times0.25}"),
        ("Annual inflation and differential", r"\pi_{j,t}=100(C_{j,t}/C_{j,t-12}-1),\quad x_t=\pi_{IN,t}-\pi_{US,t}"),
        ("Fisher diagnostic", r"d_t=\alpha+\beta x_t+\epsilon_t,\quad r=\mathrm{Corr}(x_t,d_t),\quad R^2=r^2"),
    ]:
        st.markdown(f"**{label}**")
        st.latex(formula)
    st.markdown("#### Assumptions and limitations")
    st.markdown("""
- Calculations use the complete monthly grid before filtering. Exact calendar lags preserve gaps. Carry requires 12 observed rates for each country plus both spot endpoints. Regressions use only matched rows.
- INR is undervalued relative to PPP above +1%, overvalued below −1%, and near PPP within the inclusive band. PPP estimates are sensitive to the anchor and national CPI baskets.
- Carry assumes average annualised 3-month rates approximate an unhedged 12-month holding period. Funding, rollover, transaction costs and taxes may materially change attainable returns.
- UIP compares a beginning-of-period rate differential with subsequent realised FX movement. The 3-month versus 12-month horizon mismatch, overlapping windows and possible data revisions limit inference.
- CIP uses simple interest and a quarter-year maturity. Empirical arbitrage analysis requires matched forward quotes and trading costs.
- Realised inflation is a proxy for expectations. Risk premia, monetary policy, overlapping annual changes and differences in maturity limit the descriptive Fisher regression.
""")
