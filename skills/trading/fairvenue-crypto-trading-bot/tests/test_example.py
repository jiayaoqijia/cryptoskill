"""Numerical checks for Crypto Trading Bot."""

import runpy
import unittest
from decimal import Decimal as D
from pathlib import Path

EXAMPLE = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "scripts/example.py")
)


class ExampleTest(unittest.TestCase):
    def test_reconnect(self):
        reconcile = EXAMPLE["reconcile"]
        a = ("A", 1, 100, D(".01"))
        b = ("B", 2, D("100.30"), D(".02"))
        self.assertEqual(reconcile(3, [b, a, a]), (2, 1, 3, 0, D("100.20"), D(".03")))
        self.assertRaises(ValueError, reconcile, 3, [a, ("A", 1, 99, 0)])
        self.assertRaises(ValueError, reconcile, 2, [a, b])
