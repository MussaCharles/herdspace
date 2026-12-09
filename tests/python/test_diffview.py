"""The git changes of the viewer as background colors: the hunks, the changed
characters, the three modes, the deleted lines on the screen, the colors of
each theme, and the other features with the extra rows."""
import os
import re
import shutil
import unittest
from unittest import mock

import test_viewer
from hopen import cells, diffview, mode, themes, viewer
from test_mode import contrast

PLAIN = re.compile(r"\033\[[0-9;?]*[A-Za-z]")
GIT = shutil.which("git")
OLD = [f"line {n}" for n in range(1, 41)]


def plain(text):
    return PLAIN.sub("", text)


class HunkTest(unittest.TestCase):
    OUT = ("diff --git a/a b/a\n--- a/a\n+++ b/a\n@@ -3,2 +3,1 @@\n-three\n--four\n+THREE\n"
           "@@ -9 +8,0 @@\n-nine\n\\ No newline at end of file\n@@ -1,0 +2,2 @@\n+x\n+y\n")

    def test_the_hunks_keep_the_old_text(self):
        hunks = diffview.parse_hunks(self.OUT)
        self.assertEqual(hunks, [(2, 3, 1, ["three", "-four"]), (1, 8, 0, ["nine"]), (0, 2, 2, [])])

    def test_a_line_of_the_old_text_that_starts_with_dashes_stays(self):
        self.assertEqual(diffview.parse_hunks("@@ -1 +1 @@\n--- a\n+b\n")[0][3], ["-- a"])

    def test_no_hunk(self):
        self.assertEqual(diffview.parse_hunks(""), [])

    def test_the_changed_characters(self):
        self.assertEqual(diffview.change_range("return old_name(x)", "return new_name(x)"), ((7, 10), (7, 10)))
        self.assertEqual(diffview.change_range("abc", "abXc"), ((2, 2), (2, 3)))
        self.assertEqual(diffview.change_range("same", "same"), ((4, 4), (4, 4)))
        self.assertEqual(diffview.change_range("", "new"), ((0, 0), (0, 3)))


class SettingTest(unittest.TestCase):
    def setUp(self):
        self.home = test_viewer.tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, True)
        env = mock.patch.dict(os.environ, {"HOPEN_DIFF": "", "XDG_CONFIG_HOME": ""})
        env.start()
        self.addCleanup(env.stop)

    def test_the_default_is_full(self):
        self.assertEqual(diffview.setting(self.home), "full")

    def test_the_key_goes_through_the_three_modes(self):
        self.assertEqual([diffview.after(m) for m in diffview.CHOICES], ["colors", "strip", "full"])

    def test_the_environment_wins_over_the_saved_mode(self):
        diffview.save(self.home, "colors")
        self.assertEqual(diffview.setting(self.home), "colors")
        self.assertEqual(diffview.setting(self.home, {"HOPEN_DIFF": "strip"}), "strip")
        self.assertEqual(diffview.setting(self.home, {"HOPEN_DIFF": "nope"}), "colors")

    def test_show_saves_and_refuses(self):
        text, code = diffview.show(self.home, "strip")
        self.assertEqual(code, 0)
        self.assertIn("strip", text)
        text, code = diffview.show(self.home, "x")
        self.assertEqual((code, diffview.saved(self.home)), (2, "strip"))


class ColorTest(unittest.TestCase):
    def test_every_theme_has_backgrounds_that_keep_the_text_readable(self):
        for look in ["dark", "light", *themes.DATA]:
            p = mode.palette(look)
            texts = diffview.text_colors(p, mode.syntax_colors(look))
            found = diffview.colors(p, texts)
            self.assertEqual(set(found), {"add", "add_strong", "del", "del_strong"})
            for name, back in found.items():
                for color, least in texts:
                    self.assertGreaterEqual(contrast(color, back), least, f"{look} {name} {color}")
                self.assertNotEqual(back, p["bg"], f"{look} {name} differs from the background")
            self.assertNotEqual(found["add"], found["add_strong"], f"{look} the changed characters stand out")

    def test_a_dark_theme_has_dark_backgrounds_and_a_light_theme_light_ones(self):
        dark = diffview.colors(mode.palette("dark"), [])
        light = diffview.colors(mode.palette("light"), [])
        self.assertLess(diffview.luminance(dark["add"]), 0.1)
        self.assertGreater(diffview.luminance(light["add"]), 0.5)

    def test_the_auto_mode_has_middle_tones(self):
        found = diffview.colors(mode.palette("auto"), [])
        self.assertEqual(found, diffview.AUTO)
        for color in found.values():
            self.assertGreaterEqual(contrast(color, "#ffffff"), 3.0)
            self.assertGreaterEqual(contrast(color, "#000000"), 3.0)


