# The two singularities

## Bitcoin Mining Singularity

The point at which mining hardware reaches **1 J/TH**. It is an engineering milestone, not a physical limit. Landauer's principle sets a minimum of about 2.8 × 10⁻²¹ J per erased bit at room temperature. That is a cost per erased bit, so it does not give one fixed minimum per hash.

Leading rated efficiency improved from 98 J/TH in 2016 to 8.9 J/TH in 2026, about 11-fold or 27.1% a year in hashes per joule.

When 1 J/TH arrives depends almost entirely on the assumed rate. These are first whole years at or below 1 J/TH, starting from 8.9 J/TH in 2026:

| Annual reduction in J/TH | Year |
|---:|---:|
| 8.3% | 2052 |
| 14% | 2041 |
| 21% | 2036 |
| 25% | 2034 |

Published estimates vary in the same way. See [open questions](OPEN_QUESTIONS.md#6-when-does-mining-reach-1-jth).

## Infrastructure Singularity

A proposed economic inflection point at which mining's break-even electricity rate sustainably exceeds the commercial power rates available to a substantially broader range of operators, with enough margin for infrastructure and equipment. The test is daily income minus `kW × 24 × tariff`.

It depends on price, network hashrate, subsidy and machine efficiency together, so reaching 1 J/TH does not guarantee it.

### Published scenarios

Parts II and III start from the December 22, 2026 difficulty benchmark: R-PEI $152,251, bitcoin $45,378.20, network 964.05 EH/s. Both R-PEI and network hashrate then grow 15% a year. The gap closes at a chosen annual rate.

| December | R-PEI | Price, constant gap | Price, 3% gap decay | Price, 5% gap decay |
|---:|---:|---:|---:|---:|
| 2033 | $404,991 | $120,707 | $175,294 | $206,465 |
| 2036 | $615,940 | $183,580 | $297,107 | $357,070 |
| 2039 | $936,768 | $279,202 | $494,209 | $599,212 |
| 2040 | $1,077,283 | $321,083 | $583,608 | $708,503 |

The constant-gap prices for 2033 and 2039 and the 5% price for 2040 are computed here with the same formula. The rest are published.

Examples at 7¢/kWh in December 2036, after the 2036 halving:

| Machine | Price path | Daily margin |
|---|---|---:|
| 10 PH/s, 1 J/TH (10 kW) | 3% decay | $26.05 |
| 10 PH/s, 1 J/TH (10 kW) | Constant gap | $9.68 |
| 2 PH/s, 1.5 J/TH (3 kW) | 5% decay | $5.26 |
| 2 PH/s, 5 J/TH (10 kW) | 5% decay | −$6.50 |

These margins count subsidy revenue and electricity only. They leave out transaction fees, hardware, cooling, repairs, pool fees, downtime, financing and tax. Halvings are assumed in April 2028, 2032, 2036 and 2040. For comparison, the average US commercial rate was 14.53¢/kWh in July 2026 (EIA), about twice the modeled tariff.

## Year-end 2027 projection

The [December 27, 2026 article](https://bitcoinversus.tech/2026/12/27/bitcoin-price-projection-2027-power-efficiency-theory/) targets $70,000 on December 31, 2027, with a range of $45,000 to $95,000.

- Benchmark: a $39,507.37 low (January 22, 2024), hashrate from 516 to an assumed 1,050 EH/s, and efficiency from 16 to an assumed 7.65 J/TH. The result is $168,142.
- $70,000 is 58.4% below that benchmark. It assumes about 16.9% of the December 2026 gap closes in a year.
- A 3–5% closure would give roughly $53,600 to $56,000. The higher target is a judgment about demand.
