"""Copy to the clipboard (issue 505): the OSC 52 escape, the clipboard command,
and the keys of the viewer and the tree."""
import base64
import os
import re
import shutil
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  Puts lib on the path.
from hopen import clipboard, tree, viewer

PLAIN = re.compile(r"\033\[[0-9;?<]*[a-zA-Z]|\033\][^\a]*\a")


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


class Base(unittest.TestCase):
    def setUp(self):
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        for name in [n for n in os.environ if n.startswith("HERDR_") or n.startswith("SSH_")]:
            del os.environ[name]
        os.environ["HOPEN_ICONS"] = "off"
        self.dir = tempfile.mkdtemp()
        self.home = os.path.join(self.dir, "home")
        os.makedirs(self.home)
        self.bin = os.path.join(self.dir, "bin")
        os.makedirs(self.bin)
        self.out = os.path.join(self.dir, "clip.txt")
        # The only commands are the stubs of a test: the real pbcopy never runs, so the
        # clipboard of the person who runs the tests stays as it is.
        os.symlink("/bin/cat", os.path.join(self.bin, "cat"))
        os.environ["PATH"] = self.bin
        self.addCleanup(shutil.rmtree, self.dir, True)

    def tool(self, name):
        """A stub clipboard command that writes what it gets to a file."""
        path = write(os.path.join(self.bin, name), f'#!/bin/sh\ncat > "{self.out}"\n')
        os.chmod(path, 0o755)
        os.environ["PATH"] = self.bin


class ClipboardTest(Base):
    def test_the_escape_carries_the_text_in_base64(self):
        sent = []
        os.environ["SSH_CONNECTION"] = "1 2 3 4"
        self.assertEqual(clipboard.copy("héllo\nworld", sent.append), "terminal")
        self.assertEqual(sent, ["\033]52;c;" + base64.b64encode("héllo\nworld".encode()).decode() + "\a"])

    def test_over_ssh_no_command_runs(self):
        self.tool("pbcopy")
        os.environ["SSH_TTY"] = "/dev/pts/1"
        clipboard.copy("x", lambda text: None)
        self.assertFalse(os.path.exists(self.out), "the clipboard of the server is not the one you see")

    def test_a_local_session_also_runs_the_clipboard_command(self):
        self.tool("pbcopy")
        sent = []
        self.assertEqual(clipboard.copy("a path", sent.append), "pbcopy")
        with open(self.out) as f:
            self.assertEqual(f.read(), "a path")
        self.assertEqual(len(sent), 1, "the escape goes out too, for a terminal that has the clipboard")

    def test_wl_copy_and_xclip_need_their_display(self):
        self.tool("wl-copy")
        self.assertEqual(clipboard.native("x"), "", "no WAYLAND_DISPLAY")
        os.environ["WAYLAND_DISPLAY"] = "wayland-0"
        self.assertEqual(clipboard.native("x"), "wl-copy")
        os.unlink(os.path.join(self.bin, "wl-copy"))
        self.tool("xclip")
        self.assertEqual(clipboard.native("x"), "")
        os.environ["DISPLAY"] = ":0"
        self.assertEqual(clipboard.native("x"), "xclip")

    def test_a_text_that_is_too_long_for_the_escape(self):
        big = "x" * (clipboard.OSC_LIMIT + 1)
        self.assertEqual(clipboard.osc52(big), "")
        os.environ["SSH_CONNECTION"] = "1 2 3 4"
        self.assertEqual(clipboard.copy(big, lambda text: self.fail("sent")), "")
        self.tool("pbcopy")
        del os.environ["SSH_CONNECTION"]
        self.assertEqual(clipboard.copy(big, lambda text: None), "pbcopy", "the command has no limit")

    def test_a_failing_command_falls_back_to_the_escape(self):
        path = write(os.path.join(self.bin, "pbcopy"), "#!/bin/sh\nexit 1\n")
        os.chmod(path, 0o755)
        os.environ["PATH"] = self.bin
        self.assertEqual(clipboard.copy("x", lambda text: None), "terminal")