@unittest.skipUnless(GIT, "git is not installed")
class ScreenTest(test_viewer.Base):
    def setUp(self):
        super().setUp()
        env = mock.patch.dict(os.environ, {"HOPEN_DIFF": "", "HOPEN_BREADCRUMBS": "off", "HOPEN_SCROLL_PAST": "0",
                                           "XDG_CONFIG_HOME": ""})
        env.start()
        self.addCleanup(env.stop)
        self.repo = os.path.join(self.dir, "repo")
        os.makedirs(self.repo)
        test_viewer.git(self.repo, "init", "-q")
        self.path = test_viewer.write(os.path.join(self.repo, "a.py"), "\n".join(OLD) + "\n")
        test_viewer.git(self.repo, "add", "a.py")
        test_viewer.git(self.repo, "commit", "-q", "-m", "first")

    def edit(self, lines):
        test_viewer.write(self.path, "\n".join(lines) + "\n")

    def open(self, rows=20):
        v = test_viewer.screen(viewer.Viewer(self.path, self.home), rows, 60)
        v.git_result = viewer.git_marks(self.path)
        v.apply_marks()
        return v

    def frame(self, v):
        out = []
        v.write = out.append
        v.draw()
        return "".join(out)

    def texts(self, v):
        """The plain text of each row of the screen."""
        return [plain(v.row(item[1]) if item[0] == "line" else v.del_row(item[1], item[2])) for item in v.screen_rows()]

    def test_a_file_with_no_change_has_no_extra_rows(self):
        v = self.open()
        self.assertFalse(v.dels_on)
        self.assertEqual(v.shown(), v.height)
        self.assertNotIn("\033[48;2;", v.row(0))

    def test_a_removed_line_shows_before_the_line_after_it(self):
        lines = OLD[:9] + OLD[10:]  # "line 10" is gone.
        self.edit(lines)
        v = self.open()
        v.top = 6
        rows = self.texts(v)
        i = next(n for n, text in enumerate(rows) if text.startswith("-"))
        self.assertTrue(rows[i].rstrip().endswith("line 10"))
        self.assertIn("line 9", rows[i - 1])
        self.assertIn("line 11", rows[i + 1])
        self.assertEqual(v.shown(), v.height - 1)

    def test_a_changed_line_has_its_old_text_above_it(self):
        lines = list(OLD)
        lines[4] = "line FIVE"
        self.edit(lines)
        v = self.open()
        rows = self.texts(v)
        i = next(n for n, text in enumerate(rows) if text.startswith("-"))
        self.assertTrue(rows[i].rstrip().endswith("line 5"))
        self.assertTrue(rows[i + 1].rstrip().endswith("line FIVE"))

    def test_the_gutter_of_a_deleted_line_has_a_mark_and_no_number(self):
        lines = OLD[:4] + OLD[5:]
        self.edit(lines)
        v = self.open()
        row = plain(v.del_row(4, 0))
        self.assertTrue(row.startswith("-"))
        self.assertEqual(row[1:1 + v.number_width].strip(), "")

    def test_the_backgrounds_come_with_the_colors_of_the_theme(self):
        lines = list(OLD)
        lines[4] = "line FIVE"
        lines.insert(10, "inserted")
        self.edit(lines)
        v = self.open()
        add = v.bgs["add"]
        self.assertIn(add, v.row(10), "an added line")
        self.assertIn(add, v.row(4), "a changed line")
        self.assertIn(v.bgs["add_strong"], v.row(4), "the changed characters")
        self.assertNotIn(v.bgs["add_strong"], v.row(10), "an added line has no changed characters")
        self.assertIn(v.bgs["del"], v.del_row(4, 0))
        self.assertIn(v.bgs["del_strong"], v.del_row(4, 0))
        self.assertNotIn(add, v.row(0), "a line with no change")

    def test_the_background_reaches_the_right_edge(self):
        lines = list(OLD)
        lines.insert(10, "inserted")
        self.edit(lines)
        v = self.open()
        self.assertEqual(cells.width_of(v.row(10)) - 1 - v.number_width - 1, v.text_width)

    def test_the_syntax_colors_stay_on_top(self):
        self.edit(OLD[:10] + ["def f(): pass"] + OLD[10:])
        v = self.open()
        row = v.row(10)
        self.assertIn(v.bgs["add"], row)
        self.assertRegex(row, r"\033\[38;2;\d+;\d+;\d+mdef")

    def test_the_mode_colors_has_no_deleted_lines(self):
        lines = OLD[:4] + OLD[5:]
        lines[10] = "other"
        self.edit(lines)
        with mock.patch.dict(os.environ, {"HOPEN_DIFF": "colors"}):
            v = self.open()
        self.assertFalse(v.dels_on)
        self.assertEqual(v.shown(), v.height)
        self.assertIn(v.bgs["add"], v.row(10))
        self.assertFalse(any(t.startswith("-") for t in self.texts(v)))

    def test_the_mode_strip_has_the_gutter_only(self):
        lines = list(OLD)
        lines[4] = "five"
        self.edit(lines)
        with mock.patch.dict(os.environ, {"HOPEN_DIFF": "strip"}):
            v = self.open()
        self.assertFalse(v.dels_on)
        self.assertNotIn("\033[48;2;", v.row(4))
        self.assertIn(viewer.GLYPHS["chg"], v.row(4))

    def test_the_key_d_goes_through_the_modes_and_saves_the_choice(self):
        lines = list(OLD)
        lines[4] = "five"
        self.edit(lines)
        v = self.open()
        self.assertEqual(v.diff, "full")
        v.handle("D")
        self.assertEqual((v.diff, v.dels_on), ("colors", False))
        self.assertIn(v.bgs["add"], v.row(4))
        v.handle("D")
        self.assertEqual((v.diff, v.bgs), ("strip", None))
        self.assertNotIn("\033[48;2;", v.row(4))
        self.assertEqual(diffview.saved(self.home), "strip")
        v.handle("D")
        self.assertEqual((v.diff, v.dels_on), ("full", True))
        self.assertIn("with the deleted lines", v.message)

    def test_the_last_line_is_reachable_with_deleted_lines(self):
        lines = [t for n, t in enumerate(OLD) if n % 3]  # Many removals.
        self.edit(lines)
        v = self.open(rows=12)
        v.handle("G")
        rows = self.texts(v)
        self.assertEqual(v.top, v.bottom())
        self.assertTrue(any("line 40" in t for t in rows), "the last line shows")
        self.assertLessEqual(len(rows), v.height)

    def test_a_removal_at_the_end_shows_after_the_last_line(self):
        self.edit(OLD[:-2])
        v = self.open(rows=12)
        v.handle("G")
        rows = self.texts(v)
        self.assertTrue(rows[-1].startswith("-") and rows[-2].startswith("-"), rows)
        self.assertIn("line 38", rows[-3])

    def test_a_removal_at_the_top(self):
        self.edit(OLD[2:])
        v = self.open()
        rows = self.texts(v)
        self.assertTrue(rows[0].startswith("-") and rows[1].startswith("-"))
        self.assertIn("line 3", rows[2])

    def test_a_short_file_with_deleted_lines_does_not_scroll(self):
        self.edit(OLD[:5])
        v = self.open(rows=50)
        self.assertEqual(v.bottom(), 0)

    def test_the_scroll_past_the_end_counts_the_deleted_lines(self):
        self.edit([t for n, t in enumerate(OLD) if n % 4])
        with mock.patch.dict(os.environ, {"HOPEN_SCROLL_PAST": "3"}):
            v = self.open(rows=12)
            v.handle("G")
        rows = self.texts(v)
        self.assertIn("line 40", rows[-1], rows)
        self.assertEqual(len(rows), v.height - 3, "3 empty rows stay under the last line")

    def test_the_copy_never_takes_a_deleted_line(self):
        lines = OLD[:4] + OLD[5:]
        self.edit(lines)
        v = self.open()
        copied = []
        v.copy = lambda text, what: copied.append(text)
        v.sel = ((2, 0), (6, 3))  # From line 3 to line 7, across the deleted "line 5".
        text, _ = v.sel_text()
        self.assertEqual(text.split("\n"), ["line 3", "line 4", "line 6", "line 7", "line"])
        self.assertNotIn("line 5", text)

    def test_a_click_on_a_deleted_line_chooses_nothing(self):
        self.edit(OLD[:4] + OLD[5:])
        v = self.open()
        v.line = 0
        y = next(n for n, item in enumerate(v.screen_rows()) if item[0] == "del")
        self.assertTrue(v.on_deleted(y + 1 + v.head))
        v.press(y + 1 + v.head, 10)
        self.assertEqual((v.line, v.sel), (0, None))
        # The row under it is a line of the file.
        v.press(y + 2 + v.head, 10)
        self.assertEqual(v.line, 5)

    def test_a_drag_over_a_deleted_line_ends_at_the_line_above_it(self):
        self.edit(OLD[:4] + OLD[5:])
        v = self.open()
        y = next(n for n, item in enumerate(v.screen_rows()) if item[0] == "del")
        k, ci, _ = v.point(y + 1 + v.head, 10, True)
        self.assertEqual((k, ci), (3, len(v.lines[3])))

    def test_the_search_finds_the_file_text_only(self):
        self.edit(OLD[:4] + OLD[5:])  # "line 5" is deleted.
        v = self.open()
        v.set_query("line 5")
        self.assertEqual(v.finder.count, 0, "the search never matches the old text of a deleted line")
        v.set_query("line 6")
        self.assertEqual(v.finder.count, 1)

    def test_the_changes_come_again_after_a_change_on_disk(self):
        lines = list(OLD)
        lines[4] = "five"
        self.edit(lines)
        v = self.open()
        self.assertEqual(len(v.dels), 1)
        test_viewer.git(self.repo, "add", "a.py")
        v.git_result = viewer.git_marks(self.path, "unstaged")
        v.apply_marks()
        self.assertEqual((v.dels, v.dels_on), ({}, False))

    def test_a_new_file_is_all_added(self):
        path = test_viewer.write(os.path.join(self.repo, "new.py"), "a\nb\n")
        v = test_viewer.screen(viewer.Viewer(path, self.home), 20, 60)
        v.git_result = viewer.git_marks(path)
        v.apply_marks()
        self.assertIn(v.bgs["add"], v.row(0))
        self.assertFalse(v.dels_on)

    def test_a_tab_and_a_control_character_in_a_deleted_line(self):
        test_viewer.write(self.path, "a\tb\x01c\n" + "\n".join(OLD) + "\n")
        test_viewer.git(self.repo, "add", "a.py")
        test_viewer.git(self.repo, "commit", "-q", "-m", "tab")
        self.edit(OLD)
        v = self.open()
        self.assertEqual(v.dels[0][0][0], "a   b�c")
        self.assertNotIn("\x01", v.del_row(0, 0))

    def test_a_wide_changed_file_cuts_the_deleted_text_at_the_window(self):
        long = "x" * 200
        test_viewer.write(self.path, long + "\n" + "\n".join(OLD) + "\n")
        test_viewer.git(self.repo, "add", "a.py")
        test_viewer.git(self.repo, "commit", "-q", "-m", "long")
        self.edit(OLD)
        v = self.open()
        row = v.del_row(0, 0)
        self.assertEqual(cells.width_of(row), 1 + v.number_width + 1 + v.text_width + 1)
        self.assertIn("›", row)

    def test_the_marks_and_the_status_line_count_the_file_lines(self):
        lines = OLD[:4] + OLD[5:]
        self.edit(lines)
        v = self.open()
        self.assertEqual(v.starts, [4], "the mark of a removal is on the line above")
        self.assertIn("/39", plain(v.status()))


if __name__ == "__main__":
    unittest.main()
