# Power Efficiency Theory

## Intellectual foundation and original contribution

Power Efficiency Theory extends Jason P. Lowery’s Power Projection Thesis into the domain of valuation. Lowery’s February 2023 MIT thesis, [*Softwar*](https://dspace.mit.edu/entities/publication/8ac6037b-efd6-4ecd-a57f-2b75c965c889), supplies the biological power-projection premise and challenges the interpretation of Bitcoin through arbitrary software abstractions (sections 1.4.4–1.4.5). These premises are attributed to Lowery, not claimed as original contributions of Power Efficiency Theory.

Matthan Burton’s original proposition is that if the collective interpretation of Bitcoin is fundamentally incomplete or incorrect, the methodology used to measure its value may also be incomplete or incorrect. If Lowery’s interpretation is correct, a new and emerging valuation methodology should therefore account for the progression of Bitcoin’s underlying physical capabilities. Power Efficiency Theory proposes a mathematical methodology based on computational throughput and energy-efficiency progression. Its valuation equations remain independently testable hypotheses, not consequences proven by accepting Lowery’s thesis. Hashrate is computational throughput, not electrical power in watts; energy productivity is the reciprocal of energy per unit of computation.

**Power Projection Theory reinterprets Bitcoin. Power Efficiency Theory is an attempt to quantify the value of that reinterpretation.**

## The model in one equation

```text
relative price = physical price × (hashrate now / hashrate 4 years ago) × (J/TH 4 years ago / J/TH now)
```

The physical price is the lowest market price in the 48 months before the valuation date. Comparing the result with the actual market price gives the valuation divergence. Projections can also apply a lag, which measured readings never use.

**Example.** The December 22, 2026 reading started from $16,547.50. Hashrate rose from 253.1 to 964.05 EH/s and leading efficiency improved from 21.5 to 8.9 J/TH, a combined 9.20×. The relative price was $152,251 against a market price of $45,378, a divergence of −70.2%.

That reading uses difficulty-implied hashrate. Since December 26, 2026 the daily standard requires block-derived hashrate at both ends, and no verified reading exists on that basis yet. See the [R-PEI standard](docs/R_PEI_STANDARD.md).

## Status

PEI is an experimental valuation hypothesis. It is not a physical law, price floor or investment advice, and no out-of-sample test of its predictive value has been published. The [open questions](docs/OPEN_QUESTIONS.md) list what is untested and where published articles disagree.

## Quick start

Python 3.10 or later. The core needs no other packages.

```bash
python pei_core.py                                     # recompute the published figures
python -m unittest discover -s tests                   # run the tests
python PowerVTheory21.0.py --validate                  # simulator without the window
python PowerVTheory21.0.py                             # simulator (needs tkinter and matplotlib)
```

```python
from pei_core import Endpoint, relative_price, divergence

start = Endpoint(hashrate_ehs=253.1167, efficiency_jth=21.5, basis="difficulty_implied")
end = Endpoint(hashrate_ehs=964.05, efficiency_jth=8.9, basis="difficulty_implied")

model = relative_price(16547.50, start, end)   # about 152,251
divergence(45378.20, model)                    # about -70.2
```

Using a different `basis` at each end raises an error.

## Documentation

| File | Contents |
|---|---|
| [Theory](docs/THEORY.md) | Foundation, propositions, definitions, limits |
| [Equations](docs/EQUATIONS.md) | Every current equation, with worked examples |
| [R-PEI standard](docs/R_PEI_STANDARD.md) | Daily measurement rule and published readings |
| [Singularities](docs/SINGULARITY.md) | 1 J/TH, the Infrastructure Singularity, the 2027 projection |
| [Open questions](docs/OPEN_QUESTIONS.md) | Conflicts between articles, untested claims, a proposed backtest |
| [Chronology](docs/CHRONOLOGY.md) | How the equation changed, and an article index |
| [Model assumptions](MODEL_ASSUMPTIONS.md) | Simulator rules and their limits |

`pei_core.py` is the reference implementation, and `data/published_readings.json` holds the published inputs. `PowerVTheory21.0.py` is the current simulator; earlier versions are kept as history, and `python audit_pei_repository.py` checks that their version labels agree. Selected articles are archived in `research/` and `archives/`.

## Model overview (original description)

Power Efficiency Theory proposes that the value of a computational system scales with its computational energy productivity, defined as the amount of computation produced per unit of energy. In Bitcoin mining this relationship can be expressed through the interaction between computational power (hashrate) and energy efficiency (Joules per Terahash). If computational power increases while efficiency remains constant, the system produces more work and its productive capacity rises. If energy efficiency improves while computational power remains constant, the same computational work can be produced using less energy, which also increases productivity. Because either improvement increases the ratio of computation to energy input, the intrinsic productive value of the machine or protocol increases as this ratio compounds over time. This Python model explores how these interacting variables evolve over time and how their compounding relationship may influence the structural value of computational systems such as Bitcoin mining hardware and the Bitcoin network itself.

## Editorial governance

Articles about PEI follow the [Master Recursive Learning & Content Engineer v16.9](https://github.com/1freetech/Bitcoinversus.tech/blob/main/editorial/MASTER_RECURSIVE_LEARNING_CONTENT_ENGINEER_V16.9_FULL.md): the four-year standard and its notation, source-backed inputs, defined variables, and a clear line between hypotheses and results. It does not change the mathematical model.
