"""Deterministic market replay, execution, and paired policy evaluation."""

from dataclasses import dataclass
from hashlib import sha256
from math import ceil, exp, sqrt
import random
from statistics import fmean, pstdev, stdev
from time import perf_counter_ns

from .model import Fill, Inventory, MarketEvent, MarketTick
from .strategy import AdaptiveMarketMaker, FixedSpreadMarketMaker

VALID_REGIMES = ("normal", "toxic", "mixed")
EXECUTION_SEED_XOR = 0x9E3779B9


@dataclass(frozen=True)
class SimulationResult:
    pnl: float
    fills: int
    final_inventory: int
    max_abs_inventory: int
    mean_abs_inventory: float
    max_drawdown: float
    mean_fill_markout: float
    pnl_volatility: float
    market_tape_hash: str


def _validate_run_inputs(seed: int, ticks: int, regime: str) -> None:
    if not isinstance(seed, int) or isinstance(seed, bool):
        raise ValueError("seed must be an integer")
    if not isinstance(ticks, int) or isinstance(ticks, bool) or ticks < 2:
        raise ValueError("ticks must be an integer of at least 2")
    if regime not in VALID_REGIMES:
        raise ValueError(f"unknown regime: {regime}")


def generate_market_tape(*, seed: int, ticks: int, regime: str = "mixed") -> tuple[MarketTick, ...]:
    """Generate exogenous market events independently of any policy or fills.

    Both policies in a benchmark receive the same immutable tape. Randomness
    used to decide whether a quote fills lives in a separate RNG stream.
    """
    _validate_run_inputs(seed, ticks, regime)
    market_rng = random.Random(seed)
    mid = 100.0
    latent = 0.0
    observed_flow = 0.0
    tape: list[MarketTick] = []
    for tick in range(ticks):
        stress = regime == "toxic" or (regime == "mixed" and tick % 2_000 >= 1_500)
        sigma = 0.14 if stress else 0.07
        latent = 0.86 * latent + market_rng.gauss(0.0, 0.34 if stress else 0.16)
        informed_probability = 0.38 if stress else 0.13
        informed = market_rng.random() < informed_probability
        noise_sign = 1 if market_rng.random() < 0.5 else -1
        flow_sign = (1 if latent >= 0 else -1) if informed else noise_sign

        # The current aggressor and latent signal remain hidden until after
        # this decision. The policy receives only completed signed flow.
        event = MarketEvent(tick, mid, observed_flow, sigma)
        jump = (0.055 if stress else 0.025) * flow_sign * (1.0 if informed else 0.15)
        next_mid = max(1.0, mid + market_rng.gauss(0.0, sigma) + jump)
        tape.append(MarketTick(event, flow_sign, informed, latent, next_mid))
        mid = next_mid
        observed_flow = float(flow_sign)
    return tuple(tape)


