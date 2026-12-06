import unittest

from src.simulator import compare_policies, generate_market_tape, quote_latency_profile, run_episode
from src.strategy import AdaptiveMarketMaker, FixedSpreadMarketMaker


class SimulatorTests(unittest.TestCase):
    def test_reproducible_for_same_seed(self):
        a = run_episode(AdaptiveMarketMaker(), seed=42, ticks=500, regime="toxic")
        b = run_episode(AdaptiveMarketMaker(), seed=42, ticks=500, regime="toxic")
        self.assertEqual(a, b)

    def test_inventory_never_exceeds_hard_limit(self):
        result = run_episode(AdaptiveMarketMaker(), seed=9, ticks=2_000, regime="toxic")
        self.assertLessEqual(result.max_abs_inventory, 20)

    def test_invalid_regime_fails_fast(self):
        with self.assertRaises(ValueError):
            run_episode(AdaptiveMarketMaker(), ticks=10, regime="unknown")

    def test_policy_comparison_uses_identical_market_path(self):
        adaptive = run_episode(AdaptiveMarketMaker(), seed=17, ticks=500, regime="mixed")
        fixed = run_episode(FixedSpreadMarketMaker(), seed=17, ticks=500, regime="mixed")
        self.assertEqual(adaptive.market_tape_hash, fixed.market_tape_hash)

    def test_tape_is_reproducible_and_flow_is_lagged(self):
        a = generate_market_tape(seed=8, ticks=100, regime="normal")
        b = generate_market_tape(seed=8, ticks=100, regime="normal")
        self.assertEqual(a, b)
        self.assertEqual(a[0].event.signed_flow, 0.0)
        for previous, current in zip(a, a[1:]):
            self.assertEqual(current.event.signed_flow, float(previous.aggressor_sign))

    def test_benchmark_reports_paired_uncertainty_and_win_rate(self):
        result = compare_policies(seeds=5, ticks=250, regimes=("toxic",))
        paired = result["toxic"]["paired_pnl_difference"]
        self.assertEqual(paired["seeds"], 5)
        self.assertGreaterEqual(paired["adaptive_win_rate"], 0.0)
        self.assertLessEqual(paired["adaptive_win_rate"], 1.0)
        self.assertLessEqual(paired["approx_95pct_ci_low"], paired["approx_95pct_ci_high"])
        self.assertTrue(result["toxic"]["market_paths_identical_within_seed"])

    def test_invalid_seed_ticks_and_duplicate_regimes_fail_fast(self):
        with self.assertRaises(ValueError):
            run_episode(AdaptiveMarketMaker(), seed=True, ticks=10)
        with self.assertRaises(ValueError):
            run_episode(AdaptiveMarketMaker(), ticks=1)
        with self.assertRaises(ValueError):
            compare_policies(seeds=2, ticks=10, regimes=("normal", "normal"))

    def test_latency_profile_has_ordered_percentiles(self):
        profile = quote_latency_profile(samples=100, regime="normal")
        for policy in profile["policies"].values():
            self.assertLessEqual(policy["p50_us"], policy["p95_us"])
            self.assertLessEqual(policy["p95_us"], policy["p99_us"])


if __name__ == "__main__":
    unittest.main()
