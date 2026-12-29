import unittest
from datetime import date
from decimal import Decimal
from crm_pipeline_analytics import (Deal, Stage, StageEvent, conversion_rates,
                                    forecast, pipeline_value, time_in_stage,
                                    win_rate_by_source)

def deal(id, source, amount, *events):
    return Deal(id=id, name=id, source=source, amount=Decimal(amount),
                history=[StageEvent(Stage(s), d) for s, d in events])

D = date
SAMPLE = [
    deal("a", "referral", "1000", ("new", D(2026, 1, 1)), ("contacted", D(2026, 1, 3)),
         ("qualified", D(2026, 1, 6)), ("proposal", D(2026, 1, 10)),
         ("negotiation", D(2026, 1, 15)), ("won", D(2026, 1, 20))),
    deal("b", "referral", "2000", ("new", D(2026, 1, 1)), ("contacted", D(2026, 1, 2)),
         ("lost", D(2026, 1, 5))),
    deal("c", "website", "3000", ("new", D(2026, 1, 1)), ("contacted", D(2026, 1, 4)),
         ("qualified", D(2026, 1, 9))),
    deal("d", "website", "4000", ("new", D(2026, 1, 2))),
]

class ConversionTests(unittest.TestCase):
    def test_step_conversion_counts(self):
        rows = {(r["from"], r["to"]): r for r in conversion_rates(SAMPLE)}
        self.assertEqual((rows[("new", "contacted")]["reached"],
                          rows[("new", "contacted")]["converted"]), (4, 3))
        self.assertEqual(rows[("new", "contacted")]["rate"], 0.75)
        self.assertEqual(rows[("qualified", "proposal")]["rate"], 0.5)

    def test_empty_input_rate_is_none(self):
        self.assertTrue(all(r["rate"] is None for r in conversion_rates([])))

class TimeInStageTests(unittest.TestCase):
    def test_completed_and_open_stays(self):
        stats = time_in_stage(SAMPLE, D(2026, 1, 19))
        # new: a=2, b=1, c=3, d=open 17 days to Jan 19
        self.assertEqual(stats["new"]["samples"], 4)
        self.assertEqual(stats["new"]["median_days"], 2.5)
        # qualified: a=4 (Jan 6->10), c=open 10 days (Jan 9->19)
        self.assertEqual(stats["qualified"]["mean_days"], 7.0)

class WinRateTests(unittest.TestCase):
    def test_win_rate_excludes_open(self):
        rates = win_rate_by_source(SAMPLE)
        self.assertEqual(rates["referral"], {"won": 1, "lost": 1, "open": 0, "win_rate": 0.5})
        self.assertEqual(rates["website"]["open"], 2)
        self.assertIsNone(rates["website"]["win_rate"])

class ForecastTests(unittest.TestCase):
    def test_pipeline_value_open_only(self):
        pipe = pipeline_value(SAMPLE)
        self.assertEqual(pipe["open_count"], 2)
        self.assertEqual(pipe["open_amount"], Decimal("7000"))

    def test_weighted_forecast(self):
        fc = forecast(SAMPLE)
        # c qualified 3000 x 0.25 = 750; d new 4000 x 0.05 = 200
        self.assertEqual(fc["weighted_open"], Decimal("950.00"))
        self.assertEqual(fc["won_amount"], Decimal("1000"))
        self.assertEqual(fc["expected_total"], Decimal("1950.00"))

if __name__ == "__main__":
    unittest.main()
