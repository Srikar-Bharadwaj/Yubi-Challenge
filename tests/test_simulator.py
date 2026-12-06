import unittest

from src.simulator import run_episode
from src.strategy import AdaptiveMarketMaker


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


if __name__ == "__main__":
    unittest.main()
