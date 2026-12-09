"""The inline blame of the viewer: the parser of git blame --porcelain, the
words after the chosen line, gb and gB, and the cases that git cannot answer."""
import os
import shutil
import time
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib on the path)
from hopen import blame, cells, palette, viewer
import test_viewer
from test_viewer import Base, git, write

GIT = shutil.which("git")
A, B, ZERO = "a" * 40, "b" * 40, "0" * 40
SAMPLE = (
    f"{A} 1 1 2\nauthor Jane Doe\nauthor-mail <jane@example.com>\nauthor-time 1700000000\nauthor-tz +0000\n"
    "committer Jane Doe\ncommitter-time 1700000000\nsummary Fix the timeout\nfilename a.py\n\tone\n"
    f"{A} 2 2\n\ttwo\n"
    f"{B} 3 3 1\nauthor Sam Roe\nauthor-time 1690000000\nsummary Add the cache\nprevious {A} a.py\nfilename a.py\n\tthree\n"
    f"{ZERO} 4 4 1\nauthor Not Committed Yet\nauthor-time 1710000000\nsummary Version of a.py in the working tree\n"
    "filename a.py\n\tfour\n"
)
NOW = 1700000000 + 3 * 86400


class ParserTest(unittest.TestCase):
    def test_the_porcelain_output(self):
        b = blame.parse(SAMPLE)
        self.assertEqual(b.lines, [A, A, B, ZERO])
        self.assertEqual(b.at(1), (A, "Jane Doe", 1700000000, "Fix the timeout"))
        self.assertEqual(b.at(2), b.at(1), "a line of a commit that was seen takes its facts")
        self.assertEqual(b.at(3)[1:], ("Sam Roe", 1690000000, "Add the cache"))
        self.assertIsNone(b.at(0))
        self.assertIsNone(b.at(5))

    def test_the_words(self):
        b = blame.parse(SAMPLE)
        self.assertEqual(b.text(1, NOW), "Jane Doe, 3 days ago · Fix the timeout")
        self.assertEqual(b.text(4, NOW), "Not committed yet", "a line that no commit holds")
        self.assertEqual(b.text(9, NOW), "")

    def test_a_tab_in_the_text_and_odd_lines(self):
        out = f"{A} 1 1 1\nauthor X\nauthor-time bad\nsummary s\n\t\tindented\n\n{A} 2 2\n\tx\n"
        b = blame.parse(out)
        self.assertEqual(b.lines, [A, A])
        self.assertEqual(b.at(1)[2], 0, "a time that is no number is 0")
        self.assertEqual(blame.parse("").lines, [])

    def test_the_time_that_passed(self):
        self.assertEqual(blame.ago(5), "just now")
        self.assertEqual(blame.ago(60), "1 minute ago")
        self.assertEqual(blame.ago(150), "2 minutes ago")
        self.assertEqual(blame.ago(3 * 3600), "3 hours ago")
        self.assertEqual(blame.ago(86400), "1 day ago")
        self.assertEqual(blame.ago(10 * 86400), "1 week ago")
        self.assertEqual(blame.ago(70 * 86400), "2 months ago")
        self.assertEqual(blame.ago(800 * 86400), "2 years ago")
        self.assertEqual(blame.ago(-5), "just now", "a clock that is behind")

    def test_a_large_file_parses_fast(self):
        out = []
        for n in range(5000):
            sha = "%040x" % (n % 1000 + 1)
            out.append(f"{sha} {n + 1} {n + 1} 1\n" if n >= 1000 else
                       f"{sha} {n + 1} {n + 1} 1\nauthor A{n}\nauthor-mail <a@example.com>\nauthor-time {1600000000 + n}\n"
                       f"author-tz +0000\ncommitter A{n}\ncommitter-time 1\ncommitter-tz +0000\nsummary Change {n}\n"
                       f"previous {sha} f\nfilename f\n")
            out.append("\ttext of the line\n")
        text = "".join(out)
        start = time.perf_counter()
        b = blame.parse(text)
        took = (time.perf_counter() - start) * 1000
        self.assertEqual((len(b.lines), len(b.commits)), (5000, 1000))
        self.assertLess(took, 100, f"{took:.1f} ms")


