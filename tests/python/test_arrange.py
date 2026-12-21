"""Move a pane next to its neighbor: the choice of the neighbor and of the
side. Herdr is not called."""
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib/ on sys.path)
from hopen import arrange


def layout(focused, **rects):
    return {"focused_pane_id": focused,
            "panes": [{"pane_id": p, "rect": dict(zip(("x", "y", "width", "height"), r))} for p, r in rects.items()]}


STACK = layout("b", a=(0, 0, 100, 20), b=(0, 20, 100, 20))
ROW = layout("a", a=(0, 0, 50, 40), b=(50, 0, 50, 40))
THREE = layout("c", a=(0, 0, 50, 40), b=(50, 0, 50, 20), c=(50, 20, 50, 20))


class ArrangeTest(unittest.TestCase):
    def test_the_other_pane_is_the_neighbor_of_two_panes(self):
        for side in arrange.SIDES:
            self.assertEqual(arrange.choose_neighbor(STACK, side), "a")

    def test_one_pane_has_no_neighbor(self):
        self.assertIsNone(arrange.choose_neighbor(layout("a", a=(0, 0, 10, 10)), "right"))

    def test_nearest_pane_on_the_opposite_side(self):
        # c is under b and on the right of a. To go below, the neighbor is above c: b.
        self.assertEqual(arrange.choose_neighbor(THREE, "below"), "b")
        self.assertEqual(arrange.choose_neighbor(THREE, "right"), "a")

    def test_nearest_pane_when_none_is_on_the_opposite_side(self):
        # Nothing is under c, so "above" falls back to the nearest pane: b.
        self.assertEqual(arrange.choose_neighbor(THREE, "above"), "b")

    def test_stack_becomes_a_row_and_back(self):
        self.assertEqual(arrange.stack_side(STACK), "right")
        self.assertEqual(arrange.stack_side(ROW), "above")
        # The order stays: top goes left, left goes top.
        self.assertEqual(arrange.stack_side(dict(STACK, focused_pane_id="a")), "left")
        self.assertEqual(arrange.stack_side(dict(ROW, focused_pane_id="b")), "below")
        self.assertIsNone(arrange.stack_side(THREE))

    def test_herdr_moves_only_right_and_down(self):
        self.assertEqual(arrange.move_args("right", "f", "n"), ("f", "n", "right"))
        self.assertEqual(arrange.move_args("below", "f", "n"), ("f", "n", "down"))
        # Left and above move the neighbor onto the focused pane.
        self.assertEqual(arrange.move_args("left", "f", "n"), ("n", "f", "right"))
        self.assertEqual(arrange.move_args("above", "f", "n"), ("n", "f", "down"))

    def test_move_goes_through_a_new_tab(self):
        # Herdr 0.9.5 answers "same_tab" to a move inside the tab, so the pane
        # goes to a new tab first and then back next to the target.
        calls = []
        moved = '{"result": {"move_result": {"changed": true}}}'
        with mock.patch.object(arrange.panes, "herdr", side_effect=lambda *a: calls.append(a) or moved):
            arrange.move_pane("w1:p2", "w1:p1", "right", "w1:t1")
        self.assertEqual(calls, [
            ("pane", "move", "w1:p2", "--new-tab", "--no-focus"),
            ("pane", "move", "w1:p2", "--tab", "w1:t1", "--split", "right", "--target-pane", "w1:p1", "--no-focus"),
        ])

    def test_move_that_herdr_refuses_fails(self):
        refused = '{"result": {"move_result": {"changed": false, "reason": "same_tab"}}}'
        with mock.patch.object(arrange.panes, "herdr", return_value=refused):
            with self.assertRaises(arrange.core.Fail):
                arrange.move_pane("w1:p2", "w1:p1", "right", "w1:t1")


if __name__ == "__main__":
    unittest.main()
