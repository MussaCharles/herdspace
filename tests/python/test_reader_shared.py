"""The Markdown reader with what it shares with the code viewer: the map from
a rendered line to its source line, the copy keys, the selection, the mouse,
the padding at the end, the git strip, and the switch between the two views."""
import inspect
import os
import re
import shutil
import tempfile
import unittest
from unittest import mock

import test_viewer
from hopen import interact, markdown, reader, viewer

PLAIN = re.compile(r"\033\[[0-9;?]*[A-Za-z]|\033\]8;;[^\033]*\033\\")
GIT = shutil.which("git")
DOC = """---
title: x
---

# Title

A paragraph that is long enough to wrap onto more than one rendered line when the width is small, and it
spans two source lines.

- item one
- item two

```python
a = 1
b = 2
```

| a | b |
|---|---|
| 1 | 2 |

Last.
"""


def plain(text):
    return PLAIN.sub("", text)


class MapTest(unittest.TestCase):
    def page(self, text=DOC, width=30):
        return markdown.render(text, width, color=False)

    def test_each_block_has_its_source_line(self):
        page = self.page()
        self.assertEqual(len(page.source), len(page.lines))
        by_text = {text: source for text, source in zip(page.plain, page.source)}
        self.assertEqual(by_text["# Title"], 5, "the front matter is counted")
        self.assertEqual(by_text["A paragraph that is long"], 7)
        self.assertEqual(by_text["• item one"], 10)
        self.assertEqual(by_text["• item two"], 10)  # A list is one block of the map.
        self.assertEqual(by_text["Last."], 22)

    def test_a_wrapped_paragraph_spreads_over_its_source_lines(self):
        page = self.page()
        rows = [source for text, source in zip(page.plain, page.source) if "paragraph" in text or "width is" in text
                or "two source" in text]
        self.assertEqual(rows[0], 7)
        self.assertEqual(rows[-1], 8)
        self.assertEqual(sorted(rows), rows, "the map never goes back")

    def test_a_code_block_keeps_one_source_line_for_each_line(self):
        page = self.page()
        at = {text.strip(): source for text, source in zip(page.plain, page.source)}
        self.assertEqual((at["a = 1"], at["b = 2"]), (14, 15))

    def test_the_line_of_a_source_line(self):
        page = self.page()
        self.assertEqual(page.plain[page.line_of(22)].strip(), "Last.")
        self.assertEqual(page.line_of(1), 0)
        self.assertEqual(page.line_of(999), len(page.lines) - 1)

    def test_an_empty_page_has_a_map(self):
        page = markdown.render("", 30, color=False)
        self.assertEqual(page.source_of(0), 1)
        self.assertEqual(page.line_of(3), 0)

    def test_the_map_is_the_same_with_colors(self):
        self.assertEqual(markdown.render(DOC, 30).source, self.page().source)


class Base(unittest.TestCase):
    def setUp(self):
        env = mock.patch.dict(os.environ, {"HOPEN_BREADCRUMBS": "off", "HOPEN_SCROLL_PAST": "", "SSH_CONNECTION": "x",
                                           "XDG_CONFIG_HOME": ""})
        env.start()
        self.addCleanup(env.stop)
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.copied = []

    def reader(self, text=DOC, rows=20, cols=80):
        path = os.path.join(self.dir, "doc.md")
        with open(path, "w") as f:
            f.write(text)
        r = reader.Reader(path, self.dir, image_mode="off")
        r.load()
        size = mock.patch.object(reader, "terminal_size", lambda fd: (rows, cols, None))
        size.start()
        self.addCleanup(size.stop)
        r.layout()
        r.fd_out = os.open(os.devnull, os.O_WRONLY)
        r.copy = lambda text, what: self.copied.append((text, what))
        return r

    def frame(self, r):
        out = []
        r.write = out.append
        r.draw()
        return "".join(out)


class SharedTest(Base):
    def test_the_two_screens_use_one_module(self):
        for cls in (viewer.Viewer, reader.Reader):
            self.assertIn(interact.Interact, cls.__mro__)
        for name in ("yank_key", "select_key", "press", "drag", "release", "sel_text", "set_sel", "copy", "shown_path"):
            self.assertNotIn(name, vars(viewer.Viewer), f"{name} lives in interact.py only")
            self.assertNotIn(name, vars(reader.Reader), f"{name} lives in interact.py only")
        self.assertNotIn("def git_marks", inspect.getsource(reader), "the git marks live in gitmarks.py only")
        self.assertNotIn("def git_marks", inspect.getsource(viewer))


