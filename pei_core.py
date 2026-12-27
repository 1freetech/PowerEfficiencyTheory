"""Power Efficiency Theory (PEI) reference implementation.

Implements the published equations from BitcoinVersus.tech exactly as defined in
docs/EQUATIONS.md, with no third-party dependencies.

    python pei_core.py            recompute every published figure and compare
    python pei_core.py --json     the same report as JSON

PEI is an experimental valuation hypothesis. Reproducing a published figure shows
that the arithmetic is right, not that the model predicts market prices.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Iterable

INTERVAL_YEARS = 4  # Four-Year Interval Standard: 48 calendar months
REFERENCE_INITIAL_LAG = 0.50  # assumption, not a measured constant
REFERENCE_LAG_DECAY = 0.10  # assumption, not a measured constant
SINGULARITY_JTH = 1.0

BLOCK_DERIVED = "block_derived"
DIFFICULTY_IMPLIED = "difficulty_implied"

DATA_FILE = Path(__file__).resolve().parent / "data" / "published_readings.json"


def _positive(**values: float) -> None:
    for name, value in values.items():
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be positive and finite, got {value!r}")


def _fraction(**values: float) -> None:
    for name, value in values.items():
        if not 0 <= value <= 1:
            raise ValueError(f"{name} must be between 0 and 1, got {value!r}")


# --- Measurement -----------------------------------------------------------

@dataclass(frozen=True)
class Endpoint:
    """One boundary of the four-year interval.

    basis names the hashrate estimator, for example "block_derived:7d" or
    "difficulty_implied". Both endpoints must use the same one.
    """

    hashrate_ehs: float
    efficiency_jth: float
    basis: str

    def __post_init__(self) -> None:
        _positive(hashrate_ehs=self.hashrate_ehs, efficiency_jth=self.efficiency_jth)
        if not self.basis:
            raise ValueError("basis must name the hashrate estimator")


def difficulty_implied_hashrate(difficulty: float, block_seconds: float = 600) -> float:
    """H = D x 2^32 / block_seconds, in EH/s. A benchmark, not observed activity."""
    _positive(difficulty=difficulty, block_seconds=block_seconds)
    return difficulty * 2**32 / block_seconds / 1e18


def add_years(day: date, years: int) -> date:
    """Calendar anniversary; February 29 maps to February 28 in non-leap years."""
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


def physical_price(prices: Iterable[tuple[date, float]], valuation_date: date) -> tuple[date, float]:
    """P4(t): lowest price in W(t) = [t - 4 years, t); earliest date wins a tie.

    Rejects a series that does not reach both ends of the window. It cannot detect
    gaps in the middle, so the caller must supply a complete series.
    """
    start = add_years(valuation_date, -INTERVAL_YEARS)
    window = sorted((d, p) for d, p in prices if start <= d < valuation_date)
    if not window:
        raise ValueError("no prices inside the 48-month window")
    if window[0][0] != start or (valuation_date - window[-1][0]).days > 1:
        raise ValueError("price series does not cover the complete 48-month window")
    for _, price in window:
        _positive(price=price)
    return min(window, key=lambda row: (row[1], row[0]))


# --- Core equations --------------------------------------------------------

def pei_multiplier(start: Endpoint, end: Endpoint) -> float:
    """PEI4 = C4 x E4 = (H1 / H0) x (J0 / J1). Mixed hashrate bases are refused."""
    if start.basis != end.basis:
        raise ValueError(
            f"mixed hashrate basis: {start.basis!r} vs {end.basis!r}; "
            "both endpoints must use the same estimator and averaging interval"
        )
    return (end.hashrate_ehs / start.hashrate_ehs) * (start.efficiency_jth / end.efficiency_jth)


def relative_price(physical: float, start: Endpoint, end: Endpoint) -> float:
    """Retrospective R4(t) = P4(t) x PEI4(t). No lag adjustment."""
    _positive(physical=physical)
    return physical * pei_multiplier(start, end)


def annual_rates(start: Endpoint, end: Endpoint, years: float = INTERVAL_YEARS) -> tuple[float, float]:
    """(p, e): annual throughput growth and annual reduction in energy per hash."""
    _positive(years=years)
    pei_multiplier(start, end)  # basis check
    p = (end.hashrate_ehs / start.hashrate_ehs) ** (1 / years) - 1
    e = 1 - (end.efficiency_jth / start.efficiency_jth) ** (1 / years)
    return p, e


def compound_price(physical: float, p: float, e: float, years: float = INTERVAL_YEARS) -> float:
    """P0 x [(1 + p) / (1 - e)]^years. Unlagged."""
    _positive(physical=physical, growth_factor=1 + p, energy_factor=1 - e)
    return physical * ((1 + p) / (1 - e)) ** years


def remaining_lag(initial_lag: float, decay: float, years: float) -> float:
    """L(a) = L0 x (1 - d)^a."""
    _fraction(initial_lag=initial_lag, decay=decay)
    if years < 0:
        raise ValueError("lag applies only from the forecast origin onward")
    return initial_lag * (1 - decay) ** years


def recognition_factor(initial_lag: float, decay: float, years: float) -> float:
    """F(a) = 1 - L(a)."""
    return 1 - remaining_lag(initial_lag, decay, years)


def prospective_price(
    physical: float,
    p: float,
    e: float,
    initial_lag: float = REFERENCE_INITIAL_LAG,
    decay: float = REFERENCE_LAG_DECAY,
    years: float = INTERVAL_YEARS,
) -> float:
    """Lag-adjusted projection. The lag is applied once, at the target date."""
    return compound_price(physical, p, e, years) * recognition_factor(initial_lag, decay, years)


def divergence(actual: float, relative: float) -> float:
    """D4 = 100 x (A - R4) / R4. Negative means the market is below the model."""
    _positive(actual=actual, relative=relative)
    return 100 * (actual - relative) / relative


# --- Scenarios -------------------------------------------------------------

def implied_price(index_now: float, actual_now: float, index_growth: float, decay: float, years: float) -> float:
    """Infrastructure Singularity path: R grows, the observed gap decays.

    decay=0 is the constant-divergence case.
    """
    gap = -divergence(actual_now, index_now) / 100
    return index_now * (1 + index_growth) ** years * recognition_factor(gap, decay, years)


def years_to_efficiency(start_jth: float, annual_reduction: float, target_jth: float = SINGULARITY_JTH) -> int:
    """First whole year at or below the target under a constant annual reduction."""
    _positive(start_jth=start_jth, target_jth=target_jth)
    if start_jth <= target_jth:
        return 0
    if not 0 < annual_reduction < 1:
        raise ValueError("annual_reduction must be between 0 and 1")
    return math.ceil(math.log(target_jth / start_jth) / math.log(1 - annual_reduction) - 1e-12)


def daily_revenue(machine_phs: float, network_ehs: float, price: float, subsidy_btc: float) -> float:
    """Expected daily block-subsidy revenue in USD at 144 blocks a day; fees excluded."""
    _positive(machine_phs=machine_phs, network_ehs=network_ehs, price=price, subsidy_btc=subsidy_btc)
    return 144 * subsidy_btc * price * machine_phs / (network_ehs * 1000)


def daily_electricity(machine_phs: float, efficiency_jth: float, usd_per_kwh: float) -> float:
    """PH/s x J/TH is kilowatts, so daily cost = kW x 24 x tariff."""
    _positive(machine_phs=machine_phs, efficiency_jth=efficiency_jth)
    return machine_phs * efficiency_jth * 24 * usd_per_kwh


def break_even_tariff(machine_phs: float, efficiency_jth: float, revenue: float) -> float:
    """Electricity-only break-even in USD per kWh."""
    _positive(machine_phs=machine_phs, efficiency_jth=efficiency_jth)
    return revenue / (machine_phs * efficiency_jth * 24)


# --- Reproduction of published figures -------------------------------------

def reproduce(data: dict) -> list[dict]:
    """Recompute published figures; each row carries published, computed and ok."""
    rows: list[dict] = []

    def check(name: str, published: float, computed: float, tolerance: float) -> None:
        rows.append({
            "check": name,
            "published": published,
            "computed": computed,
            "tolerance": tolerance,
            "ok": abs(published - computed) <= tolerance,
        })

    for r in data["readings"]:
        start, end = r["start"], r["end"]
        computed = relative_price(
            r["physical_price"],
            Endpoint(start["ehs"], start["jth"], start["basis"]),
            Endpoint(end["ehs"], end["jth"], end["basis"]),
        )
        check(f"{r['date']} relative price", r["relative_price"], computed, r["tolerance"])
        check(f"{r['date']} divergence %", r["divergence_pct"],
              divergence(r["actual_price"], r["relative_price"]), 0.1)

    for d in data["difficulty"]:
        check(f"difficulty {d['difficulty_t']} T in EH/s", d["ehs"],
              difficulty_implied_hashrate(d["difficulty_t"] * 1e12), d["tolerance"])

    check("reference recognition factor after 4 years", 0.67195, recognition_factor(0.5, 0.1, 4), 1e-9)
    check("worked example, original equation", 31605, compound_price(10000, 0.20, 0.10), 1)
    check("worked example, updated equation", 21237, prospective_price(10000, 0.20, 0.10), 1)

    s = data["infrastructure_singularity"]
    for row in s["paths"]:
        n = row["year"] - 2026
        label = f"{row['year']} price, {row['decay']:.0%} gap decay"
        check(label, row["price"],
              implied_price(s["index"], s["actual"], s["index_growth"], row["decay"], n), 2)
    for m in s["machines"]:
        n = m["year"] - 2026
        price = m["price"]
        revenue = daily_revenue(m["phs"], s["network_ehs"] * (1 + s["network_growth"]) ** n, price, m["subsidy"])
        check(f"{m['year']} margin, {m['label']}", m["margin"],
              revenue - daily_electricity(m["phs"], m["jth"], m["tariff"]), 0.02)

    f = data["projection_2027"]
    basis = "block_derived:7d"
    model = relative_price(f["physical_price"], Endpoint(516, 16, basis), Endpoint(1050, 7.65, basis))
    check("year-end 2027 model benchmark", f["relative_price"], model, 5)
    check("year-end 2027 target gap %", f["target_divergence_pct"], divergence(f["target"], model), 0.1)
    for m in f["margins"]:
        check(f"2027 margin at ${m['price']:,}, {m['jth']} J/TH", m["margin"],
              daily_revenue(1, 1050, m["price"], 3.125) - daily_electricity(1, m["jth"], 0.06), 0.01)
    return rows


def load_data(path: Path = DATA_FILE) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Recompute published PEI figures")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    args = parser.parse_args(argv)
    rows = reproduce(load_data())
    failed = [r for r in rows if not r["ok"]]
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for r in rows:
            digits = 2 if abs(r["computed"]) >= 100 else 4
            status = "ok  " if r["ok"] else "FAIL"
            print(f"{status} {r['check']}: published {r['published']:,}, computed {r['computed']:,.{digits}f}")
        print(f"\n{len(rows) - len(failed)} of {len(rows)} published figures reproduced")
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
