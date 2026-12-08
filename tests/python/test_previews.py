"""The preview viewer of a tab (issue 502): the registry and the mailbox of
previews.py, the viewer that takes a new file, and the tree that reuses it."""
import os
import pty
import re
import select
import shutil
import signal
import struct
import tempfile
import time
import unittest
from unittest import mock

import helpers  # noqa: F401  Puts lib on the path.
from hopen import editor, panes, previews, tree, viewer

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
        for name in [n for n in os.environ if n.startswith("HERDR_")]:
            del os.environ[name]
        os.environ["HOPEN_ICONS"] = "off"
        self.dir = tempfile.mkdtemp()
        self.home = os.path.join(self.dir, "home")
        os.makedirs(self.home)
        os.environ["XDG_STATE_HOME"] = os.path.join(self.dir, "state")
        self.addCleanup(shutil.rmtree, self.dir, True)


class RegistryTest(Base):
    def test_a_viewer_registers_and_the_tab_finds_it(self):
        path = previews.register(self.home, "/s/herdr.sock", "w1:t1", "w1:p4")
        self.assertEqual(previews.find(self.home, "/s/herdr.sock", "w1:t1"), (os.getpid(), "w1:p4"))
        self.assertIsNone(previews.find(self.home, "/s/herdr.sock", "w1:t2"), "another tab")
        self.assertIsNone(previews.find(self.home, "/s/other.sock", "w1:t1"), "another Herdr session")
        previews.unregister(path)
        self.assertIsNone(previews.find(self.home, "/s/herdr.sock", "w1:t1"))

    def test_the_file_of_a_process_that_is_gone_is_removed(self):
        where = previews.folder(self.home)
        os.makedirs(where)
        stale = write(os.path.join(where, "99999999.json"), '{"socket": "s", "tab": "t", "pane": "p"}')
        self.assertIsNone(previews.find(self.home, "s", "t"))
        self.assertFalse(os.path.exists(stale))

    def test_a_broken_file_is_skipped(self):
        where = previews.folder(self.home)
        os.makedirs(where)
        write(os.path.join(where, f"{os.getpid()}.json"), "junk")
        self.assertIsNone(previews.find(self.home, "s", "t"))

    def test_the_mailbox_gives_the_path_once(self):
        old = signal.signal(signal.SIGUSR1, lambda *_: None)
        self.addCleanup(signal.signal, signal.SIGUSR1, old)
        os.makedirs(previews.folder(self.home))
        self.assertEqual(previews.take(self.home), "")
        self.assertTrue(previews.send(self.home, os.getpid(), "/p/a b.py"))
        self.assertEqual(previews.take(self.home), "/p/a b.py")
        self.assertEqual(previews.take(self.home), "")


class ViewerTest(Base):
    def viewer(self, name, text, **options):
        v = viewer.Viewer(write(os.path.join(self.dir, name), text), self.home, **options)
        v.fd_out = os.open(os.devnull, os.O_WRONLY)
        v.saved = ["saved"]
        return v

    def test_a_new_file_makes_the_next_viewer_with_the_same_pipe(self):
        v = self.viewer("a.py", "a = 1\n", preview=True)
        other = write(os.path.join(self.dir, "b.py"), "b = 2\n")
        os.makedirs(previews.folder(self.home))
        write(os.path.join(previews.folder(self.home), f"{os.getpid()}.open"), other)
        self.assertFalse(v.event("open"), "the loop of this viewer ends")
        n = v.next_viewer
        self.assertEqual((n.path, n.preview, n.saved), (other, True, ["saved"]))
        self.assertEqual((n.wake_r, n.wake_w), (v.wake_r, v.wake_w), "one pipe, so no descriptor leaks")

    def test_a_file_that_is_gone_leaves_the_viewer_as_it_is(self):
        v = self.viewer("a.py", "a = 1\n", preview=True)
        os.makedirs(previews.folder(self.home))
        write(os.path.join(previews.folder(self.home), f"{os.getpid()}.open"), os.path.join(self.dir, "none"))
        self.assertTrue(v.event("open"))
        self.assertIsNone(v.next_viewer)
        self.assertEqual(v.event("open"), True, "an empty mailbox is no change")

    def test_p_keeps_the_file_in_its_own_pane(self):
        v = self.viewer("a.py", "a = 1\n", preview=True)
        v.registry = previews.register(self.home, "s", "t", "p")
        v.handle("p")
        self.assertFalse(v.preview)
        self.assertIsNone(previews.find(self.home, "s", "t"))
        self.assertIn("Kept", v.message)
        v.handle("p")
        self.assertIn("already", v.message)

    def test_the_options(self):
        self.assertEqual(editor.viewer_command("/p/a.py", preview=True).split()[-2:], ["/p/a.py", "--preview"])
        self.assertNotIn("--preview", editor.viewer_command("/p/a.py"))
        with mock.patch.object(viewer, "view", return_value=0) as seen:
            self.assertEqual(viewer.main(["a.py", "--preview"], self.home), 0)
        self.assertEqual(seen.call_args.args, ("a.py", self.home, 0, "", True))


