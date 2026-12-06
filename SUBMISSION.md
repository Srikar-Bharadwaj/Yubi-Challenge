# Problem 3 – Adversarial Market-maker

**Name:** M Srikar Bharadwaj

**College and College Roll No.:** Vellore Institute of Technology (VIT), Vellore | 23BCI0060

**GitHub:** Please insert public or review-able [GitHub link](https://github.com/Srikar-Bharadwaj/Yubi-Challenge) prior to submitting. Currently, this is a local-only repo.

**Commit hash:** Please also submit a static commit hash for review. The commit hash for this local version is included in the final submission.

## 1. Problem

Create bid and ask, whilst managing inventory and mitigating adverse selection. Informed flow may indicate a quote is outdated and that the maker is facing an imminent price movement.

## 2. Solution and application

Given market data, the agent infers near-term trend and places a bid-ask. Sizes are influenced by inventory. Further, in high volatility and/or in the presence of unidirectional toxic flow, the bid-ask is expanded. The agent’s price is dynamically updated according to inferred trend and inventory. Simplicity is maintained to allow connection to a venue adapter. Furthermore, the agent logic may be reviewed.

Whilst a simple EWMA indicator is quick, deterministic and reviewable, it is less powerful than a learned order book solution. A static spread market-maker offers a clear bid-ask reference.

## 3. Interface

No user interface is available for this execution agent. The command line interface outputs JSON data relating to either benchmark or episode information. It also accepts seed, ticks, regime and dual-seed parameters.

## 4. Design and technology

Pure Python 3.12 libraries are used. `MarketEvent` and `Quote` are non-modifiable. `Inventory` manages cash and position. No simulation is relied upon. Given mid price `m t`, delayed signed flow `f t`, return `r t` and inventory `q t`, the agent’s price is equal to `m t + 0.11f t + 0.35r t - 0.012q t`. Post addition of base spread, volatility and flow magnitude, the bid-ask spread is restricted to [0.01, 0.40]. Further, bid and ask sizes are individually restricted to within ±20 of inventory.

Quotes are placed by the simulator, without disclosing immediate aggressor flow direction. Seed randomness and informed flow are then introduced. Execution and price impact are subsequently applied. This ensures that the agent does not have foreknowledge of the trade it will execute.

## 5. Properties, thread-safety and boundary conditions

- Inventory is always within [-20, 20]. At boundary values, the element of flow which increases exposure is switched off.
- Identical seeds and parameters result in identical outcomes.
- Incorrect prices and/or inputs, negative volatility, undefined regimes and insufficient episode length all trigger rapid error responses.
- Flow and volatility both influence bid and ask in like fashion. Inventory is further used to influence the agent’s price to incentivise position unwinding.
- Independent episodes do not share volatile state and can thus be threaded, using seed variation for separation.
- The test harness verifies properties, erroneous input and bid-ask behaviour in relation to inventory and toxic flow.

## 6. Benchmarking and performance

Dual simulated episodes were run. 30 seeds (numbered 0-29) were used. Each seed was run for 10,000 ticks in both normal and toxic regimes. An adaptive agent was compared with a static spread market-maker, with 0.08 as the static half-spread. Python 3.12.16, standard libraries were used. Single-threaded. Initial mid price was set to 100. Single unit fills were executed. No costs, priority in a queue or latency was applied. Average profit and loss (P&L) and price units were analysed.

| Regime | Adaptive P&L (mean ± SD) | Fixed P&L (mean ± SD) | Adaptive mean inventory absolute value | Mean maximum drawdown (Adaptive / Fixed) |
| --- | --- | --- | --- | --- |
| Normal | 453.15 ± 32.49 | 205.10 ± 72.47 | 3.46 | 12.67 / 55.95 |
| Toxic | 611.10 ± 78.15 | -12.58 ± 194.25 | 4.11 | 47.97 / 251.67 |
| Mixed | 491.77 ± 50.56 | 137.19 ± 119.02 | 3.65 | 32.29 / 120.93 |

Neither agent exceeded inventory boundaries. On average, the 10-tick adverse selection impact (a positive number indicates mid price movement unfavourable to the agent’s fill) for the adaptive and fixed agents was 0.0126 and 0.0131 respectively in the normal regime, 0.0777 and 0.0795 in toxic, and 0.0280 and 0.0342 in mixed. The 1.8 million policy ticks were executed in 7.647 seconds on the submission device (approximately 235,382 policy ticks per second). Processing speed depends on machine type. Please note that these results are from simulation and are not indicative of live market performance. They can be reproduced by entering `python -m src.main --benchmark --ticks 10000 --seeds 30`.

## 7. Balancing Act and scalability

Per tick, processing is O(1). Path and markout data are stored in O(T) space. Where the event feed rate is multiplied by 10, Python object generation and tick/fill data dominates processing. Compilation of the event feed, live collation of data and limited markout storage can alleviate this. This initial version does not incorporate queue priority, multi-level books, order cancellation, exchange latency, costs or capital provision. Prior to drawing live market conclusions, it is essential that these elements are introduced.

## 8. AI utilisation history

OpenAI Codex was employed to both develop and hone the code and associated information. During initial simulator development, the agent was provided with future signed flow data at the point of placing quotes. This was erroneous as, in reality, a market-maker is unable to know trade aggressor flow direction. Subsequent re-engineering ensured that the agent could only access historical completed flow data. The benchmark follows this revised process. The test harness was successfully run following re-engineering.
