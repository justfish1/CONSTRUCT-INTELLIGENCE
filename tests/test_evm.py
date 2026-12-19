import unittest
from decimal import Decimal
from construct_intelligence.evm import CostPosition, EarnedValuePosition, Milestone, weighted_progress, money
from construct_intelligence.portfolio import aggregate_cost_positions

class TestCost(unittest.TestCase):
    def test_cost_proxy_and_variance(self):
        p = CostPosition.build("egp", "1000", "400", "800")
        self.assertEqual(p.forecast_at_completion_proxy, Decimal("800.00"))
        self.assertEqual(p.budget_variance_vs_proxy, Decimal("200.00"))
        self.assertFalse(p.committed_over_budget)
    def test_committed_over_budget(self):
        self.assertTrue(CostPosition.build("USD", 100, 70, 120).committed_over_budget)
    def test_reject_negative_and_nonfinite(self):
        with self.assertRaises(ValueError): CostPosition.build("EGP", 10, -1, 2)
        with self.assertRaises(ValueError): money("NaN")
    def test_currency_code(self):
        with self.assertRaises(ValueError): CostPosition.build("EG", 1, 1, 1)
        with self.assertRaises(ValueError): CostPosition.build("ééé", 1, 1, 1)

class TestEVM(unittest.TestCase):
    def test_indices_and_variances(self):
        p = EarnedValuePosition.build(100, 80, 90)
        self.assertEqual(p.schedule_variance, Decimal("-20.00"))
        self.assertEqual(p.cost_variance, Decimal("-10.00"))
        self.assertEqual(p.spi, Decimal("0.8000"))
        self.assertEqual(p.cpi, Decimal("0.8889"))
    def test_zero_denominator_is_none(self):
        p = EarnedValuePosition.build(0, 0, 0)
        self.assertIsNone(p.spi); self.assertIsNone(p.cpi)

class TestMilestones(unittest.TestCase):
    def setUp(self):
        self.items = [Milestone.build("Design", 40, "2026-01-10", "2026-01-12"),
                      Milestone.build("Build", 60, "2026-02-10")]
    def test_weighted_progress_and_late_completion(self):
        r = weighted_progress(self.items, "2026-01-20")
        self.assertEqual(r["weighted_progress_pct"], "40.00")
        self.assertEqual(r["overdue_open_weight_pct"], "0.00")
        self.assertTrue(r["milestones"][0]["completed_late"])
    def test_future_actual_date_is_not_yet_completed_or_late_in_snapshot(self):
        items = [Milestone.build("A", 100, "2026-01-01", "2026-03-01")]
        r = weighted_progress(items, "2026-02-01")
        self.assertEqual(r["weighted_progress_pct"], "0.00")
        self.assertFalse(r["milestones"][0]["completed_late"])
    def test_overdue_open_milestone(self):
        r = weighted_progress(self.items, "2026-03-01")
        self.assertEqual(r["overdue_open_weight_pct"], "60.00")
    def test_weights_must_equal_100(self):
        with self.assertRaises(ValueError):
            weighted_progress([Milestone.build("A", 50, "2026-01-01")], "2026-02-01")
    def test_duplicate_names_rejected(self):
        with self.assertRaises(ValueError):
            weighted_progress([Milestone.build("A", 50, "2026-01-01"), Milestone.build("a", 50, "2026-01-02")], "2026-02-01")

class TestPortfolio(unittest.TestCase):
    def test_currencies_never_mixed(self):
        result = aggregate_cost_positions([CostPosition.build("EGP", 100, 20, 30), CostPosition.build("USD", 10, 2, 3)])
        self.assertEqual(set(result), {"EGP", "USD"})
        self.assertEqual(result["EGP"]["approved_budget"], "100.00")

if __name__ == "__main__": unittest.main()
