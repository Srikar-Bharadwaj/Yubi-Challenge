# Yubi Problem 3 – Adversarial Market-maker

A market-maker that incorporates delayed flow, near-term price, volatility and inventory information to dynamically set a reservation price and spread. It continues to quote in normal market conditions and de-risks in the presence of bad flow.

## Execution

Python 3.12.16 (using standard library only) is required. Execute a single episode:

```powershell
python -m src.main --ticks 10000 --seed 7 --regime mixed
```

Execute the seeded double comparison (30 seeds, 3 regimes):

```powershell
python -m src.main --benchmark --ticks 10000 --seeds 30
```

Execute the invariance and edge case test:

```powershell
python -m unittest discover -s tests -v
```

Execution environment:

```powershell
docker build -t yubi-mm .
docker run --rm yubi-mm
```

This is a Debian Bookworm Docker container which runs Python 3.12.16. There are no external execution dependencies.

## Design

1. The simulator provides the policy with real-time mid-price, volatility and historic flow polarity. Live flow is not available to the policy until after quotes have been made to avoid look-ahead.
2. The policy refines flow and returns and derives a reservation price (mid + flow signal + short term price trend - inventory polarity).
3. Spread is scaled by volatility and flow. Bid and ask quantities are separately limited to ensure inventory remains within [-20, 20].
4. A seeded event generator produces random and knowledgeable flow. Fills are executed and then subject to post-execution price impact. It collates and outputs notable P&L, drawdown, inventory, fills and net 10-tick adverse selection costs.
5. A constant spread policy is executed using the same seeds and market realisations for comparison purposes.

## Structure

- `src/strategy.py` – dynamic and constant spread policies
- `src/simulator.py` – seeded market, execution and double comparison
- `src/model.py` – event, quote, fill and inventory data structures
- `tests/` – policy and simulator invariance tests
- `SUBMISSION.md` – succinct technical justification and analysis

## Extent and underlying principles

Whilst this is an investigatory simulator, it is neither a live market interface nor financial advice. It focuses on one asset type and assumes one asset can be executed per opportunity. Simplified price impact is used. There are no transaction costs, market-maker priority, latency, partial fills or cash costs. Synthetic price-asset P&L is analysed but this should not be treated as predictive. The policy and simulator have been constructed to allow bespoke market execution and cost mechanisms to be incorporated, without affecting policy design.
