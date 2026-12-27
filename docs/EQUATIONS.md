# Equations

The current equations, as set out in [Foundational Equations](https://bitcoinversus.tech/2026/11/26/power-efficiency-theory-equation-v-foundational-equations/). [`pei_core.py`](../pei_core.py) implements each one.

## Symbols

| Symbol | Meaning |
|---|---|
| `t` | Valuation date |
| `W(t)` | Window `[t − 4 years, t)`: includes the start, excludes the valuation date |
| `P₄(t)` | Physical price |
| `H` | Hashrate (EH/s) |
| `J` | Energy per terahash (J/TH), leading machine's manufacturer rating |
| `C₄`, `E₄` | Computational and efficiency progression over four years |
| `R₄` | Relative price |
| `A` | Actual price |
| `p`, `e` | Annual hashrate growth, annual reduction in J/TH |
| `L₀`, `d` | Initial lag, annual decay of the remaining lag |

## 1. Original compounding equation

```text
V(n) = V₀ × [(1 + p) / (1 − e)]ⁿ
```

$10,000 at p = 20% and e = 10% for four years gives $31,605.

## 2. Physical price

```text
P₄(t) = min P(s) for s in W(t)
```

State the venue, currency, sampling frequency, and whether prices are closes or intraday lows. If the low is tied, use the earliest date. If February 29 has no counterpart, use February 28. A yearly low does not qualify.

## 3. Relative price (retrospective)

```text
C₄ = H(t) / H(t − 4)
E₄ = J(t − 4) / J(t)
PEI₄ = C₄ × E₄
R₄(t) = P₄(t) × C₄ × E₄
```

Or, with annual rates:

```text
p = C₄^(1/4) − 1
e = 1 − (1 / E₄)^(1/4)
R₄(t) = P₄(t) × [(1 + p) / (1 − e)]⁴
```

The two forms are algebraically identical. No lag applies to a measured period.

**Endpoints.** Hashrate and efficiency are read at `t − 4 years` and `t`. The date of the price low does not move them. Earlier articles measured from the date of the low; the Foundational Equations article clarifies that convention.

**Same basis.** Both hashrates must use the same estimator and averaging interval. `pei_core.py` raises an error when they differ.

## 4. Prospective price

```text
R̂₄(t + 4 | t) = P₄(t) × [(1 + p̂) / (1 − ê)]⁴
```

The physical price stays fixed at its value on the forecast date.

## 5. Lag adjustment (projections only)

```text
L(a) = L₀ × (1 − d)^a
F(a) = 1 − L(a)
V̂₄(t + 4 | t) = R̂₄ × [1 − L₀(1 − d)⁴]
```

Apply the lag once, at the target date, never year by year. At `a = 0` the value is `V₀(1 − L₀)`, not `V₀`. With the 50% and 10% reference assumptions, F(4) = 0.67195, so the $31,605 example becomes $21,237.

## 6. Valuation divergence

```text
D₄ = 100 × (A − R₄) / R₄
```

An actual price of $60,000 against a relative price of $80,000 is −25%.

## 7. Gap-closing path

The Infrastructure Singularity series sets the initial lag to the observed divergence and projects a market price:

```text
P(y) = R(y) × [1 − L₀(1 − d)ⁿ],   L₀ = −D₄ / 100
```

With d = 0 the divergence stays constant and price grows at the same rate as the index.

## 8. Supporting measurements

```text
Difficulty-implied hashrate   H = D × 2³² / 600
Electrical power              kW = PH/s × J/TH
Daily electricity cost        kW × 24 × tariff
Daily subsidy revenue         144 × subsidy × price × (machine hashrate / network hashrate)
Break-even tariff             daily revenue / (kW × 24)
```
