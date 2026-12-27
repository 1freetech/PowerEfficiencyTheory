# Model Assumptions

## Purpose
Power Efficiency Theory (PEI) is a research/scenario framework for studying how growth in productive computational power and improvements in energy efficiency can compound over time. The simulators do not produce a Bitcoin price forecast, miner profit-and-loss model, or investment recommendation.

BitcoinVersus.tech has separately published a $70,000 year-end 2027 projection that uses PEI as a benchmark. Its target depends on a judgment about how much of the gap buyers will close, which the equations do not supply. See [open questions](docs/OPEN_QUESTIONS.md).

This file covers the simulators. The published measurement standard, which `pei_core.py` implements, is in [docs/EQUATIONS.md](docs/EQUATIONS.md).

## Core deterministic model
For year index `x`:

- power multiplier: `(1 + p)^x`
- efficiency multiplier: `(1 / (1 - e))^x`
- combined PEI multiplier: `((1 + p) / (1 - e))^x`
- lag factor: `1 - L * (1 - d)^x`
- unlagged PEI value: `V0 * PEI multiplier`
- lag-adjusted PEI value: `unlagged PEI value * lag factor`

`V0` is the reference value before the convergence/lag adjustment. In V17 the lag factor was applied from x = 0; V18 replaces that convention with the projection-only adjustment below. The unlagged PEI path remains unchanged.

## Power and efficiency
`p` is the assumed annual growth rate in productive computational power. `e` is the assumed annual improvement in energy required per unit of output, represented as an efficiency multiplier of `1 / (1 - e)`. These are model inputs, not guaranteed future rates.

## Lag / convergence
`L` represents the initial gap between the theoretical PEI path and the lag-adjusted path. `d` controls how quickly that gap decays. Inputs are constrained to economically interpretable ranges so the lag factor cannot create a negative modeled value.

## Pathwise Monte Carlo uncertainty
The PEI uncertainty band now simulates compounded paths rather than adding independent noise to each chart point. Each path draws annual power-growth and efficiency-improvement rates around the user inputs and draws a path-level lag-decay rate. P10, P50, and P90 therefore reflect uncertainty that accumulates through time.

The Monte Carlo layer is still an assumption-driven sensitivity model. Its distributions are not calibrated to a claim of historical return probabilities unless separate empirical calibration is supplied.

## Network-regime overlay
The network-regime layer is a directional proxy that adds uncertain:
- network difficulty growth
- transaction-fee pressure
- energy-price pressure
- PEI power growth
- PEI efficiency improvement

These variables compound through time. The lag factor is applied once to each modeled year rather than repeatedly multiplying the prior year's lagged value.

The network-regime output is **not** a full Bitcoin mining economics model. Difficulty, fees, and energy prices are simplified proxies rather than exact protocol, fleet, accounting, or market models.

## Not yet modeled explicitly
The repository does not yet claim to fully model:
- Bitcoin subsidy halvings and issuance schedule
- transaction-fee distributions by block or cycle
- ASIC purchase price, depreciation, financing, and replacement schedules
- fleet-level uptime, curtailment, pool fees, repairs, and hosting contracts
- geographic power-market structure and demand-response revenue
- taxes, capital structure, or corporate overhead
- empirically calibrated covariance among PEI, difficulty, fees, energy, and market price

## Chart interpretation
The primary chart distinguishes:
- unlagged theoretical PEI value
- lag-adjusted PEI value
- pathwise Monte Carlo P10–P90 band
- Monte Carlo P50
- optional observed-market benchmark supplied by the user

The driver panel separately shows power, efficiency, and combined PEI multipliers plus the lag factor. This decomposition is intended to make the assumptions auditable instead of hiding them inside one projected line.

## Recommended future upgrades
- empirical calibration against historical hashrate and ASIC efficiency series
- explicit Bitcoin subsidy/fee revenue model
- fleet-turnover and ASIC-generation trajectories
- geographic energy-cost and curtailment scenarios
- covariance/correlation assumptions for stochastic drivers
- backtesting and out-of-sample error reporting


## Measured and simulated PEI are different things

| | Measured (retrospective) | Simulated (V17, V18, V21) |
|---|---|---|
| Starting price | Lowest market price in the 48 months before the valuation date | User input `V0` |
| Growth rates | Derived from hashrate and J/TH at the two window boundaries | User inputs `p` and `e` |
| Lag | None | `1 - L * (1 - d)^a` from the first projection year |
| Horizon | Exactly four calendar years | Any |

The 50% initial lag and 10% annual decay are reference assumptions. They have not been fitted to market data.

V21 keeps the V18 timing rules below and adds an embedded definitions table and `valuation_divergence`. Run it with `python PowerVTheory21.0.py --validate`.

## V18 projection-only convergence and optional contractions

Use `python PowerVTheory18.0.py` for the simulator GUI, `python PowerVTheory18.0.py --validate --iterations 1000` for headless simulator output, and `python audit_pei_repository.py` (or `python PowerVTheory18.0.py --audit`) for repository consistency. Audit defaults to the script directory; `--repo` overrides it. Empty scans fail with exit 2; detected consistency failures return 1.

Let y_f be the first projection year (defaults to next calendar year) and a = y - y_f. For a < 0, both adjustment multipliers equal 1. For a >= 0, convergence is `1 - L * (1 - d)^a`. This does not modify measured historical PEI, the unlagged path or the observed benchmark.

The optional contraction multiplier is 1 except at positive multiples of the selected interval k, where it is `1 - S * (1 - c)^(a/k - 1)`. S is the initial shock severity and c the per-event severity decay. The default interval is 7 years, severity 0% (disabled), and severity decay 15%; these are editable illustrative assumptions, not empirically calibrated values. Shocks last one annual observation and are applied once, not recursively to accumulated values.

The lag/shock-adjusted value equals unlagged PEI times both multipliers. Deterministic, Monte Carlo and network-regime models use the same adjustment timing; Monte Carlo retains its path-level lag decay uncertainty. The old V18 validation JSON was generated by the former repository audit, not the simulator. Regenerate it with the simulator validation command before treating it as runtime evidence. Separate audit artifacts now use power_efficiency_repository_audit.json and power_efficiency_repository_audit_summary.txt.
