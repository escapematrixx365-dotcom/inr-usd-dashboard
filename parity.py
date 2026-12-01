"""Monthly international parity calculations and FRED data acquisition."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pandas as pd
from scipy.stats import linregress

START = pd.Timestamp("2011-01-01")
DEFAULT_BASE = pd.Timestamp("2012-01-01")
DATA = Path(__file__).resolve().parent / "data"
SERIES = {
    "EXINUS": ("spot", "INR per USD (monthly average)", "Federal Reserve Board", "1973-01"),
    "INDCPIALLMINMEI": ("india_cpi", "Index 2015 = 100", "OECD", "1957-01"),
    "CPIAUCNS": ("us_cpi", "Index 1982–84 = 100", "U.S. Bureau of Labor Statistics", "1913-01"),
    "INDIR3TIB01STM": ("india_rate", "Percent, annualised", "OECD", "2011-11"),
    "IR3TIB01USM156N": ("us_rate", "Percent, annualised", "OECD", "1964-06"),
}
LEVELS = ["spot", "india_cpi", "us_cpi"]


def monthly(frame):
    """Insert missing calendar months before doing any positional shifts."""
    if frame.empty or not isinstance(frame.index, pd.DatetimeIndex):
        raise ValueError("A dated monthly dataset is required.")
    if frame.index.hasnans or frame.index.has_duplicates or not (frame.index == frame.index.to_period("M").to_timestamp()).all():
        raise ValueError("Expected unique first-of-month timestamps.")
    frame = frame.sort_index()
    return frame.reindex(pd.date_range(frame.index.min(), frame.index.max(), freq="MS", name="date"))


def parse_series(payload, series_id):
    frame = pd.read_csv(BytesIO(payload), na_values=["."])
    if list(frame.columns) != ["observation_date", series_id]:
        raise ValueError(f"Unexpected columns from FRED for {series_id}.")
    frame.index = pd.to_datetime(frame.pop("observation_date"), format="%Y-%m-%d")
    values = monthly(frame).iloc[:, 0].loc[START:]
    values = pd.to_numeric(values, errors="raise")
    if values.dropna().empty or not np.isfinite(values.dropna()).all():
        raise ValueError(f"Missing or invalid FRED series {series_id}.")
    return values.rename(SERIES[series_id][0])


def download():
    def fetch(series_id):
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}&cosd={START:%Y-%m-%d}"
        with urlopen(url, timeout=12) as response:
            return response.read()

    with ThreadPoolExecutor(max_workers=len(SERIES)) as pool:
        raw = dict(zip(SERIES, pool.map(fetch, SERIES)))
    return raw, compile_series(raw)


def compile_series(raw):
    frame = pd.concat([parse_series(raw[key], key) for key in SERIES], axis=1)
    frame = monthly(frame)
    return frame.reindex(pd.date_range(START, frame.index.max(), freq="MS", name="date"))


def snapshot():
    return monthly(pd.read_csv(DATA / "compiled_fred_dataset.csv", index_col="date", parse_dates=["date"]))


def save_snapshot():
    raw, frame = download()
    (DATA / "raw").mkdir(parents=True, exist_ok=True)
    for key, payload in raw.items():
        (DATA / "raw" / f"{key}.csv").write_bytes(payload)
    frame.to_csv(DATA / "compiled_fred_dataset.csv", date_format="%Y-%m-%d")


def calculate(frame, base):
    result = monthly(frame).copy()
    result[LEVELS] = result[LEVELS].where(np.isfinite(result[LEVELS]) & result[LEVELS].gt(0))
    rates = ["india_rate", "us_rate"]
    result[rates] = result[rates].where(np.isfinite(result[rates]))
    base = pd.Timestamp(base)
    if base not in result.index or result.loc[base, LEVELS].isna().any():
        raise ValueError("The PPP base month must have positive spot and both CPI observations.")
    spot, india, us = (result[column] for column in LEVELS)
    spot_base, india_base, us_base = result.loc[base, LEVELS]
    result["ppp"] = spot_base * (india / india_base) / (us / us_base)
    result["misalignment"] = 100 * (spot - result["ppp"]) / result["ppp"]
    result["yield_diff"] = result["india_rate"] - result["us_rate"]
    previous_spot = spot.shift(12)
    result["annual_fx"] = 100 * (spot / previous_spot - 1)
    # Every point is plotted at the start of the holding period.
    result["uip_realised"] = 100 * (spot.shift(-12) / spot - 1)
    averages = result[rates].rolling(12, min_periods=12).mean()
    india_gross = (1 + averages["india_rate"] / 100).where(averages["india_rate"].gt(-100))
    us_gross = (1 + averages["us_rate"] / 100).where(averages["us_rate"].gt(-100))
    result["carry_return"] = 100 * (india_gross / us_gross * previous_spot / spot - 1)
    result["carry_index"] = 100 * (1 + result["carry_return"] / 100)
    india_quarter = 1 + result["india_rate"] / 400
    us_quarter = 1 + result["us_rate"] / 400
    result["cip_forward"] = spot * india_quarter.where(india_quarter.gt(0)) / us_quarter.where(us_quarter.gt(0))
    result["india_inflation"] = 100 * (india / india.shift(12) - 1)
    result["us_inflation"] = 100 * (us / us.shift(12) - 1)
    result["inflation_diff"] = result["india_inflation"] - result["us_inflation"]
    return result


def valuation(misalignment):
    if misalignment > 1:
        return "INR undervalued"
    if misalignment < -1:
        return "INR overvalued"
    return "Near PPP"


def fisher(frame):
    paired = frame[["inflation_diff", "yield_diff"]].dropna()
    if len(paired) < 3 or paired.nunique().min() < 2:
        return paired, None
    return paired, linregress(paired["inflation_diff"], paired["yield_diff"])


if __name__ == "__main__":
    save_snapshot()