class CopyTest(Base):
    def test_y_y_copies_the_text_as_it_shows(self):
        r = self.reader()
        r.line = 4  # The paragraph.
        for key in ("y", "y"):
            r.handle(key)
        text, what = self.copied[-1]
        self.assertNotIn("\033", text)
        self.assertTrue(text.startswith("A paragraph"), text)
        self.assertEqual(what, "line 7")

    def test_y_l_copies_the_path_and_the_line_of_the_source(self):
        r = self.reader()
        r.handle("G")
        r.line = len(r.page.lines)  # The last line is "Last." on line 22 of the file.
        r.handle("y")
        r.handle("l")
        self.assertEqual(self.copied[-1][0], f"{os.path.abspath(r.path)}:22")

    def test_y_p_copies_the_path(self):
        r = self.reader()
        r.handle("y")
        r.handle("p")
        self.assertEqual(self.copied[-1][0], os.path.abspath(r.path))

    def test_y_s_copies_the_markdown_source(self):
        r = self.reader()
        k = next(n for n, text in enumerate(r.page.plain) if text.strip() == "a = 1")
        r.line = k + 1
        r.handle("y")
        r.handle("s")
        self.assertEqual(self.copied[-1][0], "a = 1")
        self.assertIn("the source of line 14", self.copied[-1][1])

    def test_v_selects_rendered_lines_and_y_copies_them_with_no_borders(self):
        r = self.reader()
        top = next(n for n, text in enumerate(r.page.plain) if text.startswith("a │ b"))
        r.line = top + 1
        r.handle("v")
        r.handle("j")
        r.handle("j")
        r.handle("y")
        text = self.copied[-1][0]
        self.assertEqual(text.split("\n"), ["a │ b", "1 │ 2"], "the line of box drawing is not copied")
        self.assertEqual(r.select, 0)

    def test_the_copy_leaves_out_an_image_line(self):
        r = self.reader("one\n\n![alt](x.png)\n\ntwo\n")
        r.image_rows = {2: [(0, mock.Mock(), 0)]}
        text = r.copy_lines(0, len(r.page.lines) - 1)
        self.assertNotIn("alt", text)
        self.assertEqual([t for t in text.split("\n") if t], ["one", "two"])

    def test_a_selection_is_drawn_in_the_colors_of_the_theme(self):
        r = self.reader()
        r.line = 4
        r.handle("v")
        out = self.frame(r)
        on = r.selected_codes()[0]
        self.assertIn(on, out)


class MouseTest(Base):
    def point(self, r, text, nth=0):
        """The screen (row, column) of the first character of TEXT in the rendered lines."""
        k = [n for n, line in enumerate(r.page.plain) if text in line][nth]
        return k - r.top + 1 + r.head, r.left + 1 + r.page.plain[k].index(text)

    def test_a_drag_selects_and_the_release_copies(self):
        r = self.reader()
        row, col = self.point(r, "enough")
        r.press(row, col)
        r.drag(row, col + 5)
        r.release()
        self.assertEqual(self.copied[-1][0], "enough")
        self.assertIn("6 characters", self.copied[-1][1])

    def test_a_drag_over_two_lines_copies_both(self):
        r = self.reader()
        row, col = self.point(r, "A paragraph")
        r.press(row, col)
        r.drag(row + 1, col + 3)
        r.release()
        text = self.copied[-1][0]
        self.assertTrue(text.startswith("A paragraph") and "\n" in text)
        self.assertNotIn("\033", text)

    def test_a_double_click_selects_a_word(self):
        r = self.reader()
        row, col = self.point(r, "paragraph")
        r.press(row, col + 2)
        r.release()
        r.press(row, col + 2)
        r.release()
        self.assertEqual(self.copied[-1][0], "paragraph")

    def test_the_mouse_events_reach_the_selection_through_mouse(self):
        r = self.reader()
        row, col = self.point(r, "enough")
        r.handle(("click", row, col))
        r.handle(("drag", row, col + 5))
        r.handle(("release", row, col + 5))
        self.assertEqual(self.copied[-1][0], "enough")

    def test_a_click_on_a_link_still_follows_it(self):
        r = self.reader("[go](http://example.invalid/x)\n")
        followed = []
        r.follow = followed.append
        r.handle(("click", 1 + r.head, r.left + 2))
        self.assertEqual(followed, ["http://example.invalid/x"])
        self.assertEqual(self.copied, [])

    def test_the_divider_still_drags_the_contents(self):
        r = self.reader("# A\n\n## B\n\n" + "text\n\n" * 30, cols=120)
        self.assertTrue(r.side)
        before = r.side
        r.handle(("click", 3, r.side + 2))
        self.assertTrue(r.resizing)
        r.handle(("drag", 3, r.side + 8))
        r.handle(("release", 3, r.side + 8))
        self.assertFalse(r.resizing)
        self.assertNotEqual(r.side, before)
        self.assertEqual(self.copied, [])


class PaddingTest(Base):
    def test_the_end_of_the_file_stays_above_the_bottom(self):
        r = self.reader("\n\n".join(f"line {n}" for n in range(60)), rows=12)
        r.handle("G")
        self.assertEqual(r.top, r.bottom())
        self.assertEqual(r.bottom(), len(r.page.lines) - r.height + 3)

    def test_zero_turns_the_padding_off(self):
        with mock.patch.dict(os.environ, {"HOPEN_SCROLL_PAST": "0"}):
            r = self.reader("\n\n".join(f"line {n}" for n in range(60)), rows=12)
        self.assertEqual(r.bottom(), len(r.page.lines) - r.height)

    def test_a_short_file_does_not_scroll(self):
        self.assertEqual(self.reader("short\n").bottom(), 0)


