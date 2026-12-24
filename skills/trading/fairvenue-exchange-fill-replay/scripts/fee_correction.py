"""Offline simulation of confirmed, versioned USD fee totals for one fill."""

import re
from decimal import Decimal


class FeeHistory:
    """One fill. Each version reports the entire fee in USD."""

    def __init__(self):
        self._totals = {}

    @property
    def fee(self):
        return self._totals[max(self._totals)] if self._totals else Decimal("0.00")

    def confirm(self, version, total):
        """Return the signed change to the fee balance for a confirmed update."""
        if type(version) is not int or version < 1:
            raise ValueError("Expected a positive integer version")
        if not isinstance(total, str) or not re.fullmatch(r"[0-9]+\.[0-9]{2}", total):
            raise ValueError("Expected a USD amount with two decimal places")
        amount = Decimal(total)
        if version in self._totals and self._totals[version] != amount:
            raise ValueError(f"Reconcile conflicting totals for version {version}")
        before = self.fee
        self._totals[version] = amount
        return self.fee - before


def example():
    requested, filled, price = 5, 2, Decimal("100.00")
    gross = filled * price
    fees = FeeHistory()
    fees.confirm(1, "0.03")
    after_reconnect = [(2, "0.02"), (2, "0.02"), (1, "0.03")]
    changes = [fees.confirm(version, total) for version, total in after_reconnect]
    try:
        fees.confirm(2, "0.04")
    except ValueError as exc:
        conflict = str(exc)
    else:
        raise AssertionError("Expected conflicting version 2 to require reconciliation")
    return requested, filled, gross / filled, gross, fees.fee, changes, conflict


if __name__ == "__main__":
    requested, filled, vwap, gross, fee, changes, conflict = example()
    print(
        f"Filled {filled} of {requested} | VWAP ${vwap} | Gross ${gross} | Fee ${fee}"
    )
    print("Fee changes after reconnect (USD)", *(str(change) for change in changes))
    print(conflict)
