"""The lazygit look (issue 565): the setting, the frame of a pane, the focus
color, the mouse inside the frame, the blue chosen row, the git codes in the
tree and the folder view, and the diff colors."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  Puts lib on the path.
from hopen import cells, diffview, folder, look, mode, pager, syntaxstyle, themes, tree, ui, viewer

PLAIN = re.compile(r"\033\[[0-9;?]*[A-Za-z]|\0337|\0338")


def plain(text):
    return PLAIN.sub("", text)


class Base(unittest.TestCase):
    def setUp(self):
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        for name in [n for n in os.environ if n.startswith(("HERDR_", "HOPEN_"))]:
            del os.environ[name]
        os.environ["HOPEN_ICONS"] = "off"
        before = (mode.STYLE, mode.PAINT, ui.FRAME, ui.UI_ROW, ui.UI_STATUS, ui.UI_FOCUS)
        self.addCleanup(lambda: (setattr(mode, "STYLE", before[0]), setattr(mode, "PAINT", before[1]),
                                 setattr(ui, "FRAME", before[2]), setattr(ui, "UI_ROW", before[3]),
                                 setattr(ui, "UI_STATUS", before[4]), setattr(ui, "UI_FOCUS", before[5])))
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.home = os.path.join(self.dir, "home")
        os.makedirs(self.home)
        self.work = os.path.join(self.dir, "work")
        os.makedirs(self.work)
        # XDG_CONFIG_HOME, when set (as in CI), wins over the home folder: keep the files in the test home.
        xdg = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": os.path.join(self.home, ".config")})
        xdg.start()
        self.addCleanup(xdg.stop)

    def lazygit(self, look_name="tokyo-night"):
        mode.STYLE = "lazygit"
        mode.apply_ui(look_name)
        return look_name


class SettingTest(Base):
    def test_lazygit_is_a_style(self):
        self.assertIn("lazygit", syntaxstyle.STYLES)
        self.assertIn("lazygit", syntaxstyle.LABELS)
        text, code = syntaxstyle.show(self.home, "style", "lazygit")
        self.assertEqual(code, 0, text)
        self.assertEqual(syntaxstyle.setting(self.home, "style"), "lazygit")
        self.assertEqual(syntaxstyle.setting(self.home, "background"), "auto")
        self.assertFalse(syntaxstyle.painted("lazygit", "auto"), "the lazygit look keeps the background of the terminal")

    def test_look_reads_it_and_the_frame_follows(self):
        syntaxstyle.save(self.home, "style", "lazygit")
        mode.look(self.home, env={})
        mode.apply_ui("tokyo-night")
        self.assertEqual(mode.STYLE, "lazygit")
        self.assertTrue(ui.FRAME)
        mode.look(self.home, env={"HOPEN_SYNTAX_STYLE": "herdspace"})
        mode.apply_ui("tokyo-night")
        self.assertFalse(ui.FRAME)

    def test_the_sample_of_the_palette_menu(self):
        rows = look.style_rows("lazygit", "tokyo-night", True)
        self.assertEqual(len([r for r in rows.split("\n") if r.startswith("lazygit\t")]), 2)
        self.assertIn("(now)", rows)
        self.assertIn("╭ Files", rows)
        self.assertEqual(mode.STYLE, "herdspace", "a sample does not change the style")


class ColorTest(Base):
    def test_the_chosen_row_is_blue_and_readable_in_each_theme(self):
        mode.STYLE = "lazygit"
        for name in [n for n in list(mode.PALETTES) + list(themes.DATA) if n != "auto"]:
            p = mode.palette(name)
            row = mode.lazygit_row(p)
            self.assertGreaterEqual(diffview.contrast(p["fg"], row), 4.5, name)
            self.assertGreaterEqual(diffview.contrast(p["green"], row), 3.0, name)
            self.assertGreaterEqual(diffview.contrast(p["red"], row), 3.0, name)
            self.assertNotEqual(row, p["bg"], name)
            self.assertNotEqual(row, p["row"], f"{name}: the chosen row is blue, not the row color of the theme")

    def test_ui_colors(self):
        self.lazygit("tokyo-night")
        p = mode.palette("tokyo-night")
        self.assertEqual(ui.UI_ROW, mode.lazygit_row(p))
        self.assertEqual(ui.UI_STATUS, p["row"], "the status line keeps the row color of the theme")
        self.assertEqual(ui.UI_FOCUS, p["green"])

    def test_the_diff_colors_are_those_of_delta(self):
        mode.STYLE = "lazygit"
        path = os.path.join(self.dir, "a.py")
        with open(path, "w") as f:
            f.write("x = 1\n")
        v = viewer.Viewer(path, self.home)
        v.fd_out = os.open(os.devnull, os.O_WRONLY)
        self.addCleanup(os.close, v.fd_out)
        self.assertEqual(v.diff_codes("tokyo-night")["add"], cells.bg("#012800"))
        self.assertEqual(v.diff_codes("tokyo-night-day")["del"], cells.bg("#ffe0e0"))
        self.assertEqual(diffview.LAZYGIT["dark"]["add"], "#012800")
        for kind, colors in diffview.LAZYGIT.items():
            self.assertEqual(set(colors), {"add", "add_strong", "del", "del_strong"}, kind)


class FrameScreen(pager.Pager):
    """A screen with a text, to try the frame."""

    def __init__(self, rows=20, cols=60):
        super().__init__(os.path.join(tempfile.gettempdir(), "hopen-lazygit-test"))
        self.size = (rows, cols)
        self.sent = []
        self.rows, self.cols, _ = self.fit(rows, cols)
        self.height = self.rows - 1

    def total(self):
        return 40

    def frame_title(self):
        return "main.py"

    def send(self, text):
        self.sent.append(text)


class FrameTest(Base):
    def test_a_pane_has_a_frame_that_takes_one_row_and_one_column_on_each_side(self):
        self.lazygit()
        s = FrameScreen(20, 60)
        self.assertTrue(s.frame)
        self.assertEqual((s.rows, s.cols), (18, 58))

    def test_other_looks_have_no_frame(self):
        mode.STYLE = "herdspace"
        mode.apply_ui("tokyo-night")
        s = FrameScreen(20, 60)
        self.assertEqual((s.frame, s.rows, s.cols), (False, 20, 60))
        s.write("\033[1;1Hx")
        self.assertEqual(s.sent, ["\033[1;1Hx"])

    def test_a_small_pane_has_no_frame(self):
        self.lazygit()
        for rows, cols in ((7, 60), (20, 23)):
            s = FrameScreen(rows, cols)
            self.assertEqual((s.frame, s.rows, s.cols), (False, rows, cols))

    def test_the_menu_of_the_picker_has_no_frame(self):
        from hopen import opener
        self.assertFalse(opener.Opener.framed)

    def test_the_text_moves_by_one_row_and_one_column(self):
        self.lazygit()
        s = FrameScreen()
        s.write("\033[?2026h\033[1;1H\033[2Khello\033[18;1Hlast\033[?2026l")
        out = s.sent[0]
        self.assertIn("\033[2;2H\033[2Khello", out)
        self.assertIn("\033[19;2Hlast", out)
        self.assertTrue(out.endswith("\033[?2026l"), "the border is inside the synchronized update")

    def test_the_border_has_the_corners_the_title_and_the_place(self):
        self.lazygit()
        s = FrameScreen(10, 40)
        text = plain(s.border())
        top = re.search(r"\033\[1;1H(?:\033\[[0-9;]*m)*(╭[^\033]*╮)", s.border()).group(1)
        bottom = re.search(r"\033\[10;1H(╰[^\033]*╯)", s.border()).group(1)
        self.assertEqual(len(top), 40)
        self.assertEqual(len(bottom), 40)
        self.assertIn(" main.py ", top)
        self.assertIn(" 1 of 40 ", bottom)
        self.assertEqual(len(re.findall("│", text)), 16, "a side at the left and one at the right of each of 8 rows")

    def test_the_border_is_green_with_the_focus_and_dim_without(self):
        p = self.lazygit()
        s = FrameScreen()
        green, dim = ui.sgr(mode.palette(p)["green"]), ui.sgr(ui.UI_DIM)
        self.assertIn(cells.BOLD + green, s.border())
        s.focused = False
        self.assertIn(dim, s.border())
        self.assertNotIn(green, s.border())

    def test_the_focus_keys_change_the_border(self):
        self.lazygit()
        s = FrameScreen()
        s.event = lambda key: None
        keys = iter(["focusout", "focusin", "q"])
        s.next_key = lambda timeout: next(keys)
        s.draw = lambda: None
        s.watch_start = lambda: None
        s.event = lambda key: False if key == "q" else True
        states = []
        orig = s.next_key

        def watching(timeout):
            states.append(s.focused)
            return orig(timeout)
        s.next_key = watching
        s.loop()
        self.assertEqual(states, [True, False, True])

    def test_keys_of_the_focus(self):
        self.assertEqual(pager.keys_of(b"\033[I\033[O"), ["focusin", "focusout"])

    def test_the_mouse_counts_inside_the_frame(self):
        self.lazygit()
        s = FrameScreen(20, 60)
        keys = [("click", 3, 5), ("click", 1, 5), ("click", 3, 1), ("click", 20, 5), ("click", 3, 60),
                ("drag", 2, 2), ("wheel", 3), "j"]
        self.assertEqual(s.inside(keys), [("click", 2, 4), ("drag", 1, 1), ("wheel", 3), "j"])

    def test_the_cursor_goes_back_after_the_border(self):
        self.lazygit()
        s = FrameScreen()
        self.assertTrue(s.border().startswith("\0337"))
        self.assertTrue(s.border().endswith("\0338"))


class TreeTest(Base):
    def repo(self):
        def git(*args):
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
            subprocess.run(["git", "-C", self.work, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                            "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main", *args],
                           check=True, capture_output=True, env=env)
        for name, text in (("a.py", "x = 1\n"), ("b.py", "y = 2\n"), ("c.py", "z = 3\n")):
            with open(os.path.join(self.work, name), "w") as f:
                f.write(text)
        git("init", "-q")
        git("add", ".")
        git("commit", "-q", "-m", "first")
        with open(os.path.join(self.work, "a.py"), "a") as f:
            f.write("x = 2\n")
        with open(os.path.join(self.work, "b.py"), "a") as f:
            f.write("y = 3\n")
        git("add", "b.py")
        with open(os.path.join(self.work, "b.py"), "a") as f:
            f.write("y = 4\n")
        with open(os.path.join(self.work, "new.txt"), "w") as f:
            f.write("n\n")

    def tree(self):
        t = tree.Tree(self.work, self.home, look=self.lazygit())
        t.fd_out = os.open(os.devnull, os.O_WRONLY)
        self.addCleanup(os.close, t.fd_out)
        t.rows, t.cols, t.height = 18, 58, 17
        t.git_result = tree.load_git(t.root, t.names_for_ignore(), False)
        t.apply_git()
        return t

    def test_a_row_has_the_git_code_before_the_name(self):
        self.repo()
        t = self.tree()
        rows = {r.name: plain(t.row(k)).rstrip() for k, r in enumerate(t.rows_list)}
        self.assertRegex(rows["a.py"], r"^ M +a\.py")
        self.assertRegex(rows["b.py"], r"^MM +b\.py")
        self.assertRegex(rows["c.py"], r"^ {3} +c\.py")
        self.assertRegex(rows["new.txt"], r"^\?\? +new\.txt")
        for text in rows.values():
            self.assertNotRegex(text, r"[AM?] *$", "the letter is not at the right edge")

    def test_the_code_has_the_colors_of_lazygit(self):
        self.repo()
        t = self.tree()
        p = mode.palette("tokyo-night")
        green, red = ui.sgr(p["green"]), ui.sgr(p["red"])
        k = next(i for i, r in enumerate(t.rows_list) if r.name == "b.py")
        row = t.row(k)
        self.assertIn(green + "M", row, "staged: green")
        self.assertIn(red + "M", row, "not staged: red")
        k = next(i for i, r in enumerate(t.rows_list) if r.name == "new.txt")
        self.assertIn(red + "??", t.row(k))

    def test_the_chosen_row_is_blue_over_the_full_width(self):
        self.repo()
        t = self.tree()
        row = t.row(t.cursor)
        self.assertTrue(row.startswith(cells.bg(ui.UI_ROW)))
        self.assertGreaterEqual(cells.width_of(row), 56, "the row fills the width of the pane")

    def test_the_herdspace_look_keeps_the_letter_at_the_right(self):
        self.repo()
        mode.STYLE = "herdspace"
        t = tree.Tree(self.work, self.home, look="tokyo-night")
        t.fd_out = os.open(os.devnull, os.O_WRONLY)
        self.addCleanup(os.close, t.fd_out)
        t.rows, t.cols, t.height = 18, 60, 17
        t.git_result = tree.load_git(t.root, t.names_for_ignore(), False)
        t.apply_git()
        k = next(i for i, r in enumerate(t.rows_list) if r.name == "a.py")
        self.assertTrue(plain(t.row(k)).rstrip().endswith("M"))

    def test_the_tree_has_a_title_and_a_place(self):
        self.repo()
        t = self.tree()
        self.assertEqual(t.frame_title(), "Files")
        self.assertRegex(t.frame_hint(), r"^1 of \d+$")


class FolderTest(Base):
    def test_a_row_has_the_git_code_before_the_name(self):
        TreeTest.repo(self)
        v = folder.FolderView(self.work, self.home, look=self.lazygit())
        v.fd_out = os.open(os.devnull, os.O_WRONLY)
        self.addCleanup(os.close, v.fd_out)
        v.rows, v.cols, v.height = 18, 58, 17
        v.git_codes = {}
        codes = {}
        result = folder.git_status(self.work, codes)
        v.git_codes = codes
        v.git_result = (self.work, result)
        v.apply_git()
        rows = {e.name: plain(v.row(k)).rstrip() for k, e in enumerate(v.entries)}
        self.assertTrue(rows["a.py"].startswith(" M a.py"), rows["a.py"])
        self.assertTrue(rows["new.txt"].startswith("?? new.txt"), rows["new.txt"])
        self.assertEqual(v.frame_title(), os.path.basename(self.work))

    def test_the_codes_of_the_status(self):
        codes = {}
        folder.parse_status(" M a.py\0A  b.py\0?? c.txt\0 M sub/inner.py\0", "", codes)
        self.assertEqual(codes, {"a.py": " M", "b.py": "A ", "c.txt": "??"}, "an entry inside a folder has no code of its own")


class SpeedTest(Base):
    def test_a_frame_costs_little(self):
        import time
        self.lazygit()
        s = FrameScreen(50, 200)
        text = "\033[?2026h" + "".join(f"\033[{y};1H\033[2K{'x' * 190}" for y in range(1, 51)) + "\033[?2026l"
        start = time.perf_counter()
        for _ in range(200):
            s.write(text)
        each = (time.perf_counter() - start) / 200 * 1000
        self.assertLess(each, 5.0, f"{each:.3f} ms for a frame of 50 rows")


if __name__ == "__main__":
    unittest.main()
