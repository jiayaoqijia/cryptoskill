"""Numerical checks for Crypto Arbitrage Monitor."""

import runpy
import unittest
from decimal import Decimal as D
from pathlib import Path

EXAMPLE = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "scripts/example.py")
)


class ExampleTest(unittest.TestCase):
    def test_spread(self):
        screen = EXAMPLE["screen"]
        self.assertEqual(
            screen(100, 3, D("100.20"), 2, 3, 5, 5, D(".15"))[-1], D(".0498")
        )
        self.assertIsNone(screen(100, 3, 101, 0, 3, 5, 5, 0)[-1])
