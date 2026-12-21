"""Move a pane next to its neighbor: the choice of the neighbor and of the
side. Herdr is not called."""
import unittest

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
        self.assertEqual(arrange.stack_side(ROW), "below")
        self.assertIsNone(arrange.stack_side(THREE))

    def test_herdr_moves_only_right_and_down(self):
        self.assertEqual(arrange.move_args("right", "f", "n"), ["f", "--target-pane", "n", "--split", "right"])
        self.assertEqual(arrange.move_args("below", "f", "n"), ["f", "--target-pane", "n", "--split", "down"])
        # Left and above move the neighbor onto the focused pane.
        self.assertEqual(arrange.move_args("left", "f", "n"), ["n", "--target-pane", "f", "--split", "right"])
        self.assertEqual(arrange.move_args("above", "f", "n"), ["n", "--target-pane", "f", "--split", "down"])


if __name__ == "__main__":
    unittest.main()