@unittest.skipUnless(GIT, "git is not installed")
class GitTest(Base):
    def make(self):
        repo = os.path.join(self.dir, "repo")
        os.makedirs(repo)
        test_viewer.git(repo, "init", "-q")
        path = os.path.join(repo, "doc.md")
        with open(path, "w") as f:
            f.write("# T\n\none\n\ntwo\n\nthree\n")
        test_viewer.git(repo, "add", "doc.md")
        test_viewer.git(repo, "commit", "-q", "-m", "first")
        with open(path, "w") as f:
            f.write("# T\n\none\n\nTWO\n\nthree\n\nnew\n")
        r = reader.Reader(path, self.dir, image_mode="off")
        r.load()
        size = mock.patch.object(reader, "terminal_size", lambda fd: (20, 80, None))
        size.start()
        self.addCleanup(size.stop)
        r.layout()
        r.fd_out = os.open(os.devnull, os.O_WRONLY)
        return r

    def test_a_changed_block_has_the_strip_in_the_gutter(self):
        r = self.make()
        self.assertNotIn(viewer.GLYPHS["chg"], self.frame(r), "no strip before git answers")
        r.git_result = viewer.git_marks(r.path)
        r.apply_marks()
        out = self.frame(r)
        self.assertEqual(out.count(viewer.GLYPHS["chg"]), 2, "one changed line and one added line, no strip on a blank line")
        self.assertIn(r.mark_codes["mark_change"] + viewer.GLYPHS["chg"], out)
        self.assertIn(r.mark_codes["mark_add"] + viewer.GLYPHS["add"], out)
        k = next(n for n, text in enumerate(r.page.plain) if text == "TWO")
        self.assertEqual(r.marks[r.source_line(k)], "chg")
        self.assertIn(f"\033[{k + 1};{r.left}H", out)

    def test_the_text_does_not_move(self):
        r = self.make()
        before = [plain(line) for line in r.page.lines]
        r.git_result = viewer.git_marks(r.path)
        r.apply_marks()
        self.frame(r)
        self.assertEqual([plain(line) for line in r.page.lines], before)

    def test_git_runs_after_the_first_frame(self):
        r = self.make()
        started = []
        r.start_git = lambda: started.append(1)
        self.frame(r)
        self.assertEqual(started, [], "draw never starts git or waits for it")
        r.watch_start()
        self.assertEqual(started, [1])


class SwitchTest(Base):
    def test_m_shows_the_source_at_the_same_place(self):
        r = self.reader()
        k = next(n for n, text in enumerate(r.page.plain) if text.strip() == "b = 2")
        r.line = k + 1
        seen = []

        def nest(view, *args):
            seen.append((view, args))

        r.nest = nest
        self.assertTrue(r.handle("m"))
        view, _ = seen[0]
        self.assertIsInstance(view, viewer.Viewer)
        self.assertEqual(view.start_line, 15)
        self.assertTrue(view.from_reader)

    def test_the_viewer_goes_back_to_the_reader_with_m_and_q(self):
        v = test_viewer.screen(viewer.Viewer(os.path.join(self.dir, "x.md"), self.dir) if self.write("x.md") else None)
        v.from_reader = True
        self.assertFalse(v.handle("m"))
        self.assertFalse(v.handle("q"))

    def write(self, name, text="# T\n\nbody\n"):
        with open(os.path.join(self.dir, name), "w") as f:
            f.write(text)
        return True

    def test_m_in_the_viewer_shows_a_markdown_file_rendered(self):
        self.write("x.md")
        v = test_viewer.screen(viewer.Viewer(os.path.join(self.dir, "x.md"), self.dir))
        seen = []
        v.nest = lambda view, *args: seen.append((view, args))
        self.assertTrue(v.handle("m"))
        view, args = seen[0]
        self.assertIsInstance(view, reader.Reader)
        self.assertTrue(view.from_viewer)
        self.assertEqual(args, (v.current(),))

    def test_m_in_a_file_that_is_not_markdown_says_so(self):
        self.write("x.py", "a = 1\n")
        v = test_viewer.screen(viewer.Viewer(os.path.join(self.dir, "x.py"), self.dir))
        v.nest = lambda *a: self.fail("no reader")
        self.assertTrue(v.handle("m"))
        self.assertIn("not Markdown", v.message)

    def test_the_reader_goes_back_to_the_viewer_with_m(self):
        r = self.reader()
        r.from_viewer = True
        self.assertFalse(r.handle("m"))

    def test_the_reader_started_by_the_viewer_shows_the_line(self):
        r = self.reader()
        r.layout = mock.Mock()
        r.start = mock.Mock()
        r.stop = mock.Mock()
        r.loop = mock.Mock()
        r.run_inside(22)
        self.assertEqual(r.top, min(r.page.line_of(22), r.bottom()))
        r.start.assert_called_once_with(enter=False)
        r.stop.assert_called_once_with(leave=False)


if __name__ == "__main__":
    unittest.main()