@unittest.skipUnless(GIT, "needs git")
class GitTest(Base):
    def repo(self):
        repo = os.path.join(self.dir, "repo")
        os.makedirs(repo)
        git(repo, "init", "-q")
        git(repo, "config", "user.name", "Jane Doe")
        return repo

    def commit(self, repo, name, email, message, when):
        env = {"GIT_AUTHOR_NAME": name, "GIT_AUTHOR_EMAIL": email, "GIT_AUTHOR_DATE": when,
               "GIT_COMMITTER_NAME": name, "GIT_COMMITTER_EMAIL": email, "GIT_COMMITTER_DATE": when}
        with mock.patch.dict(os.environ, env):
            git(repo, "add", "-A")
            git(repo, "commit", "-q", "-m", message)

    def test_a_real_file(self):
        repo = self.repo()
        path = write(os.path.join(repo, "a.py"), "one\ntwo\nthree\n")
        self.commit(repo, "Jane Doe", "jane@example.com", "First lines", "2020-01-01T00:00:00+0000")
        write(path, "one\nTWO\nthree\n")
        self.commit(repo, "Sam Roe", "sam@example.com", "Shout the second line", "2021-06-01T00:00:00+0000")
        write(path, "one\nTWO\nthree\nfour\n")
        found, why = blame.run(path)
        self.assertEqual(why, "")
        self.assertEqual([found.at(n)[1] for n in (1, 2, 3, 4)], ["Jane Doe", "Sam Roe", "Jane Doe", "Not Committed Yet"])
        self.assertEqual(found.at(2)[3], "Shout the second line")
        self.assertEqual(found.text(4), "Not committed yet")
        self.assertIn("years ago", found.text(1))

    def test_not_in_git_and_not_tracked(self):
        path = write(os.path.join(self.dir, "a.py"), "a\n")
        with mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": self.dir}):
            self.assertEqual(blame.run(path), (None, "not in git"))
        repo = self.repo()
        new = write(os.path.join(repo, "new.py"), "a\n")
        self.assertEqual(blame.run(new), (None, "not tracked"))

    def test_the_text_of_a_commit(self):
        repo = self.repo()
        path = write(os.path.join(repo, "a.py"), "one\n")
        self.commit(repo, "Jane Doe", "jane@example.com", "First lines", "2020-01-01T00:00:00+0000")
        found, _ = blame.run(path)
        text = blame.commit_text(path, found.at(1)[0])
        self.assertIn("First lines", text)
        self.assertIn("+one", text, "the diff of the commit for this file")
        write(path, "one\ntwo\n")
        self.assertIn("+two", blame.commit_text(path, ZERO), "the changes that no commit holds")
        self.assertEqual(blame.commit_text(path, "f" * 40), "")


def release(v):
    """Close the pipe and the fake terminal of a viewer, so that the tests do not run out of file descriptors."""
    v.close()
    try:
        os.close(v.fd_out)
    except OSError:
        pass


def make(test, text, name="a.py", rows=14, cols=80):
    path = write(os.path.join(test.dir, name), text)
    v = viewer.Viewer(path, test.home, look="tokyo-night")
    test_viewer.screen(v, rows, cols)
    test.addCleanup(release, v)
    v.sent = []
    v.send = v.sent.append
    return v


def with_blame(v, text=SAMPLE):
    v.blame = blame.parse(text)
    v.blame_on = True
    v.blame_shown = 0


