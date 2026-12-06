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

    def __post_init__(self) -> None:
        numeric = (
            self.base_half_spread,
            self.min_half_spread,
            self.max_half_spread,
            self.volatility_multiplier,
            self.toxicity_multiplier,
            self.inventory_skew,
            self.fair_value_flow_weight,
            self.trend_weight,
            self.flow_ewma_alpha,
            self.trend_ewma_alpha,
        )
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in numeric):
            raise ValueError("strategy configuration values must be numeric")
        if any(not isfinite(value) for value in numeric):
            raise ValueError("strategy configuration values must be finite")
        if self.base_half_spread < 0 or self.min_half_spread < 0:
            raise ValueError("spread values cannot be negative")
        if self.max_half_spread < self.min_half_spread:
            raise ValueError("max_half_spread must be at least min_half_spread")
        if self.volatility_multiplier < 0 or self.toxicity_multiplier < 0 or self.inventory_skew < 0:
            raise ValueError("risk multipliers cannot be negative")
        if not 0 < self.flow_ewma_alpha <= 1 or not 0 < self.trend_ewma_alpha <= 1:
            raise ValueError("EWMA alphas must be in (0, 1]")
        for name, value in (("max_inventory", self.max_inventory), ("max_order_size", self.max_order_size)):
            if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
                raise ValueError(f"{name} must be a positive integer")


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
        self.previous_tick: int | None = None

    def quote(self, event: MarketEvent, inventory: int) -> Quote:
        c = self.config
        if not isinstance(inventory, int) or isinstance(inventory, bool):
            raise ValueError("inventory must be an integer")
        if self.previous_tick is not None and event.tick <= self.previous_tick:
            raise ValueError("market events must arrive in strictly increasing tick order")

        ret = 0.0 if self.previous_mid is None else event.mid - self.previous_mid
        self.previous_mid = event.mid
        self.previous_tick = event.tick
        self.flow_ewma += c.flow_ewma_alpha * (event.signed_flow - self.flow_ewma)
        self.trend_ewma += c.trend_ewma_alpha * (ret - self.trend_ewma)

        fair = event.mid + c.fair_value_flow_weight * self.flow_ewma + c.trend_weight * self.trend_ewma
        toxicity = min(abs(self.flow_ewma), 1.0)
        half = c.base_half_spread + c.volatility_multiplier * event.volatility + c.toxicity_multiplier * toxicity
        half = min(c.max_half_spread, max(c.min_half_spread, half))
        reservation = fair - c.inventory_skew * inventory
        min_price_gap = max(2 * c.min_half_spread, 1e-8)
        bid = max(1e-8, reservation - half)
        ask = max(reservation + half, bid + min_price_gap)

        bid_capacity = max(0, c.max_inventory - inventory)
        ask_capacity = max(0, c.max_inventory + inventory)
        size = c.max_order_size
        return Quote(bid, ask, min(size, bid_capacity), min(size, ask_capacity))


class FixedSpreadMarketMaker:
    """Simple benchmark policy with fixed symmetric quotes and no inventory skew."""

    def __init__(self, half_spread: float = 0.08, max_inventory: int = 20, size: int = 2):
        if isinstance(half_spread, bool) or not isinstance(half_spread, (int, float)):
            raise ValueError("half_spread must be numeric")
        if not isfinite(half_spread) or half_spread <= 0:
            raise ValueError("half_spread must be finite and positive")
        if not isinstance(max_inventory, int) or isinstance(max_inventory, bool) or max_inventory <= 0:
            raise ValueError("max_inventory must be a positive integer")
        if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
            raise ValueError("size must be a positive integer")
        self.half_spread = half_spread
        self.max_inventory = max_inventory
        self.size = size

    def quote(self, event: MarketEvent, inventory: int) -> Quote:
        if not isinstance(inventory, int) or isinstance(inventory, bool):
            raise ValueError("inventory must be an integer")
        bid = max(1e-8, event.mid - self.half_spread)
        ask = max(event.mid + self.half_spread, bid + max(2 * self.half_spread, 1e-8))
        return Quote(
            bid,
            ask,
            min(self.size, max(0, self.max_inventory - inventory)),
            min(self.size, max(0, self.max_inventory + inventory)),
        )
