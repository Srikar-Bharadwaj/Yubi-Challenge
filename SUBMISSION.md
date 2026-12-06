# Problem 3 – Adversarial Market maker

**Candidate:** M Srikar Bharadwaj

**College and enrolment number:** Vellore Institute of Technology (VIT), Vellore | 23BCI0060

**Code repository:** [https://github.com/Srikar-Bharadwaj/Yubi-Challenge](https://github.com/Srikar-Bharadwaj/Yubi-Challenge)

**Current code hash:** `ee67ad854883ec57479f679460d8a7f30aa50647`

## 1. Problem

Spread is realised through quoting and managing inventory. A quote can quickly become outdated if informed flow arrives and the price subsequently moves in the opposite direction to the market maker.

## 2. Approach and application

The policy accesses current market mid, volatility and signed flow. It predicts future value, and alters its price in accordance with this and inventory. Spread is expanded with increasing volatility and/or flow toxicity. The policy also restricts order sizes to within inventory limits. A policy with a static spread provides a simple reference point.

Whilst being simple and auditable, the EWMA mechanism has reduced information about the order book in comparison to a modelling approach. Policies can respond in constant time to market data.

## 3. Interface

No user interface exists. The command line interface executes a test run or head-to-head comparison and outputs statistics in JSON format. It accepts inputs for seed, number of ticks, regime, benchmark seed quantity and sample size for latency.

## 4. Architecture and approach

Pure Python 3.12.16. Immutable data classes for `MarketEvent`, `MarketTick`, `Quote` and `Fill` delimit policy and execution. `Inventory` manages money and position. Price (`m_t`) plus end flow (`f_t`) EWMA, return (`r_t`) EWMA and inventory (`q_t`) are used by the policy to calculate price as `m_t + 0.11f_t + 0.35r_t - 0.012q_t`. Spread is calculated as `clip(0.025 + 1.8 × volatility + 0.16 × min(|f_t|, 1), 0.01, 0.40)`, where `clip()` forces a value within the given minimum and maximum. Bid and ask sizes are each limited to a maximum of 2. Inventory too is restricted to -20 to +20. Exposure-increasing quotes are disabled at these extremes, which represent maximum exposure.

## 5. Testing, parallelism and boundary scenarios

- Quote prices are always positive. Ask prices are greater than bid. Sizes are non-negative integers.
- Position is maintained within -20 to +20. Exposure-increasing quotes are disabled at extremes due to maximum exposure.
- Misconfiguration, invalid market data, fills, inventory types, and unordered events are rejected.
- Identical seed produces identical market tape and outcomes. Test runs are stateless.
- Twenty tests cover configuration and input errors, quote and inventory boundaries, accounting overflow, paired paths, and reproducibility.

## 6. Testing and performance

Paired synthetic runs used seeds 0-29, 10,000 ticks per seed and regime, initial mid 100, one-unit fills, and a fixed 0.08 half-spread baseline. Fees, queue priority, latency, and capital costs are excluded. P&L is synthetic price-times-units. Values are mean ± SD; intervals are approximate 95% normal CIs of paired seed-level adaptive-minus-baseline P&L.

| Regime | Adaptive P&L | Fixed P&L | Difference (approx. 95% CI) | Max drawdown (Adaptive / Fixed) |
|---|---:|---:|---:|---:|
| Normal | 459.88 ± 28.50 | 245.40 ± 78.79 | 214.48 (188.59, 240.36) | 12.09 / 53.21 |
| Toxic | 610.19 ± 73.25 | -61.79 ± 156.87 | 671.98 (629.05, 714.91) | 39.67 / 258.54 |
| Mixed | 501.00 ± 39.72 | 195.21 ± 80.40 | 305.79 (279.18, 332.39) | 23.08 / 90.54 |

Across all 30 seeds, the adaptive policy outperformed the benchmark in each regime. Neither policy exceeded position limits. Average absolute inventory was 3.34, 3.96 and 3.56 units for normal, toxic and mixed regimes respectively. Positive values denote unfavourable adverse selection. Over 10 ticks, the adaptive and fixed policies had adverse selection of 0.01415 vs 0.01381, 0.08003 vs 0.08400 and 0.03020 vs 0.03580 for normal, toxic and mixed regimes. Slightly poorer markout is seen for the adaptive policy in the normal regime.

On Python 3.12.16, 1.8 million policy ticks took 12.349 seconds (145,764 ticks/second). A separate 10,000-call profile on pre-generated normal-regime events measured adaptive p50/p95/p99 quote latency at 1.9/2.2/2.3 μs and baseline at 1.4/1.6/1.8 μs. These single-machine synthetic results are not live-market performance claims.

## 7. Balancing act and scalability

Policy decisions are O(1); retained tape and path data are O(T). At 10× event volume, Python allocation and path storage become bottlenecks; a compiled replayer and streaming statistics would help. The model omits queue position, multi-level books, cancellations, exchange latency, fees, and self-impact. A venue/tournament adapter and richer order-book replay are required before live use.

## 8. AI support

OpenAI Codex assisted with coding and documentation. Review found an early look-ahead flaw: current signed flow was visible before quoting. The simulator now exposes only completed flow and separates market randomness from policy execution; tests and paired benchmarks use this corrected ordering.
