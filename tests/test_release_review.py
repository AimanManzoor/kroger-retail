from decimal import Decimal
import unittest

from dashboard.release_review import run_review


class TestReleaseReview(unittest.TestCase):
    def test_current_view_preserves_all_sales(self):
        result = run_review("baseline")

        self.assertEqual(result["failed_widgets"], 0)
        self.assertEqual(result["actual_revenue"], Decimal("40.00"))
        self.assertEqual(result["metric_status"], "Pass")
        self.assertFalse(result["review_required"])

    def test_rename_flags_only_widgets_that_use_sales_value(self):
        result = run_review("rename_sales_value")

        affected = {
            row["Widget"]
            for row in result["widget_checks"]
            if row["Status"] == "Review required"
        }

        self.assertEqual(affected, {
            "Sales and activity KPIs",
            "Weekly sales chart",
            "Product category chart",
        })
        self.assertEqual(result["metric_status"], "Unavailable")
        self.assertTrue(result["review_required"])

    def test_inner_join_flags_revenue_loss_with_all_fields_present(self):
        result = run_review("inner_join")

        self.assertEqual(result["failed_widgets"], 0)
        self.assertEqual(result["expected_revenue"], Decimal("40.00"))
        self.assertEqual(result["actual_revenue"], Decimal("35.00"))
        self.assertEqual(result["metric_status"], "Fail")
        self.assertTrue(result["review_required"])
