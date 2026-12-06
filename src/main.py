"""Run the challenge agent or paired benchmark from one command."""

import argparse
import json
from time import perf_counter

from .simulator import compare_policies, run_episode
from .strategy import AdaptiveMarketMaker


def main() -> None:
    parser = argparse.ArgumentParser(description="Yubi adversarial market-making challenge")
    parser.add_argument("--ticks", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--regime", choices=("normal", "toxic", "mixed"), default="mixed")
    parser.add_argument("--benchmark", action="store_true", help="compare against fixed-spread baseline")
    parser.add_argument("--seeds", type=int, default=20)
    args = parser.parse_args()
    if args.benchmark:
        started = perf_counter()
        result = compare_policies(seeds=args.seeds, ticks=args.ticks)
        elapsed = perf_counter() - started
        total_ticks = args.ticks * args.seeds * 3 * 2
        result["_run_metadata"] = {
            "python": "3.12.16",
            "seeds": args.seeds,
            "ticks_per_seed_and_regime": args.ticks,
            "paired_regimes": ["normal", "toxic", "mixed"],
            "policies": 2,
            "simulated_policy_ticks": total_ticks,
            "wall_seconds": round(elapsed, 3),
            "policy_ticks_per_second": round(total_ticks / elapsed),
        }
    else:
        result = run_episode(AdaptiveMarketMaker(), seed=args.seed, ticks=args.ticks, regime=args.regime).__dict__
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
