import unittest
from datetime import date
from decimal import Decimal
from crm_pipeline_analytics import (Deal, Stage, StageEvent, cohort_by_month,
                                    cycle_time, forecast_scenarios,
                                    owner_summary, stage_aging, stale_deals,
                                    won_by_month)

def deal(id, source="website", amount="1000", owner="", events=()):
    return Deal(id=id, name=id, source=source, amount=Decimal(amount),
                owner=owner,
                history=[StageEvent(Stage(s), d) for s, d in events])

D = date
DEALS = [
    deal("a", owner="amy", events=(("new", D(2026,1,1)), ("contacted", D(2026,1,3)),
                                   ("won", D(2026,1,21)))),
    deal("b", owner="amy", events=(("new", D(2026,1,1)), ("lost", D(2026,1,11)))),
    deal("c", owner="ben", events=(("new", D(2026,2,1)), ("qualified", D(2026,2,5)))),
    deal("d", events=(("new", D(2026,2,20)),)),
]

class DepthTests(unittest.TestCase):
    def test_stale_deals_oldest_first_open_only(self):
        stale = stale_deals(DEALS, D(2026,3,1), stale_days=14)
        self.assertEqual([r["id"] for r in stale], ["c"])  # d is only 9 days in
        stale7 = stale_deals(DEALS, D(2026,3,1), stale_days=7)
        self.assertEqual([r["id"] for r in stale7], ["c", "d"])
        self.assertEqual(stale[0]["days_in_stage"], 24)
    def test_stage_aging_buckets(self):
        aging = stage_aging(DEALS, D(2026,3,1))
        self.assertEqual(aging["qualified"]["15-30"], 1)
        self.assertEqual(aging["new"]["0-7"], 0)
        self.assertEqual(aging["new"]["8-14"], 1)  # d: Feb 20 -> Mar 1 = 9
    def test_cohort_by_month(self):
        cohorts = {c["month"]: c for c in cohort_by_month(DEALS)}
        self.assertEqual(cohorts["2026-01"]["created"], 2)
        self.assertEqual(cohorts["2026-01"]["win_rate"], 0.5)
        self.assertIsNone(cohorts["2026-02"]["win_rate"])  # nothing closed yet
    def test_won_by_month_and_cycle_time(self):
        self.assertEqual(won_by_month(DEALS),
                         [{"month": "2026-01", "won": 1, "amount": Decimal("1000")}])
        cycle = cycle_time(DEALS)
        self.assertEqual(cycle["won"]["median_days"], 20)
        self.assertEqual(cycle["lost"]["median_days"], 10)
    def test_forecast_scenarios_ordered(self):
        scenarios = forecast_scenarios(DEALS)
        totals = [scenarios[k]["expected_total"]
                  for k in ("conservative", "base", "optimistic")]
        self.assertEqual(totals, sorted(totals))
        self.assertLess(totals[0], totals[2])
    def test_owner_summary(self):
        owners = owner_summary(DEALS, D(2026,3,1), stale_days=14)
        self.assertEqual((owners["amy"]["won"], owners["amy"]["lost"]), (1, 1))
        self.assertEqual(owners["ben"]["stale"], 1)
        self.assertEqual(owners["(unassigned)"]["open"], 1)
    def test_model_validation_and_same_stage_guard(self):
        with self.assertRaises(ValueError):
            deal("", events=(("new", D(2026,1,1)),))
        d = deal("x", events=(("new", D(2026,1,1)),))
        with self.assertRaises(ValueError):
            d.advance(Stage.NEW, D(2026,1,2))
        self.assertEqual(d.days_in_current_stage(D(2026,1,11)), 10)
        self.assertEqual(d.age_days(D(2026,1,11)), 10)
        self.assertIsNone(d.closed_on)
