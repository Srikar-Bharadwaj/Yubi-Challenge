"""Deterministic event-driven market simulation with reproducible flow."""

from dataclasses import dataclass
import random
from math import exp
from statistics import fmean, pstdev

from .model import Fill, Inventory, MarketEvent
from .strategy import AdaptiveMarketMaker, FixedSpreadMarketMaker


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


def run_episode(policy: AdaptiveMarketMaker | FixedSpreadMarketMaker, *, seed: int = 7,
                ticks: int = 10_000, regime: str = "mixed") -> SimulationResult:
    """Run one path. Regimes are normal, toxic, or mixed; all randomness is seeded."""
    if ticks < 2:
        raise ValueError("ticks must be at least 2")
    if regime not in {"normal", "toxic", "mixed"}:
        raise ValueError(f"unknown regime: {regime}")
    rng = random.Random(seed)
    mid = 100.0
    latent = 0.0
    observed_flow = 0.0
    inv = Inventory()
    equity = []
    inventory_path = []
    fills: list[Fill] = []
    mids: list[float] = []
    for tick in range(ticks):
        stress = regime == "toxic" or (regime == "mixed" and tick % 2_000 >= 1_500)
        sigma = 0.14 if stress else 0.07
        latent = 0.86 * latent + rng.gauss(0.0, 0.34 if stress else 0.16)
        informed_probability = 0.38 if stress else 0.13
        informed = rng.random() < informed_probability
        noise_sign = 1 if rng.random() < 0.5 else -1
        flow_sign = (1 if latent >= 0 else -1) if informed else noise_sign
        # The policy only sees completed flow from the previous tick; current
        # order flow is hidden until after it has posted quotes.
        event = MarketEvent(tick, mid, observed_flow, sigma)
        quote = policy.quote(event, inv.quantity)

        # One unit of aggressive flow can trade against the corresponding side.
        if flow_sign > 0 and quote.ask_size > 0:
            distance = quote.ask - mid
            competitiveness = exp(-2.5 * max(0.0, distance - 0.08))
            fill_prob = min(0.95, (0.28 + (0.45 if informed else 0.0) + max(0.0, latent) * 0.10) * competitiveness)
            if rng.random() < fill_prob:
                fill = Fill(tick, -1, quote.ask, 1, mid)
                inv.apply(fill); fills.append(fill)
        elif flow_sign < 0 and quote.bid_size > 0:
            distance = mid - quote.bid
            competitiveness = exp(-2.5 * max(0.0, distance - 0.08))
            fill_prob = min(0.95, (0.28 + (0.45 if informed else 0.0) + max(0.0, -latent) * 0.10) * competitiveness)
            if rng.random() < fill_prob:
                fill = Fill(tick, 1, quote.bid, 1, mid)
                inv.apply(fill); fills.append(fill)

        # The order flow affects price after it executes. Store it for the
        # next decision, when it has become observable market data.
        jump = (0.055 if stress else 0.025) * flow_sign * (1.0 if informed else 0.15)
        mid = max(1.0, mid + rng.gauss(0.0, sigma) + jump)
        mids.append(mid)
        observed_flow = float(flow_sign)
        equity.append(inv.marked_pnl(mid))
        inventory_path.append(inv.quantity)

    peak = equity[0]
    max_dd = 0.0
    for value in equity:
        peak = max(peak, value)
        max_dd = max(max_dd, peak - value)
    horizon = min(10, ticks - 1)
    markouts = [-(fill.side) * (mids[min(fill.tick + horizon, ticks - 1)] - fill.reference_mid) for fill in fills]
    increments = [equity[i] - equity[i - 1] for i in range(1, len(equity))]
    return SimulationResult(
        pnl=equity[-1], fills=len(fills), final_inventory=inv.quantity,
        max_abs_inventory=max(map(abs, inventory_path), default=0),
        mean_abs_inventory=fmean(map(abs, inventory_path)) if inventory_path else 0.0,
        max_drawdown=max_dd,
        mean_fill_markout=fmean(markouts) if markouts else 0.0,
        pnl_volatility=pstdev(increments) if increments else 0.0,
    )


def compare_policies(*, seeds: int = 20, ticks: int = 5_000,
                     regimes: tuple[str, ...] = ("normal", "toxic", "mixed")) -> dict:
    """Paired-seed benchmark; reports aggregate metrics for each policy/regime."""
    if seeds < 1:
        raise ValueError("seeds must be positive")
    policies = {
        "adaptive": lambda: AdaptiveMarketMaker(),
        "fixed_spread": lambda: FixedSpreadMarketMaker(),
    }
    report = {}
    for regime in regimes:
        report[regime] = {}
        for name, make_policy in policies.items():
            outcomes = [run_episode(make_policy(), seed=i, ticks=ticks, regime=regime) for i in range(seeds)]
            report[regime][name] = {
                "mean_pnl": fmean(x.pnl for x in outcomes),
                "median_pnl": sorted(x.pnl for x in outcomes)[len(outcomes) // 2],
                "pnl_std": pstdev(x.pnl for x in outcomes),
                "mean_fills": fmean(x.fills for x in outcomes),
                "mean_abs_inventory": fmean(x.mean_abs_inventory for x in outcomes),
                "mean_max_drawdown": fmean(x.max_drawdown for x in outcomes),
                "mean_fill_markout": fmean(x.mean_fill_markout for x in outcomes),
                "inventory_limit_breaches": sum(x.max_abs_inventory > 20 for x in outcomes),
            }
    return report
