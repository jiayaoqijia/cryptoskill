"""One offline buy order. Check every transition, including a cold restart."""

import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Event:
    kind: str
    fill_id: str = ""
    units: int = 0


@dataclass(frozen=True)
class State:
    filled: int
    open_units: int
    cancelled: int
    cancel_pending: bool
    retries: int


# A confirmed cancel applies only to the remainder. The replay uses the same ID.
TRACE = (
    (Event("fill", "A", 2), State(2, 3, 0, False, 0)),
    (Event("cancel_sent"), State(2, 3, 0, True, 0)),
    (Event("fill", "B", 1), State(3, 2, 0, True, 0)),
    (Event("cancel_confirmed"), State(3, 0, 2, False, 0)),
    (Event("restart"), State(3, 0, 2, False, 0)),
    (Event("fill", "B", 1), State(3, 0, 2, False, 0)),
)


class Order:
    """Single order, single account. The reference emits no retry requests."""

    def __init__(self):
        self.fills = {}
        self.pending = False
        self.closed = False

    def apply(self, event):
        if event.kind == "fill":
            key, units = event.fill_id, event.units
            if not key or type(units) is not int or units <= 0:
                raise ValueError("Invalid fill")
            if key in self.fills:
                if self.fills[key] != units:
                    raise ValueError("Conflicting quantity for " + key)
                return
            if self.closed or sum(self.fills.values()) + units > 5:
                raise ValueError("Reconcile unexpected fill")
            self.fills[key] = units
        elif event.kind == "cancel_sent" and not self.closed and not self.pending:
            self.pending = True
        elif event.kind == "cancel_confirmed" and self.pending:
            self.pending = False
            self.closed = True
        else:
            raise ValueError("Unexpected transition")

    def snapshot(self):
        filled = sum(self.fills.values())
        remaining = 5 - filled
        return State(filled, 0 if self.closed else remaining,
                     remaining if self.closed else 0, self.pending, 0)


class Replay:
    """Rebuild from serialized events at restart, including the cancel history."""

    def __init__(self):
        self.order = Order()

    def __call__(self, event, journal):
        if event.kind == "restart":
            self.order = Order()
            for row in json.loads(journal):
                self.order.apply(Event(**row))
        else:
            self.order.apply(event)
        return self.order.snapshot()


def check(consume):
    """Pass an offline adapter that returns State after each input."""
    history = []
    results = []
    for step, (event, expected) in enumerate(TRACE, start=1):
        actual = consume(event, json.dumps(history))
        if actual != expected:
            raise AssertionError(f"Step {step} {event}: expected {expected}, got {actual}")
        if event.kind != "restart":
            history.append(asdict(event))
        results.append(actual)
    return results


if __name__ == "__main__":
    for (event, _), state in zip(TRACE, check(Replay())):
        print(event.kind, event.fill_id, state)
