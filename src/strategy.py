"""Inventory-aware, toxicity-sensitive market making."""

from dataclasses import dataclass
from math import isfinite

from .model import MarketEvent, Quote


@dataclass(frozen=True)
class StrategyConfig:
    base_half_spread: float = 0.025
    min_half_spread: float = 0.01
    max_half_spread: float = 0.40
    volatility_multiplier: float = 1.8
    toxicity_multiplier: float = 0.16
    inventory_skew: float = 0.012
    max_inventory: int = 20
    max_order_size: int = 2
    fair_value_flow_weight: float = 0.11
    trend_weight: float = 0.35
    flow_ewma_alpha: float = 0.18
    trend_ewma_alpha: float = 0.12


class AdaptiveMarketMaker:
    """Quotes around a short-horizon fair value while bounding inventory.

    Signed aggressive flow is treated as both a short-lived fair-value signal
    and a toxicity warning. Its direction moves the reservation price; its
    magnitude widens both sides to reduce exposure to informed counterparties.
    """

    def __init__(self, config: StrategyConfig | None = None):
        self.config = config or StrategyConfig()
        self.flow_ewma = 0.0
        self.trend_ewma = 0.0
        self.previous_mid: float | None = None

    def quote(self, event: MarketEvent, inventory: int) -> Quote:
        c = self.config
        if not isfinite(event.mid) or event.mid <= 0:
            raise ValueError("mid must be finite and positive")
        if not isfinite(event.signed_flow) or not isfinite(event.volatility):
            raise ValueError("flow and volatility must be finite")
        if event.volatility < 0:
            raise ValueError("volatility cannot be negative")

        ret = 0.0 if self.previous_mid is None else event.mid - self.previous_mid
        self.previous_mid = event.mid
        self.flow_ewma += c.flow_ewma_alpha * (event.signed_flow - self.flow_ewma)
        self.trend_ewma += c.trend_ewma_alpha * (ret - self.trend_ewma)

        fair = event.mid + c.fair_value_flow_weight * self.flow_ewma + c.trend_weight * self.trend_ewma
        toxicity = min(abs(self.flow_ewma), 1.0)
        half = c.base_half_spread + c.volatility_multiplier * event.volatility + c.toxicity_multiplier * toxicity
        half = min(c.max_half_spread, max(c.min_half_spread, half))
        reservation = fair - c.inventory_skew * inventory
        bid = reservation - half
        ask = reservation + half

        bid_capacity = max(0, c.max_inventory - inventory)
        ask_capacity = max(0, c.max_inventory + inventory)
        size = c.max_order_size
        return Quote(bid, ask, min(size, bid_capacity), min(size, ask_capacity))


class FixedSpreadMarketMaker:
    """Simple benchmark policy with fixed symmetric quotes and no inventory skew."""

    def __init__(self, half_spread: float = 0.08, max_inventory: int = 20, size: int = 2):
        self.half_spread = half_spread
        self.max_inventory = max_inventory
        self.size = size

    def quote(self, event: MarketEvent, inventory: int) -> Quote:
        return Quote(
            event.mid - self.half_spread,
            event.mid + self.half_spread,
            min(self.size, max(0, self.max_inventory - inventory)),
            min(self.size, max(0, self.max_inventory + inventory)),
        )
