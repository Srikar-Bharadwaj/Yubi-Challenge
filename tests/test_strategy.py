import unittest
import math
import random

from src.model import Fill, Inventory, MarketEvent, Quote
from src.strategy import AdaptiveMarketMaker, FixedSpreadMarketMaker, StrategyConfig


class StrategyTests(unittest.TestCase):
    def test_inventory_skews_reservation_price_down_when_long(self):
        event = MarketEvent(0, 100.0, 0.0, 0.0)
        flat = AdaptiveMarketMaker().quote(event, 0)
        long = AdaptiveMarketMaker().quote(event, 10)
        self.assertLess(long.bid, flat.bid)
        self.assertLess(long.ask, flat.ask)

    def test_inventory_cap_removes_exposure_increasing_quote(self):
        policy = AdaptiveMarketMaker(StrategyConfig(max_inventory=5))
        quote = policy.quote(MarketEvent(0, 100.0, 0.0, 0.0), 5)
        self.assertEqual(quote.bid_size, 0)
        self.assertGreater(quote.ask_size, 0)

    def test_toxic_flow_widens_spread(self):
        quiet = AdaptiveMarketMaker().quote(MarketEvent(0, 100.0, 0.0, 0.0), 0)
        toxic_policy = AdaptiveMarketMaker()
        toxic_policy.quote(MarketEvent(0, 100.0, 0.0, 0.0), 0)
        toxic = toxic_policy.quote(MarketEvent(1, 100.0, 1.0, 0.0), 0)
        self.assertGreater(toxic.ask - toxic.bid, quiet.ask - quiet.bid)

    def test_invalid_market_data_is_rejected(self):
        with self.assertRaises(ValueError):
            AdaptiveMarketMaker().quote(MarketEvent(0, -1.0, 0.0, 0.0), 0)

    def test_invalid_configs_fail_at_construction(self):
        for config in (
            {"flow_ewma_alpha": 0.0},
            {"trend_ewma_alpha": 1.1},
            {"max_inventory": 0},
            {"max_order_size": -1},
            {"min_half_spread": 0.2, "max_half_spread": 0.1},
            {"toxicity_multiplier": float("nan")},
        ):
            with self.subTest(config=config), self.assertRaises(ValueError):
                AdaptiveMarketMaker(StrategyConfig(**config))

    def test_quotes_stay_finite_non_crossing_and_within_size_limits_under_stress(self):
        rng = random.Random(123)
        policy = AdaptiveMarketMaker()
        for tick in range(2_000):
            inventory = rng.randint(-20, 20)
            event = MarketEvent(
                tick,
                max(1.0, 100.0 + rng.gauss(0.0, 40.0)),
                rng.uniform(-1.0, 1.0),
                rng.uniform(0.0, 5.0),
            )
            quote = policy.quote(event, inventory)
            self.assertTrue(math.isfinite(quote.bid))
            self.assertTrue(math.isfinite(quote.ask))
            self.assertGreater(quote.bid, 0)
            self.assertGreater(quote.ask, quote.bid)
            self.assertLessEqual(quote.bid_size, max(0, 20 - inventory))
            self.assertLessEqual(quote.ask_size, max(0, 20 + inventory))
            self.assertLessEqual(quote.bid_size, 2)
            self.assertLessEqual(quote.ask_size, 2)

    def test_bad_inventory_type_is_rejected(self):
        with self.assertRaises(ValueError):
            AdaptiveMarketMaker().quote(MarketEvent(0, 100.0, 0.0, 0.0), 1.5)

    def test_out_of_order_events_are_rejected(self):
        policy = AdaptiveMarketMaker()
        policy.quote(MarketEvent(4, 100.0, 0.0, 0.0), 0)
        with self.assertRaises(ValueError):
            policy.quote(MarketEvent(4, 100.1, 1.0, 0.0), 0)
        with self.assertRaises(ValueError):
            policy.quote(MarketEvent(3, 100.2, -1.0, 0.0), 0)

    def test_fixed_baseline_rejects_invalid_spread(self):
        with self.assertRaises(ValueError):
            FixedSpreadMarketMaker(half_spread=0.0)

    def test_fixed_baseline_keeps_positive_non_crossing_quotes_at_low_mid(self):
        quote = FixedSpreadMarketMaker().quote(MarketEvent(0, 0.01, 0.0, 0.0), 0)
        self.assertGreater(quote.bid, 0)
        self.assertGreater(quote.ask, quote.bid)

    def test_market_and_quote_records_reject_invalid_values(self):
        for values in (
            (0, float("nan"), 0.0, 0.0),
            (0, 100.0, float("inf"), 0.0),
            (0, 100.0, 0.0, -0.1),
            (0, "100", 0.0, 0.0),
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                MarketEvent(*values)
        with self.assertRaises(ValueError):
            Quote(101.0, 100.0, 1, 1)
        with self.assertRaises(ValueError):
            Quote(99.0, 101.0, -1, 1)

    def test_fill_accounting_is_atomic_for_overflow(self):
        inventory = Inventory(quantity=0, cash=1e308)
        with self.assertRaises(ValueError):
            inventory.apply(Fill(0, -1, 1e308, 10, 100.0))
        self.assertEqual(inventory.quantity, 0)
        self.assertEqual(inventory.cash, 1e308)


if __name__ == "__main__":
    unittest.main()
