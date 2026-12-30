import unittest
from dataclasses import replace

from scripts.cancel_race import Event, Order, Replay, State, check


class CancelRace(unittest.TestCase):
    def test_all_steps_and_restart(self):
        run = Replay()
        states = check(run)
        self.assertEqual(len(states), 6)
        self.assertEqual(states[2], State(3, 2, 0, True, 0))
        self.assertEqual(states[3:], [State(3, 0, 2, False, 0)] * 3)
        self.assertEqual(run.order.fills, {"A": 2, "B": 1})

    def test_early_close_detected_at_send(self):
        ref = Replay()

        def premature(event, journal):
            state = ref(event, journal)
            if event.kind == "cancel_sent":
                return State(2, 0, 3, False, 0)
            return state

        with self.assertRaisesRegex(AssertionError, "Step 2"):
            check(premature)

    def test_retry_or_double_count_detected_at_first_difference(self):
        for kind, change, step in [
            ("restart", {"retries": 1}, 5),
            ("duplicate", {"filled": 4}, 6),
        ]:
            ref = Replay()

            def broken(event, journal):
                duplicate = event.fill_id in ref.order.fills
                state = ref(event, journal)
                if event.kind == kind or (kind == "duplicate" and duplicate):
                    return replace(state, **change)
                return state

            with self.assertRaisesRegex(AssertionError, f"Step {step}"):
                check(broken)

    def test_conflict_after_restart(self):
        run = Replay()
        check(run)
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            run.order.apply(Event("fill", "B", 2))
        self.assertEqual(run.order.snapshot(), State(3, 0, 2, False, 0))

    def test_confirmation_requires_pending_cancel(self):
        with self.assertRaises(ValueError):
            Order().apply(Event("cancel_confirmed"))
