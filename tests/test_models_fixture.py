import unittest
from datetime import date
from decimal import Decimal
from crm_pipeline_analytics import Deal, Stage, StageEvent, generate_sample_deals

class ModelTests(unittest.TestCase):
    def test_advance_and_terminal_guard(self):
        d = Deal("x", "X", "website", Decimal("100"),
                 [StageEvent(Stage.NEW, date(2026, 1, 1))])
        d.advance(Stage.CONTACTED, date(2026, 1, 2))
        self.assertEqual(d.current_stage, Stage.CONTACTED)
        d.advance(Stage.WON, date(2026, 1, 3))
        with self.assertRaises(ValueError):
            d.advance(Stage.LOST, date(2026, 1, 4))

    def test_history_must_be_chronological(self):
        with self.assertRaises(ValueError):
            Deal("x", "X", "website", Decimal("100"),
                 [StageEvent(Stage.NEW, date(2026, 1, 5)),
                  StageEvent(Stage.CONTACTED, date(2026, 1, 1))])

    def test_no_events_after_terminal_in_constructor(self):
        with self.assertRaises(ValueError):
            Deal("x", "X", "website", Decimal("100"),
                 [StageEvent(Stage.NEW, date(2026, 1, 1)),
                  StageEvent(Stage.LOST, date(2026, 1, 2)),
                  StageEvent(Stage.CONTACTED, date(2026, 1, 3))])

class FixtureTests(unittest.TestCase):
    def test_fixture_is_deterministic(self):
        a = generate_sample_deals(count=20, seed=7)
        b = generate_sample_deals(count=20, seed=7)
        self.assertEqual([(d.id, d.amount, d.current_stage) for d in a],
                         [(d.id, d.amount, d.current_stage) for d in b])

    def test_fixture_shape(self):
        deals = generate_sample_deals(count=120, seed=42)
        self.assertEqual(len(deals), 120)
        self.assertTrue(all(d.id.startswith("sample-") for d in deals))
        self.assertTrue(all(d.history[0].stage == Stage.NEW for d in deals))

if __name__ == "__main__":
    unittest.main()
