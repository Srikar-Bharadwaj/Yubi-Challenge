"""Core immutable market and execution records."""

from dataclasses import dataclass


@dataclass(frozen=True)
class MarketEvent:
    tick: int
    mid: float
    signed_flow: float
    volatility: float


@dataclass(frozen=True)
class Quote:
    bid: float
    ask: float
    bid_size: int
    ask_size: int


@dataclass(frozen=True)
class Fill:
    tick: int
    side: int  # +1 buys from the market maker, -1 sells to it
    price: float
    quantity: int
    reference_mid: float


@dataclass
class Inventory:
    quantity: int = 0
    cash: float = 0.0

    def apply(self, fill: Fill) -> None:
        self.quantity += fill.side * fill.quantity
        self.cash -= fill.side * fill.quantity * fill.price

    def marked_pnl(self, mid: float) -> float:
        return self.cash + self.quantity * mid
