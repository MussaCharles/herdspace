"""hopen --view FOLDER: the list, the git marks and the ignored entries, the
keys, the speed, and a run in a pseudo terminal that opens a file and comes
back to the list."""
import os
import pty
import re
import select
import shutil
import signal
import struct
import subprocess
import tempfile
import time
import unittest
from unittest import mock

import helpers
from hopen import folder

PLAIN = re.compile(r"\033\[[0-9;?]*[A-Za-z]")
GIT = shutil.which("git")


def touch(path, text=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def git(where, *args):
    subprocess.run(["git", "-C", where, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                    "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)


def screen(v, rows=12, cols=60):
    """A list with a fake terminal of ROWS x COLS, and no output."""
    v.fd_out = os.open(os.devnull, os.O_WRONLY)
    v.rows, v.cols, v.height = rows, cols, rows - 1
    return v


def git_now(v):
    """Run git for the list now, as the thread does after the first frame."""
    v.git_result = (v.path, folder.git_status(v.path))
    v.apply_git()
    return v


class Base(unittest.TestCase):
    def setUp(self):
        # The rows of these tests have no icons, whatever the terminal is.
        env = mock.patch.dict(os.environ, {"HOPEN_ICONS": "off"})
        env.start()
        self.addCleanup(env.stop)
        self.dir = tempfile.mkdtemp()
        self.home = os.path.join(self.dir, "home")
        os.makedirs(self.home)
        self.work = os.path.join(self.dir, "work")
        os.makedirs(self.work)
        self.addCleanup(shutil.rmtree, self.dir, True)


class ListTest(Base):
    def test_one_level_with_the_folders_first_and_no_git_folder(self):
        for name in ("b.txt", "A.txt", "sub/deep/c.txt", ".hidden", ".git/config"):
            touch(os.path.join(self.work, name))
        names = [e.shown for e in folder.read_folder(self.work)]
        self.assertEqual(names, ["sub/", ".hidden", "A.txt", "b.txt"])

    def test_a_name_with_a_control_character_cannot_send_terminal_codes(self):
        touch(os.path.join(self.work, "a\033[31mb"))
        self.assertEqual(folder.read_folder(self.work)[0].shown, "a?[31mb")

    def test_sizes_only_for_the_rows_that_show(self):
        touch(os.path.join(self.work, "a.txt"), "x" * 2048)
        v = screen(folder.FolderView(self.work, self.home))
        self.assertIsNone(v.entries[0].size)
        v.draw()
        self.assertEqual(v.entries[0].size, "2.0K")
        self.assertEqual(folder.human_size(12), "12B")

    def test_with_no_terminal_it_prints_the_list(self):
        touch(os.path.join(self.work, "a.txt"))
        touch(os.path.join(self.work, "sub", "b.txt"))
        out = helpers.launch("--view", self.work, home=self.home)
        self.assertEqual((out.returncode, out.stdout), (0, "sub/\na.txt\n"), out.stderr)

    def test_the_help_box(self):
        for key in ("f1", "?"):
            v = screen(folder.FolderView(self.work, self.home), 24)
            v.handle(key)
            self.assertTrue(v.helping)
            self.assertIn("this help", PLAIN.sub("", v.help_over()))
            v.handle("j")
            self.assertFalse(v.helping)

    def test_an_empty_folder(self):
        v = screen(folder.FolderView(self.work, self.home))
        v.draw()
        self.assertIsNone(v.chosen())
        self.assertTrue(v.handle("\r"))
        self.assertTrue(v.handle("j"))


class StatusTest(unittest.TestCase):
    def test_parse_status(self):
        out = "\0".join([" M a.py", "?? new.txt", "A  added.go", " D gone.c", " M sub/x.py", "?? fresh/",
                         "!! node_modules/", "!! sub/cache.log", "R  to.py", "from.py", ""])
        marks, ignored = folder.parse_status(out, "")
        self.assertEqual(marks, {"a.py": "chg", "new.txt": "add", "added.go": "add", "gone.c": "del",
                                 "sub": "chg", "fresh": "add", "to.py": "chg"})
        self.assertEqual(ignored, {"node_modules"}, "an ignored file inside a folder leaves the folder")

    def test_the_prefix_of_a_folder_in_the_repository(self):
        out = "\0".join([" M lib/a.py", " M other/b.py", "!! lib/build/", ""])
        self.assertEqual(folder.parse_status(out, "lib/"), ({"a.py": "chg"}, {"build"}))


@unittest.skipUnless(GIT, "git is missing")
class GitTest(Base):
    def repo(self):
        touch(os.path.join(self.work, ".gitignore"), "*.log\nbuild/\n")
        touch(os.path.join(self.work, "a.py"), "x = 1\n")
        touch(os.path.join(self.work, "lib", "b.py"), "y = 2\n")
        git(self.work, "init", "-q")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "first")
        touch(os.path.join(self.work, "a.py"), "x = 2\n")
        touch(os.path.join(self.work, "lib", "c.py"), "new\n")
        touch(os.path.join(self.work, "run.log"), "log\n")
        touch(os.path.join(self.work, "build", "out.o"), "o\n")

    def test_marks_and_ignored_entries(self):
        self.repo()
        v = git_now(screen(folder.FolderView(self.work, self.home)))
        self.assertTrue(v.in_repo)
        self.assertEqual(v.marks, {"a.py": "chg", "lib": "chg"})
        self.assertEqual([e.shown for e in v.entries], ["lib/", ".gitignore", "a.py"], "the ignored entries hide")
        self.assertIn("2 changed   2 ignored", PLAIN.sub("", v.status()))
        v.handle("i")
        self.assertIn("run.log", [e.name for e in v.entries], "i shows the ignored entries")

    def test_a_folder_inside_the_repository(self):
        self.repo()
        v = git_now(screen(folder.FolderView(os.path.join(self.work, "lib"), self.home)))
        self.assertEqual(v.marks, {"c.py": "add"})

    def test_outside_a_repository(self):
        touch(os.path.join(self.work, "a.txt"))
        v = git_now(screen(folder.FolderView(self.work, self.home)))
        self.assertFalse(v.in_repo)
        self.assertEqual(v.marks, {})

    def test_the_marks_come_after_the_first_frame(self):
        self.repo()
        v = screen(folder.FolderView(self.work, self.home))
        self.assertEqual(v.marks, {}, "the list does not wait for git")
        self.assertIn("run.log", [e.name for e in v.entries])


class KeysTest(Base):
    def setUp(self):
        super().setUp()
        for name in ("sub/inner.txt", "sub/deeper/x.txt", "a.txt", "b.txt", "c.md"):
            touch(os.path.join(self.work, name))

    def test_into_a_folder_and_back_to_the_same_entry(self):
        v = screen(folder.FolderView(self.work, self.home))
        self.assertEqual(v.chosen().name, "sub")
        v.handle("\r")
        self.assertEqual(v.path, os.path.join(self.work, "sub"))
        self.assertEqual([e.shown for e in v.entries], ["deeper/", "inner.txt"])
        v.handle("j")
        v.handle("h")
        self.assertEqual((v.path, v.chosen().name), (self.work, "sub"), "up a folder chooses the folder")
        v.handle("l")
        self.assertEqual(v.chosen().name, "inner.txt", "the place in a folder is kept")
        v.handle("\x7f")
        self.assertEqual(v.path, self.work)

    def test_moves_search_and_the_mouse(self):
        v = screen(folder.FolderView(self.work, self.home))
        v.handle("G")
        self.assertEqual(v.chosen().name, "c.md")
        v.handle("g")
        self.assertEqual(v.chosen().name, "sub")
        with mock.patch.object(v, "ask", return_value="B."):
            v.handle("/")
        self.assertEqual(v.chosen().name, "b.txt", "the search ignores case")
        v.handle("n")
        self.assertEqual(v.chosen().name, "b.txt", "one match: n stays")
        with mock.patch.object(v, "view_file") as shown:
            v.mouse(("click", 2, 1))
        self.assertEqual(v.chosen().name, "a.txt")
        shown.assert_called_once_with(os.path.join(self.work, "a.txt"))
        with mock.patch.object(v, "open_folder") as went:
            v.mouse(("click", 1, 1))
        went.assert_called_once_with(os.path.join(self.work, "sub"))
        with mock.patch.object(v, "view_file") as shown:
            v.mouse(("click", 15, 1))
        shown.assert_not_called()
        self.assertFalse(v.handle("q"))

    def test_enter_on_a_file_shows_it_in_the_viewer(self):
        v = screen(folder.FolderView(self.work, self.home))
        v.saved = None
        v.handle("j")
        with mock.patch("hopen.viewer.Viewer.run_inside") as ran:
            v.handle("\r")
        ran.assert_called_once()
        self.assertEqual(v.chosen().name, "a.txt", "the list keeps its place")

    def test_the_top_folder(self):
        v = screen(folder.FolderView("/", self.home))
        v.handle("h")
        self.assertEqual(v.message, "This is the top folder.")

    def test_the_viewer_goes_back_to_the_list(self):
        from hopen import viewer
        v = viewer.Viewer(os.path.join(self.work, "a.txt"), self.home)
        v.from_list = True
        self.assertFalse(v.handle("\x7f"), "Backspace with no earlier place goes back to the list")
        v.from_list = False
        self.assertTrue(v.handle("\x7f"))

    def test_a_folder_change_shows_on_the_next_check(self):
        v = screen(folder.FolderView(self.work, self.home))
        time.sleep(0.01)
        touch(os.path.join(self.work, "z.txt"))
        os.utime(self.work, ns=(time.time_ns() + 10**9, time.time_ns() + 10**9))
        self.assertTrue(v.check())
        self.assertIn("z.txt", [e.name for e in v.entries])


class SpeedTest(Base):
    """The first frame of a folder of 5,000 entries. The limit is the goal of
    issue 446: tools/bench-viewer.py prints the numbers."""

    def setUp(self):
        super().setUp()
        for n in range(2500):
            open(os.path.join(self.work, f"file_{n}.txt"), "w").close()
            os.mkdir(os.path.join(self.work, f"folder_{n}"))

    def best(self, fn, runs=5):
        times = []
        for _ in range(runs):
            start = time.perf_counter()
            fn()
            times.append(time.perf_counter() - start)
        return min(times) * 1000

    def test_the_first_frame_is_under_30_ms(self):
        took = self.best(lambda: screen(folder.FolderView(self.work, self.home), 50, 120).draw())
        self.assertLess(took, 30, f"{took:.1f} ms")

    def test_a_move_frame_is_under_1_ms(self):
        v = screen(folder.FolderView(self.work, self.home), 50, 120)
        v.draw()
        start = time.perf_counter()
        for _ in range(500):
            v.handle("j")
            v.draw()
        took = (time.perf_counter() - start) * 1000 / 500
        self.assertLess(took, 1, f"{took:.3f} ms for each frame")


class WiringTest(Base):
    def test_the_palette_action_views_this_folder(self):
        from hopen.palette import files as palette_files
        ctx = mock.Mock(dir=self.work, home=self.home, self_path="/b/hopen")
        with mock.patch.object(palette_files, "open_place", return_value=0) as opened:
            self.assertEqual(palette_files.ACTIONS["view-folder"](ctx, "view-folder"), 0)
        self.assertEqual(opened.call_args.args[1:], ("view-folder", "work", self.work, f"/b/hopen --view {self.work}"))
        self.assertTrue(opened.call_args.kwargs["popup"])

    def test_the_folder_list_loads_only_the_modules_of_the_viewer(self):
        import sys
        out = subprocess.run([sys.executable, "-I", "-B", "-X", "importtime", str(helpers.MAIN), "hopen", "dev",
                              str(helpers.BIN), "--view", self.work], capture_output=True, text=True,
                             stdin=subprocess.DEVNULL)
        self.assertEqual(out.returncode, 0, out.stderr)
        loaded = {line.split("|")[-1].strip() for line in out.stderr.splitlines() if "|" in line}
        for heavy in ("hopen.markdown", "hopen.reader", "hopen.images", "hopen.palette", "hopen.main", "hopen.cli"):
            self.assertNotIn(heavy, loaded)


class PseudoTerminalTest(Base):
    def test_open_a_file_and_come_back(self):
        touch(os.path.join(self.work, "a.py"), "".join(f"value_{n} = {n}\n" for n in range(1, 101)))
        touch(os.path.join(self.work, "sub", "b.txt"))
        pid, fd = pty.fork()
        if pid == 0:
            os.environ["HOME"] = self.home
            for key in [k for k in os.environ if k.startswith("HERDR_")]:
                del os.environ[key]
            os.execv(str(helpers.BIN), [str(helpers.BIN), "--view", self.work])
        import fcntl
        import termios
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 20, 80, 0, 0))
        # j chooses a.py, Enter shows it, G goes to its end, q goes back to the
        # list, and q quits.
        out, steps, start, frames = b"", [b"j", b"\r", b"G", b"q", b"q"], time.time(), 0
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
                elif steps and out.count(b"\033[?2026l") > frames:
                    frames = out.count(b"\033[?2026l")
                    os.write(fd, steps.pop(0))
                if not steps and os.waitpid(pid, os.WNOHANG)[0]:
                    pid = 0
                    break
        finally:
            if pid:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
            os.close(fd)
        text = PLAIN.sub("", out.decode(errors="replace"))
        self.assertEqual(pid, 0, "q in the list quits")
        self.assertIn("sub/", text)
        self.assertIn("value_100", text, "the file shows in the viewer")
        self.assertGreater(text.rfind("2/2"), text.find("value_100"), "q in the viewer goes back to the list")


if __name__ == "__main__":
    unittest.main()
