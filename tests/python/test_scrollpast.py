"""Scrolling a few lines past the end of the file: the limit, a short file, the
setting, a match on the last line, and the empty rows under the text."""
import os
import re
import unittest
from unittest import mock

import helpers
import test_viewer
from hopen import folder, scrollpast, viewer

PLAIN = re.compile(r"\033\[[0-9;?]*[A-Za-z]")


class Base(test_viewer.Base):
    def setUp(self):
        super().setUp()
        env = mock.patch.dict(os.environ, {"HOPEN_SCROLL_PAST": "", "HOPEN_BREADCRUMBS": "off", "XDG_CONFIG_HOME": ""})
        env.start()
        self.addCleanup(env.stop)

    def numbered(self, count, **options):
        return self.viewer("".join(f"line {n}\n" for n in range(1, count + 1)), **options)


class LimitTest(Base):
    def test_the_default_is_three_lines(self):
        v = self.numbered(100)  # 11 text rows
        self.assertEqual(v.height, 11)
        self.assertEqual(v.bottom(), 100 - 11 + 3)

    def test_the_end_keys_stop_three_lines_above_the_bottom(self):
        v = self.numbered(100)
        v.handle("G")
        self.assertEqual(v.top, 92)
        last = 100 - v.top  # The row index of the last line.
        self.assertEqual(last, v.height - 3)
        v.handle("j")
        v.scroll(50)
        self.assertEqual(v.top, 92, "it does not go further")

    def test_the_rows_under_the_last_line_are_empty(self):
        v = self.numbered(100)
        v.handle("G")
        out = []
        v.write = out.append
        v.draw()
        text = PLAIN.sub("", "".join(out))
        self.assertIn("line 100", text)
        self.assertNotIn("line 101", text)

    def test_a_short_file_does_not_scroll(self):
        v = self.numbered(5)
        self.assertEqual(v.bottom(), 0)
        v = self.numbered(v.height)  # Exactly the screen.
        self.assertEqual(v.bottom(), 0)

    def test_a_file_one_line_longer_than_the_screen(self):
        v = self.numbered(12)
        self.assertEqual(v.bottom(), 1 + 3)

    def test_the_status_says_100_percent_at_the_end(self):
        v = self.numbered(100)
        v.handle("G")
        self.assertIn("100%", PLAIN.sub("", v.status()))

    def test_a_match_on_the_last_line_shows_with_room_below(self):
        v = self.numbered(100)
        v.top = max(0, min(100 - 1 - viewer.MARGIN, v.bottom()))  # What a jump to line 100 does.
        self.assertLessEqual(100 - v.top, v.height - 3)
        self.assertGreaterEqual(100 - v.top, 1)

    def test_a_line_near_the_end_goes_to_the_same_limit(self):
        v = self.numbered(100)
        v.top = max(0, min(99, v.bottom()))
        self.assertEqual(v.top, 92)

    def test_a_tiny_screen_keeps_one_line(self):
        v = self.numbered(100)
        v.height = 2
        self.assertEqual(v.bottom(), 100 - 2 + 1)


class SettingTest(Base):
    def test_zero_turns_it_off(self):
        with mock.patch.dict(os.environ, {"HOPEN_SCROLL_PAST": "0"}):
            v = self.numbered(100)
        self.assertEqual(v.bottom(), 100 - v.height)

    def test_the_environment_number_counts(self):
        with mock.patch.dict(os.environ, {"HOPEN_SCROLL_PAST": "5"}):
            v = self.numbered(100)
        self.assertEqual(v.bottom(), 100 - v.height + 5)

    def test_a_bad_value_is_ignored(self):
        for bad in ("-1", "99", "x", "1.5"):
            self.assertIsNone(scrollpast.parse(bad), bad)
        with mock.patch.dict(os.environ, {"HOPEN_SCROLL_PAST": "x"}):
            self.assertEqual(scrollpast.lines(self.home), 3)

    def test_the_saved_number_counts_and_the_environment_wins(self):
        scrollpast.save(self.home, 7)
        self.assertEqual(scrollpast.lines(self.home), 7)
        self.assertEqual(scrollpast.lines(self.home, {"HOPEN_SCROLL_PAST": "2"}), 2)

    def test_show_saves_and_refuses(self):
        text, code = scrollpast.show(self.home, "4")
        self.assertEqual(code, 0)
        self.assertIn("4 lines", text)
        self.assertEqual(scrollpast.saved(self.home), 4)
        text, code = scrollpast.show(self.home, "nope")
        self.assertEqual(code, 2)
        self.assertIn("Usage", text)
        self.assertEqual(scrollpast.saved(self.home), 4, "a bad value saves nothing")


class FolderTest(Base):
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.dir, "d"))

    def test_the_folder_view_has_the_same_limit(self):
        for n in range(60):
            test_viewer.write(os.path.join(self.dir, "d", f"f{n:02}.txt"), "x\n")
        v = folder.FolderView(os.path.join(self.dir, "d"), self.home)
        self.assertEqual(v.past, 3)


if __name__ == "__main__":
    unittest.main()
