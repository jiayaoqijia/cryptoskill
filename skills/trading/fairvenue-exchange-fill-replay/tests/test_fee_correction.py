"""Checks for the independent, single-fill USD fee example."""

import runpy
import unittest
from decimal import Decimal as D
from pathlib import Path

MODULE = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "scripts/fee_correction.py")
)
FeeHistory = MODULE["FeeHistory"]


class FeeCorrectionTest(unittest.TestCase):
    def test_partial_fill_and_one_adjustment(self):
        self.assertEqual(
            MODULE["example"](),
            (
                5,
                2,
                D("100.00"),
                D("200.00"),
                D("0.02"),
                [D("-0.01"), D(0), D(0)],
                "Reconcile conflicting totals for version 2",
            ),
        )

    def test_conflicting_versions_preserve_confirmed_fee(self):
        fees = FeeHistory()
        fees.confirm(1, "0.03")
        fees.confirm(2, "0.02")
        for version in (2, 1):
            with self.assertRaisesRegex(ValueError, "Reconcile"):
                fees.confirm(version, "0.04")
            self.assertEqual(fees.fee, D("0.02"))
        self.assertEqual(fees.confirm(2, "0.02"), D(0))

    def test_latest_total_can_arrive_first(self):
        fees = FeeHistory()
        self.assertEqual(fees.confirm(2, "0.02"), D("0.02"))
        self.assertEqual(fees.confirm(1, "0.03"), D(0))
        self.assertEqual(fees.confirm(3, "0.00"), D("-0.02"))

    def test_invalid_inputs_preserve_fee(self):
        fees = FeeHistory()
        fees.confirm(1, "0.03")
        for version, total in [(True, "0.02"), (0, "0.02"), (2, 0.02), (2, "NaN")]:
            with self.assertRaises(ValueError):
                fees.confirm(version, total)
            self.assertEqual(fees.fee, D("0.03"))
