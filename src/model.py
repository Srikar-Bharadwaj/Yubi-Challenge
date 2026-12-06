"""Core immutable market and execution records."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class MarketEvent:
    tick: int
    mid: float
    signed_flow: float
    volatility: float

    def __post_init__(self) -> None:
        if not isinstance(self.tick, int) or isinstance(self.tick, bool) or self.tick < 0:
            raise ValueError("tick must be a non-negative integer")
        try:
            valid_mid = isfinite(self.mid) and self.mid > 0
            valid_flow = isfinite(self.signed_flow)
            valid_volatility = isfinite(self.volatility) and self.volatility >= 0
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("market values must be finite numbers") from exc
        if not valid_mid:
            raise ValueError("mid must be finite and positive")
        if not valid_flow:
            raise ValueError("signed_flow must be finite")
        if not valid_volatility:
            raise ValueError("volatility must be finite and non-negative")


@dataclass(frozen=True)
class MarketTick:
    """One observable quote decision plus its hidden execution and next mark."""

    event: MarketEvent
    aggressor_sign: int
    informed: bool
    latent_signal: float
    next_mid: float

    def __post_init__(self) -> None:
        if not isinstance(self.aggressor_sign, int) or isinstance(self.aggressor_sign, bool) or self.aggressor_sign not in (-1, 1):
            raise ValueError("aggressor_sign must be +1 or -1")
        if not isinstance(self.informed, bool):
            raise ValueError("informed must be boolean")
        try:
            valid_values = isfinite(self.latent_signal) and isfinite(self.next_mid) and self.next_mid > 0
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("latent signal and next mid must be finite numbers") from exc
        if not valid_values:
            raise ValueError("latent signal and next mid must be finite; next mid must be positive")


@dataclass(frozen=True)
class Quote:
    bid: float
    ask: float
    bid_size: int
    ask_size: int

    def __post_init__(self) -> None:
        try:
            valid_prices = isfinite(self.bid) and isfinite(self.ask) and self.bid > 0 and self.ask > self.bid
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("quote prices must be finite numbers") from exc
        if not valid_prices:
            raise ValueError("quote prices must be finite, positive, and non-crossing")
        for name, size in (("bid_size", self.bid_size), ("ask_size", self.ask_size)):
            if not isinstance(size, int) or isinstance(size, bool) or size < 0:
                raise ValueError(f"{name} must be a non-negative integer")


@dataclass(frozen=True)
class Fill:
    tick: int
    side: int  # +1 buys from the market maker, -1 sells to it
    price: float
    quantity: int
    reference_mid: float

    def __post_init__(self) -> None:
        if not isinstance(self.tick, int) or isinstance(self.tick, bool) or self.tick < 0:
            raise ValueError("fill tick must be a non-negative integer")
        if self.side not in (-1, 1):
            raise ValueError("fill side must be +1 or -1")
        if not isinstance(self.quantity, int) or isinstance(self.quantity, bool) or self.quantity <= 0:
            raise ValueError("fill quantity must be a positive integer")
        try:
            valid_prices = isfinite(self.price) and self.price > 0 and isfinite(self.reference_mid) and self.reference_mid > 0
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("fill prices must be finite numbers") from exc
        if not isfinite(self.price) or self.price <= 0:
            raise ValueError("fill price must be finite and positive")
        if not valid_prices:
            raise ValueError("reference mid must be finite and positive")


@dataclass
class Inventory:
    quantity: int = 0
    cash: float = 0.0

    def __post_init__(self) -> None:
        if not isinstance(self.quantity, int) or isinstance(self.quantity, bool):
            raise ValueError("inventory quantity must be an integer")
        try:
            finite_cash = isfinite(self.cash)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("cash must be a finite number") from exc
        if not finite_cash:
            raise ValueError("cash must be a finite number")

    def apply(self, fill: Fill) -> None:
        new_quantity = self.quantity + fill.side * fill.quantity
        new_cash = self.cash - fill.side * fill.quantity * fill.price
        if not isfinite(new_cash):
            raise ValueError("fill would make cash non-finite")
        self.quantity = new_quantity
        self.cash = new_cash

    def marked_pnl(self, mid: float) -> float:
        value = self.cash + self.quantity * mid
        if not isfinite(value):
            raise ValueError("marked P&L is non-finite")
        return value
