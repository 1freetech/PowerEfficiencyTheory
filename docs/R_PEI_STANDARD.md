# Rolling PEI (R-PEI) standard

R-PEI is the relative price recomputed daily over a rolling 48-month window. Both window boundaries move forward one day at a time.

## Current rule (since December 26, 2026)

1. Use **block-derived hashrate at both boundaries, with the same averaging interval**.
2. Show the difficulty-implied hashrate as a separately labeled benchmark. It stays fixed between difficulty adjustments, so it cannot reflect daily change.
3. Never put one basis at the start and another at the end.

**Status: no validated reading exists yet under this rule.** The site had not completed verification of its first block-derived calculation when this page was written on December 27, 2026.

## Evidence required for each reading

- Exact difficulty at both boundaries, with epoch and next adjustment status
- Block-derived hashrate at both boundaries, with averaging interval
- Lowest daily close in the window, with date
- Highest intraday price in the window, with date
- Spot price, with timestamp and venue
- Leading machine's rated J/TH at both boundaries, with availability
- For each input: source, retrieval time, and whether it changed

Do not publish while any input is unresolved. Recalculate even if nothing changed.

## Published readings

[`data/published_readings.json`](../data/published_readings.json) holds the inputs. `python pei_core.py` recomputes each one.

| Date | Physical price | Multiplier | Relative price | Actual price | Divergence | Status |
|---|---:|---:|---:|---:|---:|---|
| Nov 25, 2026 | $15,766 | 8.81× | $138,966 | $60,382 | −56.6% | Illustration |
| Dec 3, 2026 | $15,800 | 9.49× | $149,900 | $51,700 | −65.5% | Illustration |
| Dec 4, 2026 | $15,800 | 9.49× | $149,900 | $51,100 | −65.9% | Illustration |
| Dec 5, 2026 | $15,800 | 9.49× | $149,900 | $42,000 | −72.0% | Illustration |
| Dec 6, 2026 | $15,800 | 9.49× | $149,900 | $46,300 | −69.1% | Illustration |
| Dec 22, 2026 | $16,547.50 | 9.20× | $152,251 | $45,378 | −70.2% | R-PEI brief |

All six use difficulty-implied hashrate, so they are benchmark readings under the current rule.

- The November 25 chart spans four years and four days.
- The December 3–6 charts carry forward a November 2022 low that had already left the rolling window. The December 22 low is the December 31, 2022 close, inside its window.
- The December 24 and 25 charts mixed a block-derived endpoint with a difficulty-implied start and are not comparable. The December 26 brief was withdrawn because it used the difficulty benchmark as the daily input. This repository does not list those three values.

## Supplementary readings

Readings over 12, 18 or 24 months are not PEI-4 readings. The October 12, 2026 comparison shows how much the window matters: the multiplier was 0.997× over 12 months, 2.436× over 24 and 9.672× over 48.
