"""Run the challenge agent or paired benchmark from one command."""

import argparse
import json
import sys
from time import perf_counter

from .simulator import VALID_REGIMES, compare_policies, quote_latency_profile, run_episode
from .strategy import AdaptiveMarketMaker


def main() -> None:
    parser = argparse.ArgumentParser(description="Yubi adversarial market-making challenge")
    parser.add_argument("--ticks", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--regime", choices=("normal", "toxic", "mixed"), default="mixed")
    parser.add_argument("--benchmark", action="store_true", help="compare against fixed-spread baseline")
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--regimes", nargs="+", choices=VALID_REGIMES, default=list(VALID_REGIMES))
    parser.add_argument("--latency-samples", type=int, default=10_000)
    args = parser.parse_args()
    if args.benchmark:
        started = perf_counter()
        result = compare_policies(seeds=args.seeds, ticks=args.ticks, regimes=tuple(args.regimes))
        elapsed = perf_counter() - started
        total_ticks = args.ticks * args.seeds * len(args.regimes) * 2
        result["_run_metadata"] = {
            "python": sys.version.split()[0],
            "seeds": args.seeds,
            "ticks_per_seed_and_regime": args.ticks,
            "paired_regimes": args.regimes,
            "policies": 2,
            "simulated_policy_ticks": total_ticks,
            "wall_seconds": round(elapsed, 3),
            "policy_ticks_per_second": round(total_ticks / elapsed),
            "quote_latency_profile": quote_latency_profile(
                samples=args.latency_samples,
                regime=args.regimes[0],
            ),
        }
    else:
        result = run_episode(AdaptiveMarketMaker(), seed=args.seed, ticks=args.ticks, regime=args.regime).__dict__
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
