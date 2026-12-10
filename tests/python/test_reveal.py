"""The project tree follows the file that the viewer shows (reveal.py): the
setting, the file of a tab, the viewer and the reader that write it, the focus
key, and the tree that follows."""
import os
import shutil
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  Puts lib on the path.
from hopen import pager, reader, reveal, tree, viewer


def touch(path, text="x\n"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


class Base(unittest.TestCase):
    def setUp(self):
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        for name in [n for n in os.environ if n.startswith("HERDR_") or n.startswith("HOPEN_")]:
            del os.environ[name]
        os.environ["HOPEN_ICONS"] = "off"
        self.dir = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.home = os.path.join(self.dir, "home")
        os.makedirs(self.home)
        os.environ["XDG_STATE_HOME"] = os.path.join(self.dir, "state")
        os.environ["XDG_CONFIG_HOME"] = os.path.join(self.dir, "config")
        self.work = os.path.join(self.dir, "work")
        for name in ("src/app/main.py", "src/app/util.py", "src/lib/deep/inner.py", "docs/a.md", "top.txt"):
            touch(os.path.join(self.work, name))
        self.outside = touch(os.path.join(self.dir, "elsewhere", "other.py"))

    def in_herdr(self, tab="w1:t1"):
        os.environ.update(HERDR_SOCKET_PATH="/s/herdr.sock", HERDR_TAB_ID=tab)


class SettingTest(Base):
    def test_the_default_is_on(self):
        self.assertTrue(reveal.enabled(self.home))

    def test_the_command_saves_and_shows(self):
        text, code = reveal.show(self.home, "off")
        self.assertEqual(code, 0)
        self.assertIn("off", text)
        self.assertFalse(reveal.enabled(self.home))
        reveal.show(self.home, "ON")
        self.assertTrue(reveal.enabled(self.home))

    def test_a_bad_value_saves_nothing(self):
        reveal.save(self.home, "off")
        text, code = reveal.show(self.home, "maybe")
        self.assertEqual(code, 2)
        self.assertFalse(reveal.enabled(self.home))

    def test_the_environment_wins(self):
        reveal.save(self.home, "off")
        os.environ["HOPEN_AUTO_REVEAL"] = "on"
        self.assertTrue(reveal.enabled(self.home))
        self.assertIn("environment", reveal.show(self.home)[0])


class FileTest(Base):
    def test_announce_writes_the_path_for_the_tab(self):
        self.in_herdr()
        self.assertTrue(reveal.announce(self.home, "/a/b.py"))
        target = reveal.shown_file(self.home, "/s/herdr.sock", "w1:t1")
        self.assertEqual(reveal.read(target), "/a/b.py")
        self.assertGreater(reveal.stamp(target), 0)

    def test_each_tab_and_each_session_has_its_own_file(self):
        a = reveal.shown_file(self.home, "/s/herdr.sock", "w1:t1")
        self.assertNotEqual(a, reveal.shown_file(self.home, "/s/herdr.sock", "w1:t2"))
        self.assertNotEqual(a, reveal.shown_file(self.home, "/s/other.sock", "w1:t1"))

    def test_outside_herdr_nothing_is_written(self):
        self.assertFalse(reveal.announce(self.home, "/a/b.py"))
        self.assertFalse(os.path.exists(os.path.join(self.dir, "state")))

    def test_off_writes_nothing(self):
        self.in_herdr()
        reveal.save(self.home, "off")
        self.assertFalse(reveal.announce(self.home, "/a/b.py"))

    def test_a_missing_file(self):
        self.assertEqual((reveal.stamp("/nonexistent/x"), reveal.read("/nonexistent/x")), (0, ""))


class KeysTest(unittest.TestCase):
    def test_the_focus_keys(self):
        self.assertEqual(pager.keys_of(b"\033[I\033[Oj"), ["focusin", "focusout", "j"])


class ViewerTest(Base):
    def screen(self, cls, path):
        v = cls(path, self.home)
        v.fd_out = os.open(os.devnull, os.O_WRONLY)
        self.addCleanup(os.close, v.fd_out)
        return v

    def test_the_viewer_announces_its_file_when_it_shows_it_and_when_it_gets_the_focus(self):
        self.in_herdr()
        path = os.path.join(self.work, "src/app/main.py")
        v = self.screen(viewer.Viewer, path)
        target = reveal.shown_file(self.home, "/s/herdr.sock", "w1:t1")
        with mock.patch.object(viewer.Viewer, "loop"):
            v.run_inside()
        self.assertEqual(reveal.read(target), path)
        os.unlink(target)
        self.assertIsNone(v.event("focusin"), "the focus key needs no new frame")
        self.assertEqual(reveal.read(target), path)
        os.unlink(target)
        self.assertIsNone(v.event("focusout"))
        self.assertFalse(os.path.exists(target))

    def test_the_reader_announces_too(self):
        self.in_herdr()
        path = os.path.join(self.work, "docs/a.md")
        r = self.screen(reader.Reader, path)
        target = reveal.shown_file(self.home, "/s/herdr.sock", "w1:t1")
        self.assertIsNone(r.event("focusin"))
        self.assertEqual(reveal.read(target), path)

    def test_the_viewer_asks_for_the_focus_keys_and_stops_asking(self):
        v = self.screen(viewer.Viewer, os.path.join(self.work, "top.txt"))
        sent = []
        v.send = sent.append
        v.enter = v.leave = lambda: None
        with mock.patch.object(viewer.Viewer, "run_inside"):
            v.run()
        self.assertEqual([s for s in sent if "1004" in s], [pager.FOCUS_ON, pager.FOCUS_OFF])


class TreeTest(Base):
    def make(self):
        self.in_herdr()
        t = tree.Tree(self.work, self.home)
        t.fd_out = os.open(os.devnull, os.O_WRONLY)
        self.addCleanup(os.close, t.fd_out)
        t.rows, t.cols, t.height = 8, 60, 7
        t.start_git = lambda: None
        t.idle()  # The first check only looks.
        return t

    def shown(self, path, t):
        reveal.announce(self.home, path)
        target = reveal.shown_file(self.home, "/s/herdr.sock", "w1:t1")
        # The time of a file has a limit: make the change visible at once.
        os.utime(target, ns=(t.shown_stamp + 1_000_000, t.shown_stamp + 1_000_000))

    def test_the_tree_opens_the_folders_and_puts_the_cursor_on_the_file(self):
        t = self.make()
        path = os.path.join(self.work, "src/lib/deep/inner.py")
        self.shown(path, t)
        self.assertTrue(t.idle())
        self.assertEqual(t.chosen().rel, "src/lib/deep/inner.py")
        for rel in ("src", "src/lib", "src/lib/deep"):
            self.assertIn(rel, t.open)
        self.assertGreaterEqual(t.cursor, t.top)
        self.assertLess(t.cursor, t.top + t.height, "the row is on the screen")

    def test_a_file_outside_the_tree_changes_nothing(self):
        t = self.make()
        before = (t.cursor, set(t.open), len(t.rows_list))
        self.shown(self.outside, t)
        self.assertFalse(t.idle())
        self.assertEqual((t.cursor, set(t.open), len(t.rows_list)), before)

    def test_a_missing_file_changes_nothing(self):
        t = self.make()
        before = (t.cursor, set(t.open))
        self.assertFalse(t.reveal_path(os.path.join(self.work, "src/nothing.py")))
        self.assertEqual((t.cursor, set(t.open)), before, "the folders do not stay open")

    def test_the_setting_off_stops_the_tree(self):
        t = self.make()
        reveal.save(self.home, "off")
        path = os.path.join(self.work, "src/app/main.py")
        target = reveal.shown_file(self.home, "/s/herdr.sock", "w1:t1")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w") as f:
            f.write(path)
        os.utime(target, ns=(t.shown_stamp + 1_000_000,) * 2)
        self.assertFalse(t.idle())
        self.assertNotIn("src", t.open)

    def test_the_first_check_does_not_move_the_tree(self):
        self.in_herdr()
        reveal.announce(self.home, os.path.join(self.work, "src/app/main.py"))
        t = tree.Tree(self.work, self.home)
        t.fd_out = os.open(os.devnull, os.O_WRONLY)
        self.addCleanup(os.close, t.fd_out)
        t.start_git = lambda: None
        self.assertFalse(t.idle())
        self.assertNotIn("src", t.open)

    def test_the_tree_stays_if_the_row_is_the_file_already(self):
        t = self.make()
        path = os.path.join(self.work, "src/app/main.py")
        t.reveal_path(path)
        self.assertFalse(t.reveal_path(path))

    def test_outside_herdr_the_tree_does_not_follow(self):
        t = tree.Tree(self.work, self.home)
        t.fd_out = os.open(os.devnull, os.O_WRONLY)
        self.addCleanup(os.close, t.fd_out)
        t.idle()
        self.assertEqual(t.shown_file, "")
        self.assertFalse(t.idle())

    def test_branch_mode_follows_a_listed_file_only(self):
        t = self.make()
        t.branch_mode = True
        t.branch_kids = {"": [], }
        self.assertFalse(t.reveal_path(os.path.join(self.work, "src/app/main.py")))
        self.assertEqual(t.branch_open, set())


class SpeedTest(Base):
    def test_a_check_with_nothing_new_is_one_stat(self):
        t = TreeTest.make(self)
        with mock.patch("hopen.reveal.os.stat", wraps=os.stat) as stat:
            t.follow()
        self.assertEqual(stat.call_count, 1)

    def test_the_viewer_imports_no_heavy_module_for_this(self):
        import subprocess
        import sys
        out = subprocess.run([sys.executable, "-B", "-c",
                              "import sys;sys.path.insert(0,'lib');from hopen import viewer;print('hashlib' in sys.modules)"],
                             capture_output=True, text=True, cwd=str(helpers.ROOT))
        self.assertEqual(out.stdout.strip(), "False", out.stderr)


if __name__ == "__main__":
    unittest.main()
