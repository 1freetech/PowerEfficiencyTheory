# Open questions

Places where published statements differ, and claims nobody has tested yet.

## Differences between published articles

### 1. Where the four-year measurement starts

- **Date of the price low:** Four-Year Interval Standard, Physical Price Explained, Fundamentals, Beyond Softwar, Equation (IV)
- **Window boundary, `t − 4 years`:** Foundational Equations, Retrospective and Prospective Standard, Relative Price Equation, R-PEI

This repository uses the window boundary, because Foundational Equations says it clarifies the earlier convention. The earlier articles still show the old one, and so does the pinned Lexicon commit behind V21's definitions table. V21's table has been corrected here.

### 2. Which hashrate to use

Published readings use difficulty-implied hashrate. The rule since December 26 requires block-derived hashrate. In the December 5 sensitivity article, changing only the final figure from 1,038.6 to 967.9 EH/s moved the result from about $149,874 to $139,672, or −6.8%. That test mixed bases on purpose.

### 3. Which price low to use

| Physical price | Used by | Note |
|---:|---|---|
| $15,766 / $15,800 | November and early December charts | November 2022 low, carried forward |
| $16,547.50 | R-PEI, December 22 | Lowest close in the rolling window |
| $39,507.37 | Year-end 2027 projection | Lowest close known so far in the 2023–2027 window |

The last figure changes if bitcoin closes lower before December 31, 2027.

### 4. Lag parameters

| Use | Initial lag | Annual decay |
|---|---:|---:|
| Reference projection | 50% | 10% |
| Awareness illustration | 100% | 10% |
| Infrastructure Singularity | 70.2% (observed) | 5% (Part II), 3% (Part III) |

None has been estimated from data. The choice between 3% and 5% changes the modeled 2036 price by about $60,000.

### 5. The 2027 projection's inputs

It starts from the S21 Hyd at 16 J/TH, while the November chart uses 17.5 J/TH for late 2023. It also compares a benchmark based on seven-day average hashrate with a December 2026 gap based on difficulty.

### 6. When does mining reach 1 J/TH

Published ranges include 2033–2036, 2036, 2033–2039, 2033–2046, and by 2040, with market recognition possibly as late as 2060. A constant 8.3% annual reduction gives 2051 from 9.5 J/TH in 2025, or 2052 from 8.9 J/TH in 2026.

### 7. Older readings

The 12- and 18-month bitcoin readings and the September 2026 altcoin readings used yearly-low conventions that the four-year standard replaced. Treat them as supplementary.

## Untested claims

- **Does divergence predict returns?** No out-of-sample test has been published.
- **Is PEI better than something simpler?** It needs comparison with hashrate alone, a price trend, stock-to-flow and a random walk.
- **Which way does causality run?** Price attracts hashrate, and PEI multiplies by hashrate growth.
- **Does the price low carry information?** The result scales directly with one extreme observation.
- **How sensitive is the result to the efficiency input?** It uses the leading machine's rating, not the fleet's.
- **Does awareness drive lag decay?** The hypothesis needs a measurable definition of awareness first.

### A minimum backtest

1. Fix the hashrate estimator, price source and efficiency series before looking at results.
2. Compute R₄ for each date using only data available on that date.
3. Compare divergence with returns over the following one to four years.
4. Report the same statistics for the simpler models, on the same dates.
5. Adjust for overlapping windows. Four-year windows since 2013 give only about three independent samples.
