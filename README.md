# INR–USD: International Parity & Currency Misalignment Dashboard

A university International Finance CIA project. The Streamlit dashboard examines relative purchasing power parity, uncovered USD-funded INR carry, covered and uncovered interest parity, and the inflation–interest relationship underlying the International Fisher Effect. The spot quote is INR per USD. An increase means INR depreciation.

## Run locally

Use Python 3.12 or 3.14. From the project root:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python -m streamlit run app.py
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`. Open the local URL printed by Streamlit. The app requires no API key or secrets.

## Deploy on Streamlit Community Cloud

1. Commit the complete project to a GitHub repository and push the intended branch. Include `.streamlit/config.toml` and the bundled `data/` directory.
2. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/) and connect the GitHub account that can access that repository.
3. Select **Create app**, then choose to deploy from GitHub. Enter the repository in `owner/repository` format, select the branch containing the project, and set **Main file path** to `app.py`.
4. Under **Advanced settings**, select **Python 3.12 or 3.14**. Leave **Secrets** empty. Choose an available app URL and select **Deploy**.
5. Open the resulting `.streamlit.app` URL. Check that the four tabs load, the data-source label identifies live FRED or the bundled snapshot, and both CSV buttons download the full dataset. If the app is for graders, verify the URL from a signed-out browser after setting app access as required.

## Data and replication

The app automatically downloads five monthly, not seasonally adjusted series using FRED's public graph CSV endpoint and caches the compiled results for one hour. If a series fetch or validation fails, it uses the complete, explicitly labelled bundled snapshot and retries after a five-minute cooldown. To refresh the committed source files from FRED, run `python parity.py`. The untouched CSV responses requested from January 2011 onward are under `data/raw/`. The compiled CSV is a full monthly calendar with one column per series and blanks for missing values. There is no interpolation or forward-filling.

| FRED series | CSV column and units | Publisher | Full FRED observations verified | First included observation |
| --- | --- | --- | --- | --- |
| [EXINUS](https://fred.stlouisfed.org/series/EXINUS) | `spot`, INR per USD, monthly average | Federal Reserve Board | Jan 1973 to Oct 2026 | Jan 2011 |
| [INDCPIALLMINMEI](https://fred.stlouisfed.org/series/INDCPIALLMINMEI) | `india_cpi`, 2015 = 100 | OECD | Jan 1957 to Mar 2025 | Jan 2011 |
| [CPIAUCNS](https://fred.stlouisfed.org/series/CPIAUCNS) | `us_cpi`, 1982–84 = 100 | U.S. Bureau of Labor Statistics | Jan 1913 to Oct 2026 | Jan 2011 |
| [INDIR3TIB01STM](https://fred.stlouisfed.org/series/INDIR3TIB01STM) | `india_rate`, annualised percent, three-month | OECD | Nov 2011 to Oct 2026 | Nov 2011 |
| [IR3TIB01USM156N](https://fred.stlouisfed.org/series/IR3TIB01USM156N) | `us_rate`, annualised percent, three-month | OECD | Jun 1964 to Oct 2026 | Jan 2011 |

Metadata and full-history coverage verified on 1 December 2026. The bundled snapshot covers 190 calendar months from January 2011 to October 2026. FRED and the original publishers may revise observations, and live data may differ from the presentation script.

## Analysis conventions

- PPP defaults to January 2012. The ±1% band is an analytical assumption, and valuation is relative to that base. The latest actual spot and the latest PPP-matched actual spot may have different dates.
- Annual changes use exact 12-calendar-month lags. Carry uses the mean of twelve observed annualised three-month rates for each country, from the month after entry through the exit month, combined with the spot change. The index is a holding-period return expressed on a base of 100.
- UIP dates each point at entry and pairs its start-month yield differential with the realised spot change over the subsequent 12 months. Both endpoints must fall inside the selected date window. Three-month rates proxy a 12-month differential. This is a retrospective diagnostic using revised economic data.
- The theoretical CIP forward applies simple interest for one quarter. The dataset has no observed forward quotes for an empirical CIP test.
- The Fisher diagnostic regresses the nominal yield spread on the realised annual inflation spread for matched months and plots the one-to-one line. Realised inflation proxies expected inflation. The statistics are descriptive, especially given overlapping annual changes and mismatched maturities.

## Submission files

- `app.py` is the dashboard. `parity.py` handles data and calculations.
- `data/compiled_fred_dataset.csv` and `data/raw/` provide the submission snapshot and original downloads.
- `methodology.docx` documents the method, source mappings and analytical rules in two pages.
- `presentation_script.md` contains a three-minute walkthrough of the bundled results.
- `tests/test_calculations.py` covers formulas, quote direction, thresholds, alignment, missing inputs, regression and CSV compilation.
