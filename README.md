# INR–USD Parity & Misalignment Dashboard

A three-tab Streamlit dashboard using monthly observations from FRED.

## Run locally

1. Install Python 3.10+.
2. Open a terminal in this folder.
3. Run:

   ```bash
   pip install -r requirements.txt
   streamlit run app.py
   ```

4. Open the local URL printed in the terminal (usually http://localhost:8501).
5. In the **Dataset & Sources** tab, click **Download compiled dataset (CSV)**.

The app retrieves monthly CSV data from FRED and caches it for 24 hours. No FRED API key is used.

## Publish a shareable link

1. Create a GitHub repository and upload `app.py` and `requirements.txt`.
2. Go to https://share.streamlit.io/ and sign in with GitHub.
3. Choose **Create app**, select your repository, branch, and `app.py` as the entrypoint, then deploy.
4. Copy the resulting `*.streamlit.app` URL for submission.

## FRED series used

| Field | Series ID | FRED page |
|---|---|---|
| INR per USD spot | EXINUS | https://fred.stlouisfed.org/series/EXINUS |
| India CPI | INDCPIALLMINMEI | https://fred.stlouisfed.org/series/INDCPIALLMINMEI |
| US CPI | CPIAUCNS | https://fred.stlouisfed.org/series/CPIAUCNS |
| India 3-month interbank rate | INDIR3TIB01STM | https://fred.stlouisfed.org/series/INDIR3TIB01STM |
| US 3-month interbank rate | IR3TIB01USM156N | https://fred.stlouisfed.org/series/IR3TIB01USM156N |

## Methodology and caveats

- Exchange rate quote: INR per USD. An increase in the quote is INR depreciation.
- Relative PPP: `E_PPP(t) = E(base) * (India_CPI(t)/India_CPI(base)) / (US_CPI(t)/US_CPI(base))`.
- Misalignment: `(Actual_Spot / PPP_Implied - 1) * 100`. Above +1% is labeled INR undervalued; below -1% is labeled INR overvalued; otherwise near PPP.
- Year-on-year inflation is calculated from monthly CPI indexes using a 12-month percentage change.
- Interest-rate differential is India minus US. The displayed FX change is the trailing 12-month percentage change in INR per USD; positive means INR depreciation.
- Carry return is an approximate one-year USD-funded INR carry return, using trailing 12-month average annualized rates and the observed spot conversion change.
- The spot and interest-rate series do not include matching forward rates. Therefore, the app does not claim to test covered interest parity (CIP).
- IFE uses realized year-on-year CPI inflation as a proxy for expected inflation. It is an ex-post diagnostic, not a clean test of ex-ante expectations.
- The India CPI series on FRED currently ends in March 2025. PPP and IFE charts consequently stop at the latest available India CPI month, while the interest/carry tab can extend further.
