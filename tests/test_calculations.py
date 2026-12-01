import numpy as np
import pandas as pd
import pytest

from parity import DATA, DEFAULT_BASE, SERIES, calculate, compile_series, fisher, monthly, snapshot, valuation


@pytest.fixture
def input_data():
    dates = pd.date_range("2011-01-01", periods=26, freq="MS", name="date")
    frame = pd.DataFrame({
        "spot": 50.0, "india_cpi": 100.0, "us_cpi": 100.0, "india_rate": 8.0, "us_rate": 2.0,
    }, index=dates)
    frame.loc[dates[12:], ["spot", "india_cpi", "us_cpi"]] = [55, 120, 105]
    return frame


def test_ppp_and_inflation(input_data):
    output = calculate(input_data, input_data.index[0])
    base, current = output.iloc[0], output.iloc[12]
    assert base.ppp == base.spot
    assert base.misalignment == 0
    assert current.ppp == pytest.approx(50 * 1.2 / 1.05)
    assert current.misalignment == pytest.approx(100 * (55 / current.ppp - 1))
    assert current.india_inflation == pytest.approx(20)
    assert current.us_inflation == pytest.approx(5)
    assert current.inflation_diff == pytest.approx(15)


@pytest.mark.parametrize(("gap", "label"), [
    (1.01, "INR undervalued"), (1, "Near PPP"), (-1, "Near PPP"), (-1.01, "INR overvalued"),
])
def test_valuation_threshold(gap, label):
    assert valuation(gap) == label


def test_carry_and_cip_quote_direction(input_data):
    output = calculate(input_data, input_data.index[0])
    current = output.iloc[12]
    assert current.yield_diff == pytest.approx(6)
    assert current.annual_fx == pytest.approx(10)
    assert current.carry_return == pytest.approx(100 * (1.08 / 1.02 * 50 / 55 - 1))
    assert current.carry_index == pytest.approx(100 + current.carry_return)
    assert current.cip_forward == pytest.approx(55 * 1.02 / 1.005)
    assert current.cip_forward > current.spot


def test_carry_uses_trailing_rates_only(input_data):
    months = input_data.index
    input_data.loc[months[0], "india_rate"] = 80
    input_data.loc[months[12], "india_rate"] = 20
    input_data.loc[months[13], "india_rate"] = 80
    value = calculate(input_data, months[0]).iloc[12].carry_return
    assert value == pytest.approx(100 * (1.09 / 1.02 * 50 / 55 - 1))


def test_uip_start_alignment(input_data):
    input_data.iloc[12, input_data.columns.get_loc("india_rate")] = 30
    result = calculate(input_data, input_data.index[0])
    assert result.iloc[0].uip_realised == pytest.approx(10)
    assert result.iloc[0].yield_diff == pytest.approx(6)
    assert result.iloc[12].yield_diff == pytest.approx(28)
    assert result.uip_realised.tail(12).isna().all()


def test_missing_months_preserve_exact_lags_and_rate_window(input_data):
    full = calculate(input_data, input_data.index[0])
    result = calculate(input_data.drop(input_data.index[6]), input_data.index[0])
    assert pd.isna(result.iloc[6].spot)
    assert result.iloc[12].annual_fx == pytest.approx(full.iloc[12].annual_fx)
    assert pd.isna(result.iloc[12].carry_return)
    assert pd.isna(result.iloc[18].india_inflation)
    assert pd.isna(result.iloc[6].uip_realised)


def test_invalid_base_levels_rates_and_dates(input_data):
    months = input_data.index
    input_data.loc[months[0], "india_cpi"] = 0
    with pytest.raises(ValueError, match="positive spot"):
        calculate(input_data, months[0])
    with pytest.raises(ValueError, match="positive spot"):
        calculate(input_data, "2001-01-01")
    input_data["us_rate"] = -400
    input_data.loc[months[14], "spot"] = -1
    result = calculate(input_data, months[1])
    assert pd.isna(result.iloc[12].cip_forward)
    assert pd.isna(result.iloc[12].carry_return)
    assert pd.isna(result.iloc[14].annual_fx)
    with pytest.raises(ValueError, match="unique"):
        monthly(pd.concat([input_data, input_data]))
    with pytest.raises(ValueError, match="first-of-month"):
        monthly(input_data.rename(index={months[0]: months[0] + pd.Timedelta(days=1)}))


def test_fisher_paired_sample_and_regression():
    frame = pd.DataFrame({"inflation_diff": [0, 1, 2, 3, np.nan], "yield_diff": [2, 4, 6, np.nan, 20]})
    sample, fit = fisher(frame)
    assert len(sample) == 3
    assert fit.slope == pytest.approx(2)
    assert fit.intercept == pytest.approx(2)
    assert fit.rvalue == pytest.approx(1)
    assert fisher(frame.iloc[:2])[1] is None
    assert fisher(frame.assign(yield_diff=1))[1] is None


def test_bundled_snapshot_matches_raw_fred():
    raw = {key: (DATA / "raw" / f"{key}.csv").read_bytes() for key in SERIES}
    pd.testing.assert_frame_equal(compile_series(raw), snapshot())
    results = calculate(snapshot(), DEFAULT_BASE)
    assert results.loc[DEFAULT_BASE, "misalignment"] == 0
    assert results["uip_realised"].tail(12).isna().all()
    assert results["india_cpi"].last_valid_index() < results["spot"].last_valid_index()