class ViewerTest(Base):
    def viewer(self, text="one\ntwo\nthree\nfour\nfive\n", name="a.py"):
        path = write(os.path.join(self.dir, name), text)
        v = viewer.Viewer(path, self.home)
        v.fd_out = os.open(os.devnull, os.O_WRONLY)
        v.rows, v.cols, v.height = 12, 60, 11
        v.text_width = 50
        os.environ["SSH_CONNECTION"] = "1 2 3 4"  # Only the escape: no command of this computer runs.
        self.sent = []
        v.write = self.sent.append
        return v

    def copied(self):
        escape = [s for s in self.sent if s.startswith("\033]52")][-1]
        return base64.b64decode(escape[len("\033]52;c;"):-1]).decode()

    def test_yp_and_yP_copy_the_path(self):
        v = self.viewer()
        v.handle("y")
        v.handle("p")
        self.assertEqual(self.copied(), os.path.abspath(v.path))
        self.assertIn("Copied the path", v.message)
        old = os.getcwd()
        os.chdir(self.dir)
        self.addCleanup(os.chdir, old)
        v.handle("y")
        v.handle("P")
        self.assertEqual(self.copied(), "a.py")

    def test_a_file_outside_the_folder_keeps_its_absolute_path(self):
        v = self.viewer()
        old = os.getcwd()
        os.chdir(self.home)
        self.addCleanup(os.chdir, old)
        v.handle("y")
        v.handle("P")
        self.assertEqual(self.copied(), os.path.abspath(v.path))

    def test_yl_copies_path_and_line(self):
        v = self.viewer()
        v.choose(3)
        v.handle("y")
        v.handle("l")
        self.assertEqual(self.copied(), f"{os.path.abspath(v.path)}:3")
        v.handle("y")
        v.handle("L")
        self.assertTrue(self.copied().endswith(":3"))

    def test_with_no_chosen_line_the_line_on_screen_is_used(self):
        v = self.viewer("".join(f"{n}\n" for n in range(1, 101)))
        v.top = 40
        v.handle("y")
        v.handle("l")
        self.assertEqual(self.copied(), f"{os.path.abspath(v.path)}:{40 + 1 + viewer.MARGIN}")

    def test_yy_copies_the_line(self):
        v = self.viewer()
        v.choose(2)
        v.handle("y")
        v.handle("y")
        self.assertEqual(self.copied(), "two")

    def test_v_selects_lines_and_y_copies_them(self):
        v = self.viewer()
        v.choose(2)
        v.handle("v")
        v.handle("j")
        v.handle("j")
        self.assertEqual((v.select, v.line), (2, 4))
        self.assertIn("Selected 3 lines", v.message)
        self.assertIn("\033[7m", v.row(2), "the selected lines show in the gutter")
        self.assertNotIn("\033[7m", v.row(0))
        v.handle("y")
        self.assertEqual(self.copied(), "two\nthree\nfour")
        self.assertEqual(v.select, 0)
        self.assertIn("lines 2-4", v.message)

    def test_a_selection_upward_and_the_reference(self):
        v = self.viewer()
        v.choose(4)
        v.handle("v")
        v.handle("k")
        v.handle("k")
        v.handle("l")
        self.assertEqual(self.copied(), f"{os.path.abspath(v.path)}:2-4")
        self.assertEqual(v.select, 0)

    def test_esc_ends_a_selection_and_the_end_stays_inside_the_file(self):
        v = self.viewer()
        v.choose(1)
        v.handle("v")
        v.handle("G")
        self.assertEqual(v.line, 5)
        v.handle("j")
        self.assertEqual(v.line, 5)
        v.handle("esc")
        self.assertEqual(v.select, 0)

    def test_a_selection_scrolls_the_end_into_view(self):
        v = self.viewer("".join(f"{n}\n" for n in range(1, 101)))
        v.choose(5)
        v.handle("v")
        for _ in range(30):
            v.handle("j")
        self.assertLessEqual(v.line, v.top + v.height)
        self.assertGreater(v.line, v.top)

    def test_another_key_after_y_shows_what_to_press(self):
        v = self.viewer()
        v.handle("y")
        v.handle("x")
        self.assertIn("Copy:", v.message)
        self.assertEqual(self.sent, [])


class TreeTest(Base):
    def test_yp_copies_the_path_of_the_row(self):
        work = os.path.join(self.dir, "work")
        os.makedirs(os.path.join(work, "sub"))
        write(os.path.join(work, "sub", "a.txt"), "x\n")
        os.environ["SSH_CONNECTION"] = "1 2 3 4"
        t = tree.Tree(work, self.home)
        t.fd_out = os.open(os.devnull, os.O_WRONLY)
        t.rows, t.cols, t.height = 12, 60, 11
        sent = []
        t.write = sent.append
        t.handle("\r")
        t.handle("j")
        self.assertEqual(t.chosen().rel, "sub/a.txt")
        t.handle("y")
        t.handle("p")
        self.assertEqual(base64.b64decode(sent[-1][len("\033]52;c;"):-1]).decode(), os.path.join(work, "sub", "a.txt"))
        t.handle("y")
        t.handle("P")
        self.assertEqual(base64.b64decode(sent[-1][len("\033]52;c;"):-1]).decode(), "sub/a.txt")
        self.assertIn("Copied the path sub/a.txt", t.message)


if __name__ == "__main__":
    unittest.main()
