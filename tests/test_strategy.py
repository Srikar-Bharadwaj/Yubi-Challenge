import unittest

from src.model import MarketEvent
from src.strategy import AdaptiveMarketMaker, StrategyConfig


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


if __name__ == "__main__":
    unittest.main()