def _tape_hash(tape: tuple[MarketTick, ...]) -> str:
    digest = sha256()
    for item in tape:
        digest.update(repr((
            item.event.tick,
            item.event.mid,
            item.event.signed_flow,
            item.event.volatility,
            item.aggressor_sign,
            item.informed,
            item.latent_signal,
            item.next_mid,
        )).encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()


def _run_tape(policy: AdaptiveMarketMaker | FixedSpreadMarketMaker,
              tape: tuple[MarketTick, ...], *, seed: int) -> SimulationResult:
    execution_rng = random.Random(seed ^ EXECUTION_SEED_XOR)
    inventory = Inventory()
    equity: list[float] = []
    inventory_path: list[int] = []
    fills: list[Fill] = []
    mids: list[float] = []
    for item in tape:
        event = item.event
        quote = policy.quote(event, inventory.quantity)
        # Draw once on every tick so a policy that suppresses one side does
        # not shift subsequent execution randomness.
        fill_draw = execution_rng.random()
        flow_sign = item.aggressor_sign

        if flow_sign > 0 and quote.ask_size > 0:
            distance = quote.ask - event.mid
            competitiveness = exp(-2.5 * max(0.0, distance - 0.08))
            fill_probability = min(
                0.95,
                (0.28 + (0.45 if item.informed else 0.0) + max(0.0, item.latent_signal) * 0.10)
                * competitiveness,
            )
            if fill_draw < fill_probability:
                fill = Fill(event.tick, -1, quote.ask, 1, event.mid)
                inventory.apply(fill)
                fills.append(fill)
        elif flow_sign < 0 and quote.bid_size > 0:
            distance = event.mid - quote.bid
            competitiveness = exp(-2.5 * max(0.0, distance - 0.08))
            fill_probability = min(
                0.95,
                (0.28 + (0.45 if item.informed else 0.0) + max(0.0, -item.latent_signal) * 0.10)
                * competitiveness,
            )
            if fill_draw < fill_probability:
                fill = Fill(event.tick, 1, quote.bid, 1, event.mid)
                inventory.apply(fill)
                fills.append(fill)

        mids.append(item.next_mid)
        equity.append(inventory.marked_pnl(item.next_mid))
        inventory_path.append(inventory.quantity)

    peak = equity[0]
    max_drawdown = 0.0
    for value in equity:
        peak = max(peak, value)
        max_drawdown = max(max_drawdown, peak - value)
    markout_horizon = min(10, len(tape) - 1)
    markouts = [
        -fill.side * (mids[min(fill.tick + markout_horizon, len(mids) - 1)] - fill.reference_mid)
        for fill in fills
    ]
    pnl_increments = [equity[i] - equity[i - 1] for i in range(1, len(equity))]
    return SimulationResult(
        pnl=equity[-1],
        fills=len(fills),
        final_inventory=inventory.quantity,
        max_abs_inventory=max(map(abs, inventory_path), default=0),
        mean_abs_inventory=fmean(map(abs, inventory_path)) if inventory_path else 0.0,
        max_drawdown=max_drawdown,
        mean_fill_markout=fmean(markouts) if markouts else 0.0,
        pnl_volatility=pstdev(pnl_increments) if pnl_increments else 0.0,
        market_tape_hash=_tape_hash(tape),
    )


def run_episode(policy: AdaptiveMarketMaker | FixedSpreadMarketMaker, *, seed: int = 7,
                ticks: int = 10_000, regime: str = "mixed") -> SimulationResult:
    """Run one policy on a reproducible path with isolated market/fill RNGs."""
    tape = generate_market_tape(seed=seed, ticks=ticks, regime=regime)
    return _run_tape(policy, tape, seed=seed)


def compare_policies(*, seeds: int = 20, ticks: int = 5_000,
                     regimes: tuple[str, ...] = VALID_REGIMES) -> dict:
    """Compare policies on identical tapes and report paired P&L uncertainty."""
    if not isinstance(seeds, int) or isinstance(seeds, bool) or seeds < 1:
        raise ValueError("seeds must be a positive integer")
    if not isinstance(ticks, int) or isinstance(ticks, bool) or ticks < 2:
        raise ValueError("ticks must be an integer of at least 2")
    if not regimes or len(set(regimes)) != len(regimes) or any(r not in VALID_REGIMES for r in regimes):
        raise ValueError(f"regimes must be unique values from {VALID_REGIMES}")

    report = {}
    for regime in regimes:
        adaptive_results = []
        fixed_results = []
        for seed in range(seeds):
            tape = generate_market_tape(seed=seed, ticks=ticks, regime=regime)
            adaptive_results.append(_run_tape(AdaptiveMarketMaker(), tape, seed=seed))
            fixed_results.append(_run_tape(FixedSpreadMarketMaker(), tape, seed=seed))

        paired_deltas = [a.pnl - f.pnl for a, f in zip(adaptive_results, fixed_results)]
        delta_mean = fmean(paired_deltas)
        delta_std = stdev(paired_deltas) if len(paired_deltas) > 1 else 0.0
        ci_half_width = 1.96 * delta_std / sqrt(seeds)

        def summarize(outcomes: list[SimulationResult], inventory_limit: int) -> dict:
            return {
                "mean_pnl": fmean(x.pnl for x in outcomes),
                "median_pnl": sorted(x.pnl for x in outcomes)[len(outcomes) // 2],
                "pnl_std": pstdev(x.pnl for x in outcomes),
                "mean_fills": fmean(x.fills for x in outcomes),
                "mean_abs_inventory": fmean(x.mean_abs_inventory for x in outcomes),
                "mean_max_drawdown": fmean(x.max_drawdown for x in outcomes),
                "mean_fill_markout": fmean(x.mean_fill_markout for x in outcomes),
                "inventory_limit_breaches": sum(x.max_abs_inventory > inventory_limit for x in outcomes),
            }

        report[regime] = {
            "adaptive": summarize(adaptive_results, 20),
            "fixed_spread": summarize(fixed_results, 20),
            "paired_pnl_difference": {
                "mean_adaptive_minus_fixed": delta_mean,
                "std": delta_std,
                "approx_95pct_ci_low": delta_mean - ci_half_width,
                "approx_95pct_ci_high": delta_mean + ci_half_width,
                "adaptive_win_rate": sum(delta > 0 for delta in paired_deltas) / seeds,
                "seeds": seeds,
            },
            "market_paths_identical_within_seed": True,
        }
    return report


def quote_latency_profile(*, samples: int = 10_000, regime: str = "mixed") -> dict:
    """Measure quote-call latency on prebuilt events, excluding tape creation."""
    if not isinstance(samples, int) or isinstance(samples, bool) or samples < 100:
        raise ValueError("samples must be an integer of at least 100")
    tape = generate_market_tape(seed=91, ticks=samples + 100, regime=regime)
    events = [item.event for item in tape]
    measured = events[100:]

    def percentile(values: list[int], pct: float) -> float:
        ordered = sorted(values)
        index = min(len(ordered) - 1, max(0, ceil(len(ordered) * pct) - 1))
        return ordered[index] / 1_000.0

    profile = {}
    for name, policy in (
        ("adaptive", AdaptiveMarketMaker()),
        ("fixed_spread", FixedSpreadMarketMaker()),
    ):
        for index, event in enumerate(events[:100]):
            policy.quote(event, index % 41 - 20)
        durations = []
        for index, event in enumerate(measured, start=100):
            started = perf_counter_ns()
            policy.quote(event, index % 41 - 20)
            durations.append(perf_counter_ns() - started)
        profile[name] = {
            "p50_us": percentile(durations, 0.50),
            "p95_us": percentile(durations, 0.95),
            "p99_us": percentile(durations, 0.99),
        }
    return {
        "samples": samples,
        "regime": regime,
        "measurement": "single-process quote() call; prebuilt MarketEvent; perf_counter_ns",
        "policies": profile,
    }