class ViewerTest(Base):
    def again(self, v):
        other = viewer.Viewer(v.path, self.home)
        self.addCleanup(other.close)
        return other

    def frame(self, v):
        v.sent.clear()
        v.draw()
        return "".join(v.sent)

    def test_the_blame_is_after_the_chosen_line_only(self):
        v = make(self, "one\ntwo\nthree\nfour\n")
        with_blame(v)
        v.choose(2)
        with mock.patch("hopen.blame.time.time", return_value=NOW):
            out = self.frame(v)
        self.assertEqual(out.count("Jane Doe, 3 days ago"), 1, "one line shows it")
        self.assertIn("· Fix the timeout", out)
        v.choose(4)
        with mock.patch("hopen.blame.time.time", return_value=NOW):
            out = self.frame(v)
        self.assertNotIn("Jane Doe", out, "the blame follows the chosen line")
        self.assertIn("Not committed yet", out)

    def test_it_is_off_by_default_and_gb_turns_it_on_and_keeps_the_choice(self):
        v = make(self, "one\ntwo\n")
        v.blame = blame.parse(SAMPLE)
        v.choose(1)
        self.assertNotIn("Jane Doe", self.frame(v))
        with mock.patch.object(v, "start_blame") as start:
            v.handle("g")
            v.handle("b")
            start.assert_not_called()  # The blame is there already.
        self.assertTrue(v.blame_on)
        self.assertEqual(v.top, 0)
        self.assertIn("Jane Doe", self.frame(v))
        self.assertTrue(self.again(v).blame_on, "a new viewer keeps the choice")
        v.handle("g")
        v.handle("b")
        self.assertFalse(v.blame_on)
        self.assertNotIn("Jane Doe", self.frame(v))
        self.assertFalse(self.again(v).blame_on)

    def test_gb_puts_the_place_back_after_g(self):
        v = make(self, "".join(f"line {n}\n" for n in range(1, 101)))
        v.top = 40
        v.handle("g")
        v.handle("b")
        self.assertEqual(v.top, 40, "g moved to the top, and gb put the place back")

    def test_the_blame_follows_a_click(self):
        v = make(self, "one\ntwo\nthree\nfour\n")
        with_blame(v)
        v.choose(1)
        self.frame(v)
        v.handle(("click", 1 + v.head + 2, 12))  # The third row of text.
        with mock.patch("hopen.blame.time.time", return_value=NOW):
            out = self.frame(v)
        self.assertEqual(v.line, 3)
        self.assertIn("Sam Roe", out)
        self.assertNotIn("Jane Doe", out)

    def test_with_no_chosen_line_it_shows_a_line_below_the_top(self):
        v = make(self, "".join(f"line {n}\n" for n in range(1, 41)))
        with_blame(v, "".join(f"{A} {n} {n} 1\nauthor Jane Doe\nauthor-time 1700000000\nsummary S\n\tx\n"
                              for n in range(1, 41)))
        out = self.frame(v)
        self.assertEqual(out.count("Jane Doe"), 1)
        self.assertEqual(v.blame_shown, v.top + 1 + viewer.MARGIN)

    def test_a_long_line_and_a_narrow_window_keep_the_text(self):
        v = make(self, "x" * 200 + "\nshort\n", cols=40)
        with_blame(v)
        v.choose(1)
        self.assertNotIn("Jane", self.frame(v), "no room after a cut line")
        v.choose(2)
        out = self.frame(v)
        self.assertIn("Jane Doe, 3 years ago", out)
        self.assertLessEqual(len(cells.CODES.sub("", out.split("\033[2;1H")[1].split("\033[3;1H")[0].replace("\033[2K", ""))), 40,
                             "the text is cut to the window")
        v = make(self, "short\n", cols=18)
        with_blame(v)
        v.choose(1)
        self.assertNotIn("Jane", self.frame(v), "no part that is too short to read")
        v = make(self, "one\n", cols=70)
        with_blame(v)
        v.choose(1)
        out = self.frame(v)
        self.assertIn("Jane Doe, ", out)
        self.assertLess(len(cells.CODES.sub("", out.split("\033[1;1H")[1].split("\033[2;1H")[0])), 80)

    def test_the_diff_colors_stay(self):
        v = make(self, "one\ntwo\nthree\nfour\n", cols=100)
        v.marks = {2: "add"}
        v.bgs = v.diff_codes(v.look)
        with_blame(v)
        v.choose(2)
        with mock.patch("hopen.blame.time.time", return_value=NOW):
            out = self.frame(v)
        row = out.split("\033[2;1H")[1].split("\033[3;1H")[0]
        self.assertIn(v.bgs["add"], row)
        self.assertIn("Jane Doe", row, "the blame is in the background of the added line")
        visible = cells.CODES.sub("", row.replace("\033[2K", ""))
        self.assertEqual(len(visible), 1 + v.number_width + 1 + v.text_width, "the row is full: the blame is in the padding")

    def test_a_closed_fold_and_the_selection_stay(self):
        v = make(self, "def f():\n    return 1\n\ndef g():\n    return 2\n")
        v.need_scan()
        v.closed = {0}
        v.refold()
        with_blame(v)
        v.choose(1)
        self.assertNotIn("Jane Doe", self.frame(v), "a closed fold shows no blame on its line")
        v.closed = set()
        v.refold()
        v.rows_cache = {}
        v.blame_shown = 0
        self.assertIn("Jane Doe", self.frame(v))

    def test_an_untracked_file_has_no_commit(self):
        v = make(self, "one\n")
        v.untracked = True
        v.blame_on = True
        v.choose(1)
        self.assertIn("Not committed yet", self.frame(v))

    def test_a_file_that_git_does_not_answer_for_shows_nothing_and_says_why(self):
        v = make(self, "one\n")
        v.git_result = (None, "")
        v.apply_marks()
        v.handle("g")
        v.handle("b")
        self.assertIn("Not in a git repository", v.message)
        self.assertNotIn("Jane", self.frame(v))

    def test_a_change_on_disk_drops_the_answer_and_asks_again(self):
        v = make(self, "one\ntwo\n")
        with_blame(v)
        with mock.patch.object(v, "start_blame") as start:
            write(v.path, "zero\none\ntwo\n")
            os.utime(v.path, ns=(1, 2))
            v.reload()
            start.assert_called_once()
        self.assertIsNone(v.blame, "the old lines do not match the new ones")

    def test_an_answer_for_an_old_file_is_not_used(self):
        v = make(self, "one\n")
        v.blame_on = True
        v.blame_result = (blame.parse(SAMPLE), "", ("old",))
        with mock.patch.object(v, "start_blame") as start:
            v.apply_blame()
            start.assert_called_once()
        self.assertIsNone(v.blame)
        v.blame_result = (blame.parse(SAMPLE), "", v.seen)
        v.apply_blame()
        self.assertIsNotNone(v.blame)

    def test_the_first_idle_moment_runs_git_and_a_commit_runs_it_again(self):
        v = make(self, "one\n")
        v.blame_on = True
        v.checked = 0.0
        with mock.patch.object(v, "start_blame") as start:
            v.idle()
            start.assert_called_once()
        v.blame_why = "not in git"
        v.checked = 0.0
        with mock.patch.object(v, "start_blame") as start:
            v.idle()
            start.assert_not_called()

    def test_a_thread_runs_git_after_the_first_frame_only(self):
        v = make(self, "one\n")
        self.assertFalse(v.blame_busy)
        self.assertIsNone(v.blame)
        with mock.patch("hopen.blame.run", return_value=(blame.parse(SAMPLE), "")):
            v.start_blame()
            for _ in range(100):
                if not v.blame_busy:
                    break
                time.sleep(0.01)
        self.assertTrue(v.blame_result[0].at(1))
        self.assertEqual(v.event("blame"), True)
        self.assertIsNotNone(v.blame)

    def test_gb_shows_the_commit(self):
        v = make(self, "one\ntwo\n")
        with_blame(v)
        v.choose(1)
        shown = []
        with mock.patch("hopen.blame.commit_text", return_value="commit text\n+one"), \
                mock.patch.object(v, "nest", side_effect=lambda view: shown.append((view.name, view.lines))):
            v.handle("g")
            v.handle("B")
        self.assertEqual(shown, [("commit aaaaaaa", ["commit text", "+one"])])
        self.assertFalse([f for f in os.listdir(v.state_dir) if f.startswith("commit-")], "no file is left")
        v.blame, v.blame_on = None, False
        v.handle("g")
        v.handle("B")
        self.assertIn("gb", v.message)

    def test_the_help_the_palette_and_the_keys(self):
        v = make(self, "one\n")
        self.assertIn("gb gB", [k for k, _ in viewer.HELP])
        from hopen.palette import files
        self.assertEqual(files.VIEWER_KEYS["view-blame"][0], "gb")
        self.assertEqual(files.VIEWER_KEYS["view-blame-commit"][0], "gB")
        self.assertIn("view-blame", files.ACTIONS)
        self.assertIs(palette, palette)
        test_viewer.screen(v, 40, 120)
        v.helping = True
        self.assertIn("gb gB", " ".join(cells.CODES.sub("", v.help_over()).split()))


if __name__ == "__main__":
    unittest.main()
