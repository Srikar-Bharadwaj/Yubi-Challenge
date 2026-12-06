# Problem 3 — Adversarial Market-Making Agent

**Candidate Name:** M Srikar Bharadwaj

**Institution & Roll Identifier:** Vellore Institute of Technology (VIT), Vellore | 23BCI0060

**GitHub Repository Link:** [Add a public or reviewer-accessible URL before submission; current repository is local only]

**Target Commit Hash:** Provide the frozen SHA separately to the coordinator; the SHA for this local snapshot is in the final handoff.

## 1. Problem Definition

Quote both sides of a market to earn spread while controlling inventory and adverse selection. The difficult case is informed flow: a fill can be evidence that the quote is stale and price is about to move against the maker.

## 2. Solution Approach and Use Case

At each decision, the agent consumes only completed market observations, estimates short-horizon directional pressure, then posts a two-sided quote with inventory-aware sizes. It widens in high volatility or one-sided toxic flow and shifts its reservation price with predicted direction and current inventory. This keeps the interface small enough to connect to a venue adapter while making the decision path inspectable.

**Trade-off:** a compact EWMA signal is fast, deterministic, and debuggable, but less expressive than a trained order-book model. A fixed-spread market maker provides a transparent paired baseline.

## 3. User Interface

There is no end-user UI for this execution service. The CLI emits JSON episode or benchmark metrics and accepts seed, tick count, regime, and number of paired seeds.

## 4. System Architecture and Technical Approach

The implementation is Python 3.12 standard library only. `MarketEvent` and `Quote` are immutable records; `Inventory` owns cash and position accounting; the strategy has no simulator dependency. For current mid (m_t), lagged signed flow EWMA (f_t), return EWMA (r_t), and inventory (q_t), reservation price is (m_t + 0.11f_t + 0.35r_t - 0.012q_t). Half-spread is clipped to [0.01, 0.40] after adding base spread, volatility, and flow-magnitude terms. Bid/ask size is separately clipped against the hard ±20 inventory bound.

The simulator posts quotes before revealing the current aggressor direction, uses seeded noise and informed flow, then applies execution and price impact. This avoids letting the policy see the trade it is about to fill against.

## 5. Invariants, Concurrency, and Edge Conditions

- Inventory never exceeds ±20; at a bound, the exposure-increasing side is disabled.
- Same seed and configuration produce identical results.
- Invalid prices, non-finite inputs, negative volatility, unknown regimes, and too-short episodes fail fast.
- Flow and volatility affect both sides symmetrically; inventory skews the reservation price to encourage liquidation.
- Independent episodes have no shared mutable state and can be parallelized by seed.

The automated suite covers these invariants, input rejection, and quote behavior under inventory and toxic flow.

## 6. Empirical Benchmarks and Performance Metrics

Paired synthetic episodes: 30 seeds (0–29), 10,000 ticks per seed and regime, adaptive strategy vs fixed 0.08 half-spread. Python 3.12.16, standard library, one process; starting mid 100; one-unit fills; no fees, queue priority, or latency. Results are mean marked P&L, synthetic price-times-units:

| Regime | Adaptive P&L (mean ± SD) | Fixed P&L (mean ± SD) | Adaptive mean abs inventory | Mean max drawdown (adaptive / fixed) |
|---|---:|---:|---:|---:|
| Normal | 453.15 ± 32.49 | 205.10 ± 72.47 | 3.46 | 12.67 / 55.95 |
| Toxic | 611.10 ± 78.15 | -12.58 ± 194.25 | 4.11 | 47.97 / 251.67 |
| Mixed | 491.77 ± 50.56 | 137.19 ± 119.02 | 3.65 | 32.29 / 120.93 |

Neither policy breached the inventory cap in these runs. The 10-tick adverse-selection cost (positive means the mid moved against the filled position) averaged 0.0126 vs 0.0131 in normal, 0.0777 vs 0.0795 in toxic, and 0.0280 vs 0.0342 in mixed for adaptive vs fixed. The 1.8 million policy-tick run completed in 7.647 seconds on the submission host (about 235,382 policy ticks/second); throughput is machine-dependent. These are simulator results, not real-market performance claims. Reproduce with `python -m src.main --benchmark --ticks 10000 --seeds 30`.

## 7. Trade-Off Analysis and Scalability Limits

Each tick is O(1) time and O(T) storage for path metrics and markouts. At 10× event rate, Python object allocation and retaining every tick/fill dominate; remediation is a compiled event loop, online metric aggregation, and bounded markout buffers. This prototype omits queue position, multi-level books, cancellations, exchange latency, fees, and capital funding; adding those before real-world conclusions is mandatory.

## 8. AI Assistance Audit Log

OpenAI Codex was used to draft and refine the implementation and documentation. During review, an early simulator draft exposed current signed order flow to the agent before it posted quotes. That was a look-ahead flaw: an actual market maker cannot know the incoming trade direction. The event sequence was corrected so the policy sees only the previous completed flow; the benchmark uses that corrected sequence. The automated suite passed after the correction.
