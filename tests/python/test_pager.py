"""The pager that the reader and the code viewer share, and the cell widths."""
import os
import shutil
import tempfile
import unittest

import helpers  # noqa: F401  (puts lib/ on sys.path)
from hopen import cells, pager


class Lines(pager.Pager):
    """A pager over N lines, with no terminal."""

    def __init__(self, n, state_dir):
        super().__init__(state_dir)
        self.n = n
        self.height = 10

    def total(self):
        return self.n


class PagerTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def test_the_moves_stay_inside_the_text(self):
        p = Lines(100, self.dir)
        for key, top in (("j", 1), ("k", 0), ("k", 0), (" ", 8), ("b", 0), ("d", 4), ("G", 90), ("j", 90),
                         ("g", 0), ("end", 90), ("home", 0)):
            self.assertTrue(p.move_key(key), key)
            self.assertEqual(p.top, top, key)
        self.assertFalse(p.move_key("x"))
        short = Lines(3, self.dir)
        short.move_key("G")
        self.assertEqual(short.top, 0, "a text shorter than the screen does not move")

    def test_the_wheel_glides_and_stops_softly(self):
        p = Lines(100, self.dir)
        p.glide(9)
        steps = []
        while p.moving():
            p.step()
            steps.append(p.top)
        self.assertEqual(steps[-1], 9)
        self.assertTrue(all(b > a for a, b in zip(steps, steps[1:])))
        self.assertGreater(steps[0], 1, "the first frame moves a large share")
        p.glide(-1000)
        while p.moving():
            p.step()
        self.assertEqual(p.top, 0)

    def test_the_places_keep_the_newest_files(self):
        p = Lines(10, self.dir)
        for n in range(5):
            p.keep(f"/f{n}", n, 3)
        again = Lines(10, self.dir)
        self.assertEqual(list(again.settings["places"]), ["/f2", "/f3", "/f4"])
        p.keep("/f2", 9, 3)
        self.assertEqual(list(Lines(10, self.dir).settings["places"]), ["/f3", "/f4", "/f2"])

    def test_a_broken_settings_file_is_ignored(self):
        with open(os.path.join(self.dir, "settings.json"), "w") as f:
            f.write("[1, 2")
        self.assertEqual(Lines(1, self.dir).settings, {})

    def test_the_next_match_wraps(self):
        p = Lines(100, self.dir)
        p.matches = pager.find([f"line {n}" for n in range(100)], "line 5")
        self.assertEqual([n for n, _, _ in p.matches], [5] + list(range(50, 60)))
        p.next_match(1)
        self.assertEqual(p.top, 3)
        p.next_match(-1)
        self.assertEqual(p.top, 57, "back from the first match goes to the last")


class KeysTest(unittest.TestCase):
    def test_the_wheel_both_ways(self):
        keys = pager.keys_of(b"\033[<64;1;1M\033[<65;1;1M\033[<66;1;1M\033[<67;1;1M\033[<68;1;1M\033[<69;1;1M")
        self.assertEqual(keys, [("wheel", -3), ("wheel", 3), ("hwheel", -3), ("hwheel", 3), ("hwheel", -3),
                                ("hwheel", 3)])


class CellsTest(unittest.TestCase):
    def test_widths(self):
        self.assertEqual(cells.width_of("abc"), 3)
        self.assertEqual(cells.width_of("\033[1mab\033[0m"), 2)
        self.assertEqual(cells.width_of("日本"), 4)
        self.assertEqual(cells.width_of("é"), 1, "a combining mark takes no cell")

    def test_cut_never_splits_a_wide_character(self):
        self.assertEqual(cells.cut("日本語", 3), "日")
        self.assertEqual(cells.cut("abcdef", 4), "abcd")
        self.assertEqual(cells.cut("abc", -1), "")


if __name__ == "__main__":
    unittest.main()