class TreeTest(Base):
    def setUp(self):
        super().setUp()
        self.work = os.path.join(self.dir, "work")
        os.makedirs(self.work)
        for name in ("a.py", "b.py", "notes.md"):
            write(os.path.join(self.work, name), "x\n")
        t = tree.Tree(self.work, self.home)
        t.fd_out = os.open(os.devnull, os.O_WRONLY)
        t.rows, t.cols, t.height = 12, 60, 11
        self.t = t
        self.place = mock.patch.object(tree.Tree, "place", return_value=panes.Place("w1:p1", "w1", "w1:t1"))
        self.place.start()
        self.addCleanup(self.place.stop)
        os.environ["HERDR_SOCKET_PATH"] = "/s/herdr.sock"

    def press(self, key, row):
        self.t.cursor = row
        with mock.patch("hopen.panes.open_target") as opened, mock.patch("hopen.panes.editor_pane", return_value=""), \
                mock.patch("hopen.panes.focus_pane") as focus, mock.patch.object(tree.Tree, "beside", return_value="w1:p2"):
            self.t.handle(key)
        return opened, focus

    def test_enter_shows_the_file_in_the_preview_viewer(self):
        previews.register(self.home, "/s/herdr.sock", "w1:t1", "w1:p7")
        old = signal.signal(signal.SIGUSR1, lambda *_: None)
        self.addCleanup(signal.signal, signal.SIGUSR1, old)
        opened, focus = self.press("\r", 0)
        opened.assert_not_called()
        focus.assert_called_once_with("w1:p7")
        self.assertEqual(previews.take(self.home), os.path.join(self.work, "a.py"))

    def test_with_no_preview_viewer_the_first_enter_opens_one(self):
        opened, focus = self.press("\r", 0)
        self.assertTrue(opened.call_args.kwargs["preview"])
        focus.assert_not_called()

    def test_a_preview_in_another_tab_is_not_used(self):
        previews.register(self.home, "/s/herdr.sock", "w1:t2", "w1:p7")
        opened, _ = self.press("\r", 0)
        opened.assert_called_once()

    def test_p_opens_a_pane_that_the_tree_does_not_reuse(self):
        previews.register(self.home, "/s/herdr.sock", "w1:t1", "w1:p7")
        opened, focus = self.press("p", 1)
        self.assertFalse(opened.call_args.kwargs["preview"])
        self.assertEqual(previews.take(self.home), "")

    def test_markdown_and_the_menu_do_not_use_the_preview_viewer(self):
        previews.register(self.home, "/s/herdr.sock", "w1:t1", "w1:p7")
        opened, _ = self.press("\r", 2)
        self.assertFalse(opened.call_args.kwargs["preview"], "Markdown opens in the reader")
        self.t.cursor = 0
        with mock.patch("hopen.panes.open_target") as opened, mock.patch.object(tree.Tree, "menu", return_value="down"):
            self.t.handle("o")
        self.assertFalse(opened.call_args.kwargs["preview"])

    def test_a_pane_with_neovim_takes_the_file_first(self):
        previews.register(self.home, "/s/herdr.sock", "w1:t1", "w1:p7")
        self.t.cursor = 0
        with mock.patch("hopen.panes.open_target") as opened, mock.patch("hopen.panes.editor_pane", return_value="w1:p5"):
            self.t.handle("\r")
        opened.assert_called_once()
        self.assertEqual(previews.take(self.home), "")


class PseudoTerminalTest(Base):
    def test_the_next_file_replaces_the_first_in_one_process(self):
        a = write(os.path.join(self.dir, "a.py"), "".join(f"first_{n} = 1\n" for n in range(5)))
        b = write(os.path.join(self.dir, "b.py"), "".join(f"second_{n} = 2\n" for n in range(5)))
        pid, fd = pty.fork()
        if pid == 0:
            for key in [k for k in os.environ if k.startswith("HERDR_")]:
                del os.environ[key]
            os.environ.update(HOME=self.home, XDG_STATE_HOME=os.environ["XDG_STATE_HOME"],
                              HERDR_SOCKET_PATH="/s/fake.sock", HERDR_TAB_ID="t9")
            os.execv(str(helpers.BIN), [str(helpers.BIN), "--view", a, "--preview"])
        import fcntl
        import termios
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 20, 80, 0, 0))
        out, start, stage, frames = b"", time.time(), 0, 0
        try:
            while time.time() - start < 15:
                if select.select([fd], [], [], 0.1)[0]:
                    try:
                        chunk = os.read(fd, 65536)
                    except OSError:
                        break
                    if not chunk:
                        break
                    out += chunk
                    continue
                shown = out.count(b"\033[?2026l")
                if shown <= frames:
                    continue
                frames = shown
                found = previews.find(self.home, "/s/fake.sock", "t9")
                if stage == 0 and found:
                    self.assertTrue(previews.send(self.home, found[0], b))
                    stage = 1
                elif stage == 1 and b"second_4" in out:
                    os.write(fd, b"p")
                    stage = 2
                elif stage == 2:
                    self.assertIsNone(previews.find(self.home, "/s/fake.sock", "t9"), "p keeps the file")
                    os.write(fd, b"q")
                    stage = 3
            os.waitpid(pid, 0)
            pid = 0
        finally:
            if pid:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
            os.close(fd)
        text = PLAIN.sub("", out.decode(errors="replace"))
        self.assertEqual(stage, 3, text[-300:])
        self.assertIn("first_4", text)
        self.assertIn("second_4", text)
        self.assertIsNone(previews.find(self.home, "/s/fake.sock", "t9"), "the registry is clean after q")


if __name__ == "__main__":
    unittest.main()
