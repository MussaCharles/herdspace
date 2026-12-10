"""hopen --view: the file, the git marks, the colors, the keys, the speed, and
a run in a pseudo terminal."""
import os
import pty
import re
import select
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

import helpers
from hopen import cells, mode, outline, pager, syntax, viewer

PLAIN = re.compile(r"\033\[[0-9;?]*[A-Za-z]")
GIT = shutil.which("git")


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def git(folder, *args):
    subprocess.run(["git", "-C", folder, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                    "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)


def screen(v, rows=12, cols=60):
    """A viewer with a fake terminal of ROWS x COLS, and no output."""
    v.fd_out = os.open(os.devnull, os.O_WRONLY)
    v.rows, v.cols, v.height = rows, cols, rows - 1
    v.text_width = max(1, cols - v.number_width - 2)
    return v


def sample(folder, lines=10000):
    """A Python file of LINES lines, from the modules of hopen."""
    source = []
    lib = os.path.join(helpers.ROOT, "lib", "hopen")
    for name in sorted(os.listdir(lib)):
        if name.endswith(".py"):
            with open(os.path.join(lib, name), encoding="utf-8") as f:
                source += f.read().split("\n")
    return write(os.path.join(folder, "sample.py"), "\n".join((source * (lines // len(source) + 1))[:lines]) + "\n")


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.home = os.path.join(self.dir, "home")
        os.makedirs(self.home)
        self.addCleanup(shutil.rmtree, self.dir, True)

    def viewer(self, text, name="a.py", **options):
        path = write(os.path.join(self.dir, name), text)
        return screen(viewer.Viewer(path, self.home, **options))


class FileTest(Base):
    def test_tabs_line_ends_and_control_characters(self):
        path = write(os.path.join(self.dir, "x.txt"), "a\tb\r\nc\033[31md\n")
        lines, binary = viewer.read_lines(path)
        self.assertEqual(lines, ["a   b", "c�[31md"], "a file cannot send its own terminal codes")
        self.assertFalse(binary)

    def test_a_binary_file(self):
        path = os.path.join(self.dir, "x.bin")
        with open(path, "wb") as f:
            f.write(b"\x00\x01ab\n")
        lines, binary = viewer.read_lines(path)
        self.assertTrue(binary)
        self.assertNotIn("\x00", "".join(lines))

    def test_file_and_line(self):
        path = write(os.path.join(self.dir, "a.py"), "x\n")
        self.assertEqual(viewer.split_target(path + ":12"), (path, 12))
        self.assertEqual(viewer.split_target(path), (path, 0))
        odd = write(os.path.join(self.dir, "b:3"), "x\n")
        self.assertEqual(viewer.split_target(odd), (odd, 0), "a name that ends with :N keeps its name")

    def test_a_missing_file_fails(self):
        with mock.patch("sys.stderr"):
            self.assertEqual(viewer.main([os.path.join(self.dir, "none")], self.home), 1)
            self.assertEqual(viewer.main([], self.home), 2)
            self.assertEqual(viewer.main(["a", "--line", "x"], self.home), 2)

    def test_with_no_terminal_it_prints_the_file(self):
        path = write(os.path.join(self.dir, "a.py"), "def f():\n\treturn 1\n")
        out = helpers.launch("--view", path, home=self.home)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout, "def f():\n    return 1\n")


class DiffTest(unittest.TestCase):
    def test_parse_diff(self):
        out = ("@@ -0,0 +1,2 @@\n+a\n+b\n@@ -5 +7 @@\n-x\n+y\n@@ -9,2 +10,0 @@\n-gone\n-gone\n"
               "@@ -1 +0,0 @@\n-top\n")
        self.assertEqual(viewer.parse_diff(out), {1: "add", 2: "add", 7: "chg", 10: "del"})
        self.assertEqual(viewer.parse_diff("@@ -1,1 +0,0 @@\n-a\n"), {1: "del"}, "a removal at the top")


@unittest.skipUnless(GIT, "needs git")
class GitTest(Base):
    def test_marks_in_a_repository(self):
        repo = os.path.join(self.dir, "repo")
        os.makedirs(repo)
        git(repo, "init", "-q")
        path = write(os.path.join(repo, "a.py"), "one\ntwo\nthree\n")
        self.assertEqual(viewer.git_marks(path)[0], "untracked")
        git(repo, "add", "a.py")
        git(repo, "commit", "-q", "-m", "first")
        self.assertEqual(viewer.git_marks(path)[0], {})
        write(path, "one\nTWO\nthree\nfour\n")
        git(repo, "add", "a.py")
        write(path, "zero\none\nTWO\nthree\nfour\n")
        marks, git_dir = viewer.git_marks(path, "head")
        self.assertEqual(marks, {1: "add", 3: "chg", 5: "add"})
        self.assertTrue(os.path.isdir(git_dir))
        self.assertEqual(viewer.git_marks(path, "unstaged")[0], {1: "add"}, "only the change that is not staged")

    def test_a_repository_with_no_commit(self):
        repo = os.path.join(self.dir, "new")
        os.makedirs(repo)
        git(repo, "init", "-q")
        path = write(os.path.join(repo, "a.py"), "a\n")
        git(repo, "add", "a.py")
        self.assertEqual(viewer.git_marks(path)[0], {1: "add"})

    def test_outside_a_repository(self):
        path = write(os.path.join(self.dir, "a.py"), "a\n")
        with mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": self.dir}):
            self.assertIsNone(viewer.git_marks(path)[0])

    def test_the_viewer_shows_the_marks_and_jumps_to_them(self):
        repo = os.path.join(self.dir, "repo")
        os.makedirs(repo)
        git(repo, "init", "-q")
        path = write(os.path.join(repo, "a.py"), "".join(f"line {n}\n" for n in range(1, 101)))
        git(repo, "add", "a.py")
        git(repo, "commit", "-q", "-m", "first")
        lines = [f"line {n}" for n in range(1, 101)]
        lines[19] = "changed"
        lines.insert(60, "added")
        write(path, "\n".join(lines) + "\n")
        v = screen(viewer.Viewer(path, self.home))
        v.git_result = viewer.git_marks(path)
        v.apply_marks()
        self.assertEqual(v.starts, [20, 61])
        self.assertIn(viewer.GLYPHS["chg"], v.row(19))
        v.handle("]")
        self.assertEqual((v.line, v.top), (20, 20 - 1 - viewer.MARGIN))
        v.handle("esc")  # ]] is the next symbol, so another key comes between two changes.
        v.handle("]")
        self.assertEqual(v.line, 61)
        v.handle("esc")
        v.handle("]")
        self.assertEqual(v.message, "No more changes below.")
        v.handle("esc")
        v.handle("[")
        self.assertEqual(v.line, 20)
        screen(v, 12, 120)
        self.assertIn("2 changes since the last commit", v.status())


class ViewerTest(Base):
    def test_colors_only_in_the_window(self):
        v = self.viewer("def f(x):\n    return 'a'  # note\n")
        row = v.row(0)
        self.assertIn(v.codes["kw"] + "def", row)
        self.assertEqual(PLAIN.sub("", row), " 1 def f(x):")
        self.assertIn(v.codes["com"] + "# note", v.row(1))

    def test_a_long_line_shows_a_mark_and_moves_sideways(self):
        v = self.viewer("x = '" + "a" * 200 + "'\n")
        self.assertTrue(PLAIN.sub("", v.row(0)).endswith("›"))
        self.assertEqual(len(PLAIN.sub("", v.row(0))), 3 + v.text_width + 1)
        v.handle("l")
        self.assertEqual(v.left, viewer.HSTEP)
        self.assertTrue(PLAIN.sub("", v.row(0)).startswith(" 1 aaa"))
        v.handle("0")
        self.assertEqual(v.left, 0)
        v.handle("h")
        self.assertEqual(v.left, 0)

    def test_wide_characters_fit_the_window(self):
        v = self.viewer("s = '" + "日本" * 40 + "'\n", name="a.txt")
        text = PLAIN.sub("", v.row(0))[4:].rstrip("›")
        self.assertLessEqual(cells.width_of(text), v.text_width)

    def test_a_long_string_over_many_lines(self):
        text = 'a = """\n' + "inside\n" * 3000 + '"""\nb = 1\n'
        v = self.viewer(text)
        v.handle("G")
        last = v.row(len(v.lines) - 1)
        self.assertIn(v.codes["num"] + "1", last, "the line after the string has its own colors")
        self.assertIn(v.codes["str"] + "inside", v.row(1500))

    def test_the_search_marks_the_matches(self):
        v = self.viewer("".join(f"x{n} = {n}\n" for n in range(100)))
        v.set_query("x5")
        self.assertEqual(v.finder.count, 11)
        self.assertIn(pager.MATCH, v.row(5))
        v.next_match(1)
        self.assertEqual(v.line, 6)
        v.next_match(1)
        self.assertEqual(v.line, 51)
        v.handle("back")
        self.assertEqual(v.top, 6 - 1 - viewer.MARGIN)
        v.handle("forward")
        self.assertEqual(v.top, 51 - 1 - viewer.MARGIN)
        v.handle("esc")
        self.assertNotIn(pager.MATCH, v.row(5))

    def test_go_to_a_line_and_choose_one_with_the_mouse(self):
        v = self.viewer("".join(f"{n}\n" for n in range(1, 201)))
        with mock.patch.object(v, "ask", return_value="150"):
            v.handle(":")
        self.assertEqual((v.line, v.top), (150, 150 - 1 - viewer.MARGIN))
        v.handle(("click", 3, 10))
        self.assertEqual(v.line, v.top + 3)
        self.assertIn("e: edit at this line", v.message)

    def test_the_place_and_the_kind_of_changes_are_kept(self):
        v = self.viewer("".join(f"{n}\n" for n in range(1, 201)))
        v.handle("G")
        v.handle("c")
        v.keep_place()
        again = screen(viewer.Viewer(v.path, self.home))
        again.go_start()
        self.assertEqual(again.top, v.bottom())
        self.assertEqual(again.changes, "unstaged")
        at_line = screen(viewer.Viewer(v.path, self.home, line=10))
        at_line.go_start()
        self.assertEqual((at_line.line, at_line.top), (10, 10 - 1 - viewer.MARGIN))

    def test_e_opens_the_editor_at_the_line(self):
        v = self.viewer("".join(f"{n}\n" for n in range(1, 201)), line=42)
        v.go_start()
        with mock.patch.object(v, "leave"), mock.patch.object(viewer.core, "exec_program") as run, \
                mock.patch.dict(os.environ, {"EDITOR": "nvim"}):
            v.handle("e")
        self.assertEqual(run.call_args[0][0], ["nvim", "+42", v.path])

    def edit(self, v, text, bump=1):
        """Write TEXT in the file of V, with a new time, as an agent does."""
        write(v.path, text)
        now = time.time_ns() + bump * 10 ** 9
        os.utime(v.path, ns=(now, now))

    def look(self, v):
        v.checked = 0
        return v.idle()

    def test_the_file_loads_again_when_it_changes(self):
        v = self.viewer("a\n")
        v.start_git = v.start_bat = lambda: None
        self.edit(v, "a\nb\nc\n")
        self.assertFalse(self.look(v), "the first look waits to see if the file is still written")
        self.assertEqual(v.idle_timeout(), viewer.SETTLE)
        self.assertTrue(self.look(v))
        self.assertEqual(v.lines, ["a", "b", "c"])
        self.assertEqual(v.message, "Changed on disk: lines 2-3")
        self.assertEqual(v.idle_timeout(), viewer.CHECK)

    def test_a_file_that_is_still_written_loads_once_when_it_stops(self):
        v = self.viewer("a\n")
        v.start_git = v.start_bat = lambda: None
        loads = []
        original = v.reload
        v.reload = lambda: loads.append(1) or original()
        for n in range(2, 5):
            self.edit(v, "a\n" * n, bump=n)
            self.assertFalse(self.look(v))
        self.assertEqual(loads, [])
        self.assertTrue(self.look(v))
        self.assertEqual(len(loads), 1)

    def test_a_long_write_still_shows_after_the_longest_wait(self):
        v = self.viewer("a\n")
        v.start_git = v.start_bat = lambda: None
        self.edit(v, "a\nb\n", bump=1)
        self.look(v)
        v.settling -= viewer.LONGEST + 1  # The first change was seen long ago.
        self.edit(v, "a\nb\nc\n", bump=2)
        self.assertTrue(self.look(v))
        self.assertEqual(len(v.lines), 3)

    def test_the_place_and_the_chosen_line_stay(self):
        v = self.viewer("".join(f"{n}\n" for n in range(1, 201)))
        v.start_git = v.start_bat = lambda: None
        v.top, v.line = 100, 120
        self.edit(v, "".join(f"{n}\n" for n in range(1, 201)).replace("150\n", "changed\n"))
        self.look(v)
        self.assertTrue(self.look(v))
        self.assertEqual((v.top, v.line), (100, 120))
        self.assertEqual(v.message, "Changed on disk: line 150")

    def test_a_shorter_file_keeps_the_place_inside_the_file(self):
        v = self.viewer("".join(f"{n}\n" for n in range(1, 201)))
        v.start_git = v.start_bat = lambda: None
        v.top, v.line = 150, 180
        self.edit(v, "".join(f"{n}\n" for n in range(1, 31)))
        self.look(v)
        self.assertTrue(self.look(v))
        self.assertEqual(v.line, 30)
        self.assertLessEqual(v.top, v.bottom())

    def test_a_file_that_is_replaced_by_a_rename_loads_again(self):
        v = self.viewer("aaaa\n")
        v.start_git = v.start_bat = lambda: None
        st = os.stat(v.path)
        other = v.path + ".new"
        write(other, "bbbb\n")
        os.utime(other, ns=(st.st_atime_ns, st.st_mtime_ns))  # The same size and time, a new inode.
        os.replace(other, v.path)
        self.look(v)
        self.assertTrue(self.look(v))
        self.assertEqual(v.lines, ["bbbb"])

    def test_a_deleted_file_keeps_its_text_and_says_so(self):
        v = self.viewer("a\nb\n")
        os.unlink(v.path)
        self.assertTrue(self.look(v))
        self.assertIn("deleted", v.message)
        self.assertEqual(v.lines, ["a", "b"])
        self.assertFalse(self.look(v), "it says so once")

    def test_the_marks_come_again_after_a_change(self):
        folder = self.dir
        git(folder, "init", "-q")
        path = write(os.path.join(folder, "m.py"), "a = 1\nb = 2\n")
        git(folder, "add", "m.py")
        git(folder, "commit", "-qm", "x")
        v = screen(viewer.Viewer(path, self.home))
        v.git_result = viewer.git_marks(path)
        v.apply_marks()
        self.assertEqual(v.marks, {})
        self.edit(v, "a = 1\nb = 3\n")
        self.look(v)
        self.look(v)
        for _ in range(100):
            if not v.git_busy:
                break
            time.sleep(0.05)
        v.apply_marks()
        self.assertEqual(v.marks, {2: "chg"})

    def test_changed_lines_says_which_lines_differ(self):
        self.assertEqual(viewer.changed_lines(["a", "b"], ["a", "b"]), "")
        self.assertEqual(viewer.changed_lines(["a", "b", "c"], ["a", "x", "c"]), "line 2")
        self.assertEqual(viewer.changed_lines(["a"], ["a", "b", "c"]), "lines 2-3")
        self.assertEqual(viewer.changed_lines(["a", "b", "c", "d"], ["a", "d"]), "2 lines removed near line 2")
        self.assertEqual(viewer.changed_lines([], ["a"]), "line 1")

    def test_an_idle_poll_is_one_stat(self):
        v = self.viewer("a\n")
        start = time.perf_counter()
        for _ in range(200):
            v.checked = 0
            v.idle()
        took = (time.perf_counter() - start) * 1000 / 200
        self.assertLess(took, 0.1, f"{took:.4f} ms")

    def test_bat_colors_a_file_with_no_table(self):
        stub = os.path.join(self.dir, "bin")
        os.makedirs(stub)
        write(os.path.join(stub, "bat"), "#!/bin/sh\nprintf '\\033[38;2;1;2;3mkey\\033[0m = 1\\nother\\n'\n")
        os.chmod(os.path.join(stub, "bat"), 0o755)
        with mock.patch.dict(os.environ, {"PATH": stub + os.pathsep + os.environ.get("PATH", "")}):
            spans = viewer.bat_spans("x", "Dracula", ["key = 1", "different"])
        self.assertEqual(spans, [[(0, 3, "\033[38;2;1;2;3m")], []], "a line that does not match gets no colors")

    def test_the_help_box_has_two_columns_at_80_columns_and_pages_in_a_short_window(self):
        v = self.viewer("a\n" * 100)
        screen(v, 24, 80)
        v.handle("f1")
        text = PLAIN.sub("", v.help_over())
        keys = v.help_keys()
        for _, what in keys:
            self.assertIn(what[:12], text, "every key shows in 80x24")
        self.assertNotIn("page 1 of", text)
        screen(v, 12, 50)
        v.handle("x")
        v.handle("f1")
        first = PLAIN.sub("", v.help_over())
        self.assertIn("page 1 of", first)
        v.handle(" ")
        self.assertTrue(v.helping, "Space shows the next page")
        second = PLAIN.sub("", v.help_over())
        self.assertIn("page 2 of", second)
        self.assertNotEqual(first, second)
        v.handle("b")
        self.assertIn("page 1 of", PLAIN.sub("", v.help_over()))
        seen = set()
        pages = outline.help_layout(len(keys), 50, 12, 0)[2]
        for _ in range(pages):
            seen.update(what for _, what in keys if what[:12] in PLAIN.sub("", v.help_over()))
            v.handle(" ")
        self.assertEqual(len(seen), len({what for _, what in keys}), "the pages together show every key")
        v.handle("x")
        self.assertFalse(v.helping)
        self.assertEqual(v.help_page, 0)

    def test_the_status_line(self):
        v = self.viewer("a\n" * 100)
        screen(v, 12, 400)
        self.assertIn("1/100", PLAIN.sub("", v.status()))
        screen(v, 40, 120)
        v.handle("f1")
        self.assertTrue(v.helping)
        self.assertIn("edit at the line", PLAIN.sub("", v.help_over()))
        v.handle("x")
        self.assertFalse(v.helping, "any key closes the help")
        v.in_repo, v.starts = True, [3, 9]
        for cols in (40, 60, 120):
            screen(v, 12, cols)
            line = PLAIN.sub("", v.status())
            self.assertIn("q: quit", line, f"a pane {cols} cells wide")
            self.assertLessEqual(cells.width_of(line), cols)


class SearchTest(Base):
    def numbered(self, n=200):
        return self.viewer("".join(f"line {k} word{k % 7}\n" for k in range(1, n + 1)))

    def type(self, v, key, *text):
        """Press KEY, then type TEXT and Enter (or the keys given), as a person does."""
        v.pending = list(text)
        v.handle(key)

    def test_slash_searches_forward_and_n_and_N_go_on(self):
        v = self.numbered()
        self.type(v, "/", *"word3", "\r")
        self.assertEqual((v.query, v.finder.count), ("word3", 29))
        self.assertEqual(v.line, 10, "the first match after the line MARGIN rows below the top")
        first = v.line
        v.handle("n")
        self.assertEqual(v.line, first + 7)
        v.handle("N")
        self.assertEqual(v.line, first)
        v.handle("N")
        self.assertEqual(v.line, 3, "the match above the first one that was shown")
        v.handle("N")
        self.assertEqual(v.line, 199, "N from the first match of the file goes round to the last")
        self.assertIn("round", v.message)

    def test_question_mark_searches_backward(self):
        v = self.numbered()
        screen(v, 12, 120)
        v.handle("G")
        self.type(v, "?", *"word3", "\r")
        last = v.line
        self.assertEqual(last % 7, 3)
        self.assertGreater(last, 150)
        v.handle("n")
        self.assertEqual(v.line, last - 7, "n goes on in the direction of the search")
        v.handle("N")
        self.assertEqual(v.line, last)
        self.assertIn("?word3", PLAIN.sub("", v.status()))

    def test_the_match_count_and_the_number_show_in_the_status_line(self):
        v = self.numbered()
        screen(v, 12, 120)
        self.type(v, "/", *"word3", "\r")
        self.assertIn("[2/29] /word3", PLAIN.sub("", v.status()), "the match of line 3 is before the first one shown")
        v.handle("n")
        self.assertIn("[3/29]", PLAIN.sub("", v.status()))
        self.type(v, "/", *"nothing", "\r")
        self.assertIn("No match for /nothing", PLAIN.sub("", v.status()))

    def test_the_matches_show_while_typing_and_esc_puts_everything_back(self):
        v = self.numbered()
        v.top, v.line = 20, 0
        seen = []
        original = v.draw
        v.draw = lambda: (seen.append((v.query, v.top)), original())
        self.type(v, "/", *"line 15", "esc")
        v.draw = original
        self.assertIn(("line 15", 149 - viewer.MARGIN), seen, "the first match after the screen")
        self.assertEqual((v.top, v.query, v.line), (20, "", 0))

    def test_an_empty_answer_repeats_the_last_search(self):
        v = self.numbered()
        self.type(v, "/", *"word3", "\r")
        first = v.line
        self.type(v, "/", "\r")
        self.assertEqual(v.line, first + 7)

    def test_the_search_ignores_case_unless_there_is_a_capital(self):
        v = self.viewer("Alpha\nalpha\nALPHA\n")
        self.assertEqual(v.finder.set("alpha"), 3)
        self.assertEqual(v.finder.set("Alpha"), 1)
        self.assertEqual(v.finder.set("ALPHA"), 1)

    def test_a_match_far_to_the_right_moves_the_text(self):
        v = self.viewer("x" * 300 + "needle\n")
        self.type(v, "/", *"needle", "\r")
        self.assertGreater(v.left, 0)
        self.assertIn("needle", PLAIN.sub("", v.row(0)))

    def test_the_current_match_is_marked_apart(self):
        v = self.viewer("ab ab ab\n")
        self.type(v, "/", "a", "b", "\r")
        self.assertEqual(v.hit, (0, 0))
        self.assertIn(pager.NOW, v.row(0))
        self.assertEqual(v.row(0).count(pager.NOW), 1)
        self.assertEqual(v.row(0).count(pager.MATCH), 2)

    def test_a_text_that_changes_length_in_lower_case_still_matches(self):
        v = self.viewer("\u0130stanbul x\nstanbul\n")
        self.assertEqual(v.finder.set("stanbul"), 2)
        self.assertEqual(v.finder.place(v.finder.after(1)), (0, 1))
        self.assertEqual(v.finder.place(v.finder.after(2)), (1, 0))

    def test_go_to_a_line(self):
        v = self.numbered()
        self.type(v, ":", "5", "0", "\r")
        self.assertEqual(v.line, 50)
        self.type(v, "\x07", "+", "1", "0", "\r")
        self.assertEqual(v.line, 60)
        self.type(v, ":", "-", "2", "0", "\r")
        self.assertEqual(v.line, 40)
        self.type(v, ":", "$", "\r")
        self.assertEqual(v.line, 200)
        self.type(v, ":", "9", "9", "9", "9", "\r")
        self.assertEqual(v.line, 200, "a number past the end goes to the last line")
        self.type(v, ":", "x", "\r")
        self.assertIn("Not a line number", v.message)

    def test_f1_and_g_question_mark_show_the_help_and_g_question_mark_stays(self):
        v = self.numbered()
        v.top = 50
        screen(v, 40, 120)
        v.handle("f1")
        self.assertIn("go to a line", PLAIN.sub("", v.help_over()))
        v.handle("x")
        v.handle("g")
        self.assertEqual(v.top, 0)
        v.handle("?")
        self.assertIn("go to a line", PLAIN.sub("", v.help_over()))
        self.assertEqual(v.top, 50, "g? does not move the text")
        self.assertEqual(v.back, [])

    def test_the_start_query_goes_to_the_first_match(self):
        v = self.viewer("".join(f"a{n}\n" for n in range(100)), query="a42")
        v.go_start()
        self.assertEqual(v.line, 43)

    def test_the_keys_of_f1(self):
        self.assertEqual(pager.keys_of(b"\033OP"), ["f1"])
        self.assertEqual(pager.keys_of(b"\033[11~"), ["f1"])



class SpeedTest(Base):
    """The first screen and the frames of a file of 10,000 lines. The limits
    are the goals of issue 440: tools/bench-viewer.py prints the numbers."""

    def best(self, fn, runs=5):
        times = []
        for _ in range(runs):
            start = time.perf_counter()
            fn()
            times.append(time.perf_counter() - start)
        return min(times) * 1000

    def test_the_first_screen_is_under_30_ms(self):
        path = sample(self.dir)
        took = self.best(lambda: screen(viewer.Viewer(path, self.home), 50, 120).draw())
        self.assertLess(took, 30, f"{took:.1f} ms")

    def test_a_scroll_frame_is_under_1_ms(self):
        v = screen(viewer.Viewer(sample(self.dir), self.home), 50, 120)
        v.draw()
        start, frames = time.perf_counter(), 0
        for top in range(0, v.bottom(), 3):
            v.top = top
            v.draw()
            frames += 1
        took = (time.perf_counter() - start) * 1000 / frames
        self.assertLess(took, 1, f"{took:.3f} ms for each frame")

    def test_the_end_of_the_file_is_under_30_ms(self):
        path = sample(self.dir)

        def jump():
            v = screen(viewer.Viewer(path, self.home), 50, 120)
            v.handle("G")
            v.draw()
        took = self.best(jump)
        self.assertLess(took, 30, f"{took:.1f} ms")

    def test_a_search_in_100000_lines_is_fast(self):
        path = sample(self.dir, 100000)
        for query, limit in (("import", 60), ("e", 60), ("zzz_not_in_the_file", 60)):
            v = screen(viewer.Viewer(path, self.home), 50, 120)
            v.draw()
            start = time.perf_counter()
            v.set_query(query)
            v.next_match(1)
            v.draw()
            took = (time.perf_counter() - start) * 1000
            self.assertLess(took, limit, f"{query}: {took:.1f} ms")
            start = time.perf_counter()
            v.next_match(1)
            v.draw()
            took = (time.perf_counter() - start) * 1000
            self.assertLess(took, 10, f"n after {query}: {took:.1f} ms")

    def test_the_viewer_loads_only_its_modules(self):
        path = write(os.path.join(self.dir, "a.py"), "x = 1\n")
        out = subprocess.run([sys.executable, "-I", "-B", "-X", "importtime", str(helpers.MAIN), "hopen", "dev",
                              str(helpers.BIN), "--view", path], capture_output=True, text=True,
                             stdin=subprocess.DEVNULL)
        self.assertEqual(out.returncode, 0, out.stderr)
        loaded = {line.split("|")[-1].strip() for line in out.stderr.splitlines() if "|" in line}
        # Some systems load more modules at each start of Python, for example
        # Ubuntu loads threading for apport. Those do not count.
        bare = subprocess.run([sys.executable, "-I", "-B", "-X", "importtime", "-c", "pass"], capture_output=True,
                              text=True)
        loaded -= {line.split("|")[-1].strip() for line in bare.stderr.splitlines() if "|" in line}
        for heavy in ("hopen.markdown", "hopen.reader", "hopen.images", "hopen.palette", "hopen.main",
                      "hopen.cli", "subprocess", "threading"):
            self.assertNotIn(heavy, loaded)


class WiringTest(Base):
    def test_palette_and_completion(self):
        from hopen import completion
        from hopen.palette import files as palette_files
        self.assertIn("view", palette_files.ACTIONS)
        for shell in ("zsh", "bash"):
            self.assertIn("--view", completion.completion_script(shell))

    def test_the_palette_action_opens_the_chosen_file(self):
        from hopen import palette
        from hopen.palette import files as palette_files
        write(os.path.join(self.dir, "b.py"), "x\n")
        ctx = mock.Mock(dir=self.dir, home=self.home, self_path="/b/hopen")
        with mock.patch.object(palette_files.ui, "choose", return_value="b.py"), \
                mock.patch.object(palette_files, "open_place", return_value=0) as opened:
            self.assertEqual(palette_files.view(ctx, "view"), 0)
        self.assertEqual(opened.call_args.args[1:], ("view", "b.py", self.dir, "/b/hopen --view b.py"))
        self.assertTrue(opened.call_args.kwargs["popup"])
        self.assertTrue(callable(palette.open_place))

    def test_main_takes_the_option_too(self):
        path = write(os.path.join(self.dir, "a.py"), "x = 1\n")
        out = helpers.launch("--line", "1", "--view", path, home=self.home)
        self.assertEqual((out.returncode, out.stdout), (0, "x = 1\n"), out.stderr)


class SyntaxTest(unittest.TestCase):
    def test_each_language_compiles_and_has_a_style_for_each_span(self):
        styles = set(mode.SYNTAX)
        for name in syntax.LANGUAGES:
            lexer = syntax.lexer(name)
            spans, _ = lexer.line('x = "a" + 12 # c // c -- c /* c */ <a b="c"> @d $e [f]', None)
            self.assertTrue(all(style in styles for _, _, style in spans), name)

    def test_the_scan_of_states_agrees_with_the_colors(self):
        lib = os.path.join(helpers.ROOT, "lib", "hopen")
        for name in sorted(os.listdir(lib)):
            if not name.endswith(".py"):
                continue
            with open(os.path.join(lib, name), encoding="utf-8") as f:
                lines = f.read().split("\n")
            lexer = syntax.lexer("python")
            colored = scanned = None
            for n, line in enumerate(lines):
                _, colored = lexer.line(line, colored)
                scanned = lexer.state_after(line, scanned)
                self.assertEqual(colored, scanned, f"{name}:{n + 1}")

    def test_languages_by_name(self):
        for path, first, lang in (("a.py", "", "python"), ("x/Dockerfile", "", "dockerfile"),
                                  ("Makefile", "", "make"), ("a.tsx", "", "js"), ("run", "#!/usr/bin/env bash", "shell"),
                                  ("run", "#!/usr/bin/python3.12", "python"), (".zshrc", "", "shell"),
                                  ("a.unknown", "", None), ("a.go", "", "go"), ("a.SQL", "", "sql")):
            self.assertEqual(syntax.language_of(path, first), lang, path)

    def test_some_tokens(self):
        def styled(lang, text):
            spans, _ = syntax.lexer(lang).line(text, None)
            return [(text[s:e], style) for s, e, style in spans]
        self.assertEqual(styled("go", "func main() { return nil }"),
                         [("func", "kw"), ("main", "fn"), ("return", "kw"), ("nil", "kw")])
        self.assertEqual(styled("sql", "select * FROM t -- c"), [("select", "kw"), ("FROM", "kw"), ("-- c", "com")])
        self.assertEqual(styled("json", '"a": [1, true]'), [('"a"', "fn"), ("1", "num"), ("true", "kw")])
        self.assertEqual(styled("shell", 'echo "$HOME" $x'), [('"$HOME"', "str"), ("$x", "var")])
        self.assertEqual(styled("diff", "+new"), [("+new", "add")])
        self.assertEqual(styled("html", '<a href="x">'), [("<a", "kw"), ("href", "fn"), ('"x"', "str"), (">", "kw")])


class PseudoTerminalTest(Base):
    def test_a_run_in_a_terminal(self):
        path = write(os.path.join(self.dir, "a.py"), "".join(f"value_{n} = {n}\n" for n in range(1, 301)))
        pid, fd = pty.fork()
        if pid == 0:
            os.environ["HOME"] = self.home
            for key in [k for k in os.environ if k.startswith("HERDR_")]:
                del os.environ[key]
            os.execv(str(helpers.BIN), [str(helpers.BIN), "--view", path])
        import fcntl
        import termios
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 20, 80, 0, 0))
        out, steps, start = b"", [b"G", b"/value_150\r", b"q"], time.time()
        try:
            while time.time() - start < 10:
                if select.select([fd], [], [], 0.1)[0]:
                    try:
                        chunk = os.read(fd, 65536)
                    except OSError:
                        chunk = b""
                    if not chunk:
                        os.waitpid(pid, 0)
                        pid = 0
                        break
                    out += chunk
                elif steps and b"\033[?2026l" in out:
                    os.write(fd, steps.pop(0))
                if not steps and os.waitpid(pid, os.WNOHANG)[0]:
                    pid = 0
                    break
        finally:
            if pid:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
            os.close(fd)
        text = out.decode(errors="replace")
        self.assertEqual(pid, 0, "q quits")
        self.assertIn("value_300", text, "G goes to the end")
        self.assertIn("[1/1] /value_150", PLAIN.sub("", text))
        self.assertTrue(text.rstrip().endswith("\033[?1049l"), "the viewer gives the screen back")
        with open(os.path.join(self.home, ".cache", "herdspace", "viewer", "settings.json"), encoding="utf-8") as f:
            self.assertIn(os.path.abspath(path), f.read(), "the viewer keeps the place")


if __name__ == "__main__":
    unittest.main()
