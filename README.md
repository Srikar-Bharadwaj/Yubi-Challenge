# Problem 3 – Adversarial Market-Making Agent

An inventory-conscious market maker utilises past order flow and price data to infer near-term fair price. It varies its spread according to volatility and flow toxicity and has a maximum position. There is a deterministic market simulator, a static spread strategy and dual seeding functionality. Invariance checks are also provided.

## Run

Python 3.12.16 is required and only the standard library is used. Execute a 10,000-tick simulation:

```powershell
python -m src.main --ticks 10000 --seed 7 --regime mixed
```

Dual seed the benchmark for 30 seeds for all regimes. Results comprise comparative P&L and associated ~95% confidence intervals, win rate, quote latency quantiles and fill count:

```powershell
python -m src.main --benchmark --ticks 10000 --seeds 30
```

To filter regimes and/or set the number of latency samples:

```powershell
python -m src.main --benchmark --ticks 10000 --seeds 30 --regimes normal toxic --latency-samples 10000
```

Execute the invariance and extreme case analysis:

```powershell
python -m unittest discover -s tests -v
```

Construct and execute a seeded container:

```powershell
docker build -t yubi-mm .
docker run --rm yubi-mm
```

## Design

1. Policy variables are current mid price, volatility and past signed flow. Post-quoting, the current aggressor side is revealed.
2. Reserve price is derived from mid, flow EWMA, return EWMA and inventory via: mid + 0.11×flow EWMA + 0.35×return EWMA − 0.012×inventory.
3. Spread is equal to the truncated value of 0.025 + 1.8×volatility + 0.16×truncated absolute flow EWMA. Bid and ask sizes are each restricted by the ±20 inventory bound.
4. A seeded, static market log is synthesised for strategy execution. Distinct seeded number generators are used to introduce market and fill randomness. Consequently, both strategies experience the same market log and tick-wise fill randomness.
5. Dual seeding strategy has constant 0.08 spread and matching inventory bound. Recorded results are adjusted P&L, inventory, drawdown, fill markout, dual seeding P&L variability and quote latency.

## Project structure

- `src/model.py` – validate market information, quotes, fills and inventory
- `src/strategy.py` – dynamic market maker and static spread strategy
- `src/simulator.py` – seeded market log, re-execution, dual seeding and latency analysis
- `src/main.py` – single command line simulation and benchmark functionality
- `tests/` – test system settings, inputs, quotes, inventory, dual seeding and reproducibility
- `SUBMISSION.md` – technical argumentation and benchmark analysis

## Assumptions and constraints

This is a non-live market simulation and is not a trading system or financial advice tool. It relates to a single asset. Single unit fills are assumed. Basic smart and random flow is simulated. Price effects from trades are analysed. However, transaction costs, waiting time in a queue, partial fills, multi-layer books, seed time for cancelling orders, capital and self-market influence are not considered. P&L is expressed in artificial price units and so must not be viewed as indicative of real market performance. An appropriate market or tournament interface adaptor would also have to be integrated to connect to an external system.
