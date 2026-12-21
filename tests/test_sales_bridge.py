import unittest
from dashboard.sales_bridge import consecutive_pairs, decompose


class BridgeTests(unittest.TestCase):
    def test_interaction_split(self):
        self.assertEqual(decompose(100, 10, 144, 12), (44, 22, 22))
        self.assertEqual(decompose(144, 12, 100, 10), (-44, -22, -22))

    def test_offsetting_and_rounding(self):
        self.assertEqual(decompose(100, 10, 100, 20), (0, 75, -75))
        delta, volume, spend = decompose("123.45", 7, "78.24", 3)
        self.assertEqual(delta, volume + spend)

    def test_incomplete_data(self):
        self.assertEqual(consecutive_pairs([5, 1, 2, 4]), [(1, 2), (4, 5)])
        for sales, count in [(0, 0), (float("nan"), 1)]:
            with self.assertRaises(ValueError):
                decompose(100, 10, sales, count)
