# Yubi Problem 3 — Adversarial Market-Making Agent

An event-driven, deterministic market-making agent that adjusts its reservation price and spread using lagged order flow, short-horizon price changes, volatility, and inventory. It is designed to keep quoting through ordinary conditions while reducing exposure when order flow turns toxic.

## Run

Requires Python 3.12.16 (standard library only). Run one complete sample episode:

```powershell
python -m src.main --ticks 10000 --seed 7 --regime mixed
```

Run the paired baseline benchmark (30 seeds, three regimes):

```powershell
python -m src.main --benchmark --ticks 10000 --seeds 30
```

Run the invariant and edge-case suite:

```powershell
python -m unittest discover -s tests -v
```

Container execution:

```powershell
docker build -t yubi-mm .
docker run --rm yubi-mm
```

The container uses Python 3.12.16 on Debian Bookworm; the implementation has no third-party runtime dependencies.

## Design

1. The simulator exposes the current mid, volatility estimate, and **previously observed** signed flow to the policy. Current incoming flow is hidden until after quotes are posted, preventing look-ahead.
2. The policy updates EWMA flow and return signals and forms a reservation price: current mid + flow signal + short trend − inventory skew.
3. The half-spread widens with volatility and the magnitude of flow. The bid and ask sizes are independently clipped so inventory cannot exceed ±20 units.
4. A seeded event simulator generates noise and informed flow, executes fills, applies post-trade price impact, and reports marked P&L, drawdown, inventory, fills, and signed 10-tick adverse-selection cost.
5. A fixed-spread policy runs against identical seeds and market paths for a paired comparison.

## Layout

- `src/strategy.py`: adaptive policy and fixed-spread comparator
- `src/simulator.py`: seeded market, execution, and paired metrics
- `src/model.py`: typed event, quote, fill, and inventory records
- `tests/`: strategy and simulation invariants
- `SUBMISSION.md`: concise engineering defense and measured results

## Scope and assumptions

This is a research simulator, not a live exchange connector or investment recommendation. It models one instrument, one unit per execution opportunity, simplified market impact, and no fees, queue priority, latency, partial fills, or capital charges. Reported P&L is in synthetic price-times-unit terms and must not be read as a forecast. The agent and simulator are deliberately modular so exchange-specific execution and fee models can be added without changing the policy interface.
