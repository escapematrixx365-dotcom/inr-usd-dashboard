# Three-minute presentation script

### 0:00–0:35 · Set up the dashboard

This dashboard asks three questions about the rupee and the dollar. How far is the market exchange rate from relative purchasing power parity? Would an unhedged investor borrowing dollars and investing in rupees have made money? And do differences in inflation move with differences in nominal interest rates?

I use five monthly FRED series from January 2011 onward. Spot is quoted in rupees per dollar, so a higher number means a weaker rupee. The bundled data reach October 2026 for spot and rates, while the requested India CPI series ends in March 2025.

### 0:35–1:20 · Purchasing power parity

[Open PPP & Misalignment, with January 2012 as the base.]

Relative PPP adjusts the base exchange rate for the growth of Indian prices relative to U.S. prices. In March 2025, the latest month with both CPI readings, actual spot was 86.52 rupees per dollar. The PPP estimate was 75.19. Actual spot was 15.06 percent above the estimate, so the dashboard classified the rupee as undervalued relative to that anchor.

The 1 percent tolerance on either side is an analytical assumption. Moving the base month changes the estimate. The newer October 2026 market quote of 95.52 is displayed separately because there is no matching India CPI reading.

### 1:20–2:15 · Interest parity and carry

[Open Interest Parity & Carry.]

In October 2026, the Indian three-month rate was 5.61 percent and the U.S. rate was 4.12 percent, giving India a 1.49 percentage-point yield advantage. Over the preceding year the rupee depreciated 8.09 percent. Using average rates over that holding period, the approximate dollar-funded carry return was minus 6.10 percent, or 93.90 on an index where 100 is break-even. Currency depreciation outweighed the yield advantage.

The uncovered parity chart matches each starting yield spread to the next 12 months of realised currency movement. The three-month covered parity calculation gives 95.87 rupees per dollar for October 2026. That is a theoretical forward quote. An empirical test would require observed forward prices.

### 2:15–3:00 · Fisher diagnostic and conclusion

[Open International Fisher Effect, then Dataset & Methodology.]

Across 158 matched months, the inflation and nominal interest differentials had a correlation of 0.686. The regression slope was 0.512, and R squared was 0.470. The positive slope is consistent with the predicted direction. Its magnitude is about half the one-to-one benchmark.

Realised CPI inflation stands in for expected inflation, so the regression describes association. The dashboard makes the dates, assumptions and missing data visible. The methodology tab lets graders inspect the formulas and download the same monthly inputs used in the charts.
