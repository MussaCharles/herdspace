"""hopen --open: the picker (its rows, filter, keys, and large folders), what
each kind of choice does, the recent list, and a run in a pseudo terminal.
Herdr is never called: the Herdr parts use a stub."""
import fcntl
import json
import os
import pty
import select
import shutil
import signal
import struct
import tempfile
import termios
import time
import unittest
from unittest import mock

import helpers
from hopen import opener, opening
from hopen.palette import projects as palette_projects

import re
PLAIN = re.compile(r"\033\[[0-9;?]*[A-Za-z]")


def touch(path, text=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def screen(v, rows=14, cols=70):
    """A picker with a fake terminal of ROWS x COLS, and no output."""
    v.fd_out = os.open(os.devnull, os.O_WRONLY)
    v.rows, v.cols, v.height = rows, cols, rows - 2
    return v


class Base(unittest.TestCase):
    def setUp(self):
        env = mock.patch.dict(os.environ, {"HOPEN_ICONS": "off"})
        env.start()
        self.addCleanup(env.stop)
        self.dir = os.path.realpath(tempfile.mkdtemp())
        self.home = os.path.join(self.dir, "home")
        self.work = os.path.join(self.dir, "work")
        os.makedirs(self.home)
        os.makedirs(self.work)
        self.addCleanup(shutil.rmtree, self.dir, True)

    def picker(self, path=None, recent=()):
        v = screen(opener.Opener(path or self.work, self.home, recent=recent))
        self.addCleanup(v.reader.close)
        return v

    def names(self, v):
        return [r.shown for r in v.lines if r.kind != "header"]

    def type(self, v, text):
        for char in text:
            v.handle(char)


class RowsTest(Base):
    def test_folders_first_then_files_with_the_row_for_up(self):
        for name in ("b.txt", "A.txt", "sub/x", ".hidden"):
            touch(os.path.join(self.work, name))
        v = self.picker()
        self.assertEqual(self.names(v), ["..", "sub/", ".hidden", "A.txt", "b.txt"])
        self.assertEqual(v.current().shown, "sub/", "the cursor starts on the first entry, not on ..")

    def test_the_git_folder_is_left_out(self):
        touch(os.path.join(self.work, ".git", "config"))
        touch(os.path.join(self.work, "a"))
        self.assertEqual(self.names(self.picker()), ["..", "a"])

    def test_an_empty_folder_puts_the_cursor_on_up(self):
        v = self.picker()
        self.assertEqual(v.current().kind, "up")

    def test_a_list_file_has_its_own_kind(self):
        for name in ("herdspace.toml", "my.code-workspace", "notes.toml"):
            touch(os.path.join(self.work, name))
        kinds = {r.name: r.kind for r in self.picker().lines}
        self.assertEqual((kinds["herdspace.toml"], kinds["my.code-workspace"], kinds["notes.toml"]),
                         ("list", "list", "file"))

    def test_a_name_with_a_control_character_cannot_send_terminal_codes(self):
        touch(os.path.join(self.work, "a\033[31mb"))
        self.assertIn("a?[31mb", self.names(self.picker()))

    def test_a_folder_that_cannot_be_read(self):
        with self.assertRaises(OSError):
            opener.Opener(os.path.join(self.work, "missing"), self.home)


class FilterTest(Base):
    def test_rank(self):
        self.assertEqual([opener.rank("readme.md", q) for q in ("re", "me", "rmd", "zz")], [0, 1, 2, -1])

    def test_typing_filters_and_puts_the_best_match_first_in_each_group(self):
        for name in ("sub/x", "zsub/x", "my.txt", "subtitle.txt", "other.txt"):
            touch(os.path.join(self.work, name))
        v = self.picker()
        self.type(v, "sub")
        self.assertEqual(self.names(v), ["sub/", "zsub/", "subtitle.txt"])
        self.assertEqual(v.current().shown, "sub/")

    def test_backspace_edits_the_filter_and_goes_up_when_it_is_empty(self):
        touch(os.path.join(self.work, "sub", "a.txt"))
        v = self.picker()
        self.type(v, "su")
        v.handle("\x7f")
        self.assertEqual(v.query, "s")
        v.handle("\x7f")
        v.handle("\r")  # Into sub.
        self.assertEqual(v.path, os.path.join(self.work, "sub"))
        v.handle("\x7f")  # The filter is empty, so this goes up.
        self.assertEqual(v.path, self.work)
        self.assertEqual(v.current().shown, "sub/", "the cursor is on the folder that we left")

    def test_escape_clears_the_filter_then_closes(self):
        touch(os.path.join(self.work, "a"))
        v = self.picker()
        self.type(v, "a")
        self.assertTrue(v.handle("esc"))
        self.assertEqual(v.query, "")
        self.assertFalse(v.handle("esc"))

    def test_no_match(self):
        touch(os.path.join(self.work, "a"))
        v = self.picker()
        self.type(v, "zzz")
        self.assertEqual(self.names(v), [])
        self.assertIsNone(v.current())
        v.draw()
        self.assertTrue(v.handle("\r"))

    def test_a_typed_path_that_ends_with_a_slash_goes_there(self):
        touch(os.path.join(self.work, "sub", "deep", "f.txt"))
        v = self.picker()
        self.type(v, "sub/")
        self.assertEqual((v.path, v.query), (os.path.join(self.work, "sub"), ""))
        self.type(v, "../")
        self.assertEqual(v.path, self.work)
        with mock.patch.dict(os.environ, {"HOME": self.home}):
            self.type(v, "~/")
        self.assertEqual(v.path, self.home)
        self.type(v, "/")
        self.assertEqual(v.path, "/")


class KeysTest(Base):
    def test_the_help_box_opens_with_f1_and_question_mark_and_any_key_closes_it(self):
        v = self.picker()
        v.rows = 24
        for key in ("f1", "?"):
            v.handle(key)
            self.assertTrue(v.helping)
            self.assertIn("this help", re.sub(r"\033\[[0-9;?]*[A-Za-z]", "", v.help_over()))
            v.handle("x")
            self.assertFalse(v.helping)
            self.assertEqual(v.query, "", "the key that closes the help does not type")

    def test_enter_goes_into_a_folder_and_up_returns(self):
        touch(os.path.join(self.work, "sub", "a.txt"))
        v = self.picker()
        self.assertTrue(v.handle("\r"))
        self.assertEqual(self.names(v), ["..", "a.txt"])
        v.handle("up")  # The row ..
        self.assertEqual(v.current().kind, "up")
        v.handle("\r")
        self.assertEqual(v.path, self.work)

    def test_enter_on_a_file_chooses_it(self):
        touch(os.path.join(self.work, "a.py"))
        v = self.picker()
        self.assertFalse(v.handle("\r"))
        self.assertEqual(v.result, ("file", os.path.join(self.work, "a.py")))

    def test_enter_on_a_list_file_chooses_a_workspace(self):
        touch(os.path.join(self.work, "herdspace.toml"))
        v = self.picker()
        self.assertFalse(v.handle("\r"))
        self.assertEqual(v.result, ("list", os.path.join(self.work, "herdspace.toml")))

    def test_tab_opens_the_folder_under_the_cursor_or_else_this_folder(self):
        touch(os.path.join(self.work, "sub", "a"))
        touch(os.path.join(self.work, "z.txt"))
        v = self.picker()
        self.assertFalse(v.handle("\t"))
        self.assertEqual(v.result, ("dir", os.path.join(self.work, "sub")))
        v = self.picker()
        v.handle("down")
        self.assertEqual(v.current().shown, "z.txt")
        self.assertFalse(v.handle("\t"))
        self.assertEqual(v.result, ("dir", self.work))

    def test_enter_on_a_closed_folder_with_a_message(self):
        touch(os.path.join(self.work, "sub", "a"))
        v = self.picker()
        os.chmod(os.path.join(self.work, "sub"), 0)
        self.addCleanup(os.chmod, os.path.join(self.work, "sub"), 0o755)
        if os.access(os.path.join(self.work, "sub"), os.R_OK):
            self.skipTest("this user can read a folder with no permission")
        self.assertTrue(v.handle("\r"))
        self.assertIn("Cannot read", v.message)
        self.assertEqual(v.path, self.work)

    def test_the_cursor_moves_over_the_rows(self):
        for name in ("a", "b", "c"):
            touch(os.path.join(self.work, name))
        v = self.picker()
        self.assertEqual(v.current().shown, "a")
        v.handle("down")
        v.handle("\x0e")
        self.assertEqual(v.current().shown, "c")
        v.handle("down")
        self.assertEqual(v.current().shown, "c", "it stops at the end")
        v.handle("home")
        self.assertEqual(v.current().shown, "a")

    def test_control_c_closes(self):
        self.assertFalse(self.picker().handle("\x03"))

    def test_the_wheel_and_a_click(self):
        for name in ("a", "b", "c"):
            touch(os.path.join(self.work, name))
        v = self.picker()
        v.handle(("wheel", 3))
        self.assertEqual(v.current().shown, "c")
        v.handle(("click", 4, 1))  # Screen row 4: the bar is row 1, and the rows are .., a, b, c.
        self.assertEqual(v.current().shown, "b")


class RecentTest(Base):
    def test_remember_keeps_the_newest_first_and_no_double(self):
        a, b = os.path.join(self.work, "a"), os.path.join(self.work, "b")
        os.makedirs(a)
        os.makedirs(b)
        wf = touch(os.path.join(self.work, "x.code-workspace"))
        opening.remember(self.home, "dir", a)
        opening.remember(self.home, "list", wf)
        opening.remember(self.home, "dir", b)
        opening.remember(self.home, "dir", a)
        self.assertEqual(opening.read_recent(self.home), [("dir", a), ("dir", b), ("list", wf)])

    def test_a_path_that_is_gone_does_not_show(self):
        a = os.path.join(self.work, "a")
        os.makedirs(a)
        opening.remember(self.home, "dir", a)
        os.rmdir(a)
        self.assertEqual(opening.read_recent(self.home), [])

    def test_a_path_with_a_control_character_stays_out(self):
        odd = os.path.join(self.work, "a\nb")
        os.makedirs(odd)
        opening.remember(self.home, "dir", odd)
        self.assertEqual(opening.read_recent(self.home), [])

    def test_the_list_keeps_the_last_twenty(self):
        for n in range(25):
            path = os.path.join(self.work, f"d{n}")
            os.makedirs(path)
            opening.remember(self.home, "dir", path)
        found = opening.read_recent(self.home)
        self.assertEqual((len(found), found[0][1]), (opening.MOST, os.path.join(self.work, "d24")))

    def test_the_state_folder_follows_xdg(self):
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": os.path.join(self.dir, "state")}):
            os.makedirs(os.path.join(self.work, "a"))
            opening.remember(self.home, "dir", os.path.join(self.work, "a"))
        self.assertTrue(os.path.isfile(os.path.join(self.dir, "state", "hopen", "recent.tsv")))

    def test_the_picker_shows_a_recent_group_first_at_the_start_only(self):
        a = os.path.join(self.dir, "alpha")
        wf = touch(os.path.join(self.dir, "beta", "beta.code-workspace"))
        os.makedirs(a)
        touch(os.path.join(self.work, "sub", "f"))
        v = self.picker(recent=[("dir", a), ("list", wf)])
        kinds = [(r.kind, r.shown) for r in v.lines[:5]]
        self.assertEqual(kinds[0], ("header", "Recent"))
        self.assertEqual([k for k in kinds[1:3]], [("recent", "alpha/"), ("recent", "beta.code-workspace")])
        self.assertEqual(v.lines[3].kind, "header")
        self.assertEqual(v.current().shown, "alpha/", "the cursor starts on the first recent row")
        v.handle("down")
        v.handle("down")
        v.handle("down")
        v.handle("\r")  # sub/
        self.assertNotIn("recent", [r.kind for r in v.lines], "a folder of the way has no recent group")
        v.handle("\x12")  # Ctrl+R goes back to the start.
        self.assertEqual(v.path, self.work)
        self.assertEqual(v.lines[0].shown, "Recent")

    def test_enter_on_a_recent_row_opens_it_with_its_kind(self):
        a = os.path.join(self.dir, "alpha")
        wf = touch(os.path.join(self.dir, "beta", "b.code-workspace"))
        os.makedirs(a)
        v = self.picker(recent=[("dir", a), ("list", wf)])
        self.assertFalse(v.handle("\r"))
        self.assertEqual(v.result, ("dir", a))
        v = self.picker(recent=[("list", wf)])
        self.assertFalse(v.handle("\r"))
        self.assertEqual(v.result, ("list", wf))

    def test_the_filter_also_filters_the_recent_rows(self):
        a, b = os.path.join(self.dir, "alpha"), os.path.join(self.dir, "beta")
        os.makedirs(a)
        os.makedirs(b)
        v = self.picker(recent=[("dir", a), ("dir", b)])
        self.type(v, "bet")
        recent = [r.shown for r in v.lines if r.kind == "recent"]
        self.assertEqual(recent, ["beta/"])


class LargeFolderTest(Base):
    def test_the_first_frame_has_only_the_first_entries_and_the_thread_finishes_the_list(self):
        count = opener.FIRST + 600
        for n in range(count):
            touch(os.path.join(self.work, f"f{n:05d}.txt"))
        v = self.picker()
        self.assertTrue(v.reading)
        self.assertEqual(len([r for r in v.lines if r.kind == "file"]), opener.FIRST)
        v.draw()  # The first frame starts the thread.
        deadline = time.time() + 10
        while v.found is None and time.time() < deadline:
            time.sleep(0.01)
        self.assertIsNotNone(v.found)
        v.finish_read()
        self.assertFalse(v.reading)
        self.assertEqual(len([r for r in v.lines if r.kind == "file"]), count)
        self.assertEqual(v.lines[1].shown, "f00000.txt")

    def test_a_folder_that_fits_the_first_chunk_starts_no_thread(self):
        touch(os.path.join(self.work, "a"))
        v = self.picker()
        v.draw()
        self.assertFalse(v.reading)
        self.assertFalse(hasattr(v, "thread_for"))

    def test_going_to_another_folder_drops_the_old_read(self):
        for n in range(opener.FIRST + 50):
            touch(os.path.join(self.work, "big", f"f{n:04d}"))
        touch(os.path.join(self.work, "small", "x"))
        v = self.picker()
        v.handle("down")  # small
        v.handle("up")
        v.type_big = None
        v.go(os.path.join(self.work, "big"))
        v.draw()
        v.go(os.path.join(self.work, "small"))
        deadline = time.time() + 5
        while v.found is None and time.time() < deadline:
            time.sleep(0.01)
        v.finish_read()
        self.assertEqual(self.names(v), ["..", "x"], "the entries of the old folder do not come back")

    def test_filtering_a_large_folder_is_quick(self):
        for n in range(5000):
            touch(os.path.join(self.work, f"file{n:05d}.txt"))
        v = self.picker()
        v.draw()
        deadline = time.time() + 10
        while v.found is None and time.time() < deadline:
            time.sleep(0.01)
        v.finish_read()
        start = time.perf_counter()
        for char in "file0499":
            v.handle(char)
            v.draw()
        per_key = (time.perf_counter() - start) / 8
        self.assertEqual(self.names(v)[0], "file04990.txt")
        self.assertLess(per_key, 0.05, "a key press with 5,000 entries takes less than 50 ms")


class OpeningTest(Base):
    """What each kind of choice does, with a stub for Herdr."""

    def stub(self, panes, answers):
        """Herdr answers from ANSWERS: {("workspace", "list"): json}. Other
        calls are recorded in CALLS."""
        calls = []

        def herdr(*args):
            calls.append(args)
            return json.dumps(answers.get(args[:2], {"result": {}}))

        def herdr_run(*args):
            calls.append(args)
            return 0

        return calls, mock.patch.multiple(panes, herdr=herdr, herdr_run=herdr_run)

    def test_a_folder_with_a_workspace_is_focused_and_not_opened_again(self):
        from hopen import panes
        folder = os.path.join(self.work, "proj")
        os.makedirs(folder)
        panes_json = {"result": {"panes": [
            {"pane_id": "w1:p1", "workspace_id": "w1", "cwd": self.work},
            {"pane_id": "w2:p1", "workspace_id": "w2", "cwd": folder}]}}
        calls, patch = self.stub(panes, {("pane", "list"): panes_json})
        with patch:
            status = opening.open_folder(panes.Place("w1:p1", "w1", "w1:t1"), folder, self.home, "hopen")
        self.assertEqual(status, 0)
        self.assertEqual(calls[-1], ("workspace", "focus", "w2"))
        self.assertFalse([c for c in calls if c[:2] == ("workspace", "create")])

    def test_two_workspaces_in_one_folder_prefer_the_one_with_the_folder_name(self):
        from hopen import panes
        folder = os.path.join(self.work, "proj")
        os.makedirs(folder)
        answers = {("pane", "list"): {"result": {"panes": [
            {"pane_id": "w1:p1", "workspace_id": "w1", "cwd": folder},
            {"pane_id": "w2:p1", "workspace_id": "w2", "cwd": folder}]}},
            ("workspace", "list"): {"result": {"workspaces": [
                {"label": "other", "workspace_id": "w1"}, {"label": "proj", "workspace_id": "w2"}]}}}
        _, patch = self.stub(panes, answers)
        with patch:
            self.assertEqual(opening.workspace_with(panes, folder), "w2")

    def test_a_new_folder_makes_a_workspace_with_a_tree_and_goes_to_the_recent_list(self):
        from hopen import panes, treepane
        folder = os.path.join(self.work, "proj")
        os.makedirs(folder)
        made = {"result": {"workspace": {"workspace_id": "w3"}, "root_pane": {"pane_id": "w3:p1"},
                           "tab": {"tab_id": "w3:t1"}}}
        calls, patch = self.stub(panes, {("pane", "list"): {"result": {"panes": []}},
                                         ("workspace", "create"): made})
        started = []
        with patch, mock.patch.object(treepane, "start", lambda home, place, path: started.append((place.pane, path))), \
                mock.patch.object(panes, "focus_pane", lambda pane: started.append(("focus", pane))), \
                mock.patch.object(panes.Place, "active", classmethod(lambda cls: panes.Place("w1:p1", "w1", "w1:t1"))):
            self.assertEqual(opening.open_chosen("dir", folder, self.home, "hopen"), 0)
        create = next(c for c in calls if c[:2] == ("workspace", "create"))
        self.assertEqual(create[2:], ("--cwd", folder, "--label", "proj", "--focus"))
        self.assertEqual(started, [("w3:p1", folder), ("focus", "w3:p1")])
        self.assertEqual(opening.read_recent(self.home), [("dir", folder)])

    def test_a_list_of_this_session_runs_hopen_without_attach_and_focuses_the_parent(self):
        from hopen import panes
        wf = touch(os.path.join(self.work, "lst", "herdspace.toml"),
                   'session = "work"\n[[project]]\npath = "."\nname = "one"\n')
        os.makedirs(os.path.join(self.work, "lst"), exist_ok=True)
        calls, patch = self.stub(panes, {("workspace", "list"): {"result": {"workspaces": [
            {"label": "work", "workspace_id": "w9"}]}}})
        ran = []

        class Done:
            returncode = 0

        with patch, mock.patch.dict(os.environ, {"HERDR_SESSION": "work", "HERDR_SOCKET_PATH": "/x/s.sock"}), \
                mock.patch.object(opening.core, "run", lambda args, **kw: ran.append((args, kw["env"])) or Done()):
            self.assertEqual(opening.open_list(panes.Place("w1:p1", "w1", "w1:t1"), wf, self.home, "hopen"), 0)
        self.assertEqual(ran[0][0], ["hopen", wf, "--no-attach"])
        self.assertEqual(ran[0][1].get("HERDR_SOCKET_PATH"), "/x/s.sock", "the same session keeps the socket")
        self.assertEqual(calls[-1], ("workspace", "focus", "w9"))

    def test_a_list_of_another_session_starts_it_in_a_clean_environment_and_says_how_to_attach(self):
        from hopen import panes
        wf = touch(os.path.join(self.work, "lst", "herdspace.toml"), 'session = "other"\n')
        ran = []

        class Done:
            returncode = 0

        said = []
        with mock.patch.dict(os.environ, {"HERDR_SESSION": "work", "HERDR_SOCKET_PATH": "/x/s.sock", "HERDR_ENV": "1"}), \
                mock.patch.object(opening.core, "run", lambda args, **kw: ran.append(kw["env"]) or Done()), \
                mock.patch.object(opening, "tell", lambda text: said.append(text) or 0):
            self.assertEqual(opening.open_list(panes.Place("w1:p1", "w1", "w1:t1"), wf, self.home, "hopen"), 0)
        self.assertFalse([k for k in ran[0] if k.startswith("HERDR_")], "no Herdr variable reaches the other session")
        self.assertIn("herdr --session other", said[0])

    def test_a_list_that_cannot_be_read_fails_with_a_message(self):
        from hopen import panes
        wf = touch(os.path.join(self.work, "herdspace.toml"), "this is = not [valid")
        said = []
        with mock.patch.object(opening, "fail", lambda text: said.append(text) or 1):
            self.assertEqual(opening.open_list(panes.Place("w1:p1", "w1", "w1:t1"), wf, self.home, "hopen"), 1)
        self.assertIn("Could not read", said[0])

    def test_a_file_opens_with_open_target(self):
        from hopen import panes
        path = touch(os.path.join(self.work, "a.py"))
        seen = []
        with mock.patch.object(panes, "open_target", lambda *a: seen.append(a)):
            opening.open_file(panes.Place("w1:p1", "w1", "w1:t1"), path, self.home)
        self.assertEqual((seen[0][1], seen[0][2]), (path, self.work))
        self.assertEqual(opening.read_recent(self.home), [], "a file is not a recent folder")


class WaitTest(unittest.TestCase):
    def test_a_note_that_is_not_in_the_palette_does_not_offer_to_go_back(self):
        from hopen import ui
        with mock.patch.object(ui.os, "open", lambda *a: 99), mock.patch.object(ui.os, "close", lambda fd: None), \
                mock.patch.object(ui, "read_key", lambda fd: "esc"), mock.patch("builtins.print") as printed:
            self.assertEqual(ui.wait_close_or_back(back=False), "close")
            self.assertIn("Press a key to close.", printed.call_args.args[0])
            self.assertEqual(ui.wait_close_or_back(), "back")


class WiringTest(unittest.TestCase):
    def test_the_palette_has_the_action_and_completion_knows_the_option(self):
        from hopen import completion
        self.assertIn("open", palette_projects.ACTIONS)
        for shell in ("bash", "zsh"):
            self.assertIn("--open", completion.completion_script(shell))

    def test_with_no_terminal_it_says_so(self):
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        out = helpers.launch("--open", home=home)
        self.assertEqual(out.returncode, 1)
        self.assertIn("needs a terminal", out.stderr)

    def test_the_picker_loads_only_its_modules(self):
        import subprocess
        import sys
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        # Run the picker with no terminal on a folder: with no terminal it only
        # needs the import, so use --open and read the modules that loaded.
        out = subprocess.run([sys.executable, "-I", "-B", "-X", "importtime", str(helpers.MAIN), "hopen", "dev",
                              str(helpers.BIN), "--open"], capture_output=True, text=True,
                             stdin=subprocess.DEVNULL, env={"HOME": home, "PATH": os.environ.get("PATH", "")})
        loaded = {line.split("|")[-1].strip() for line in out.stderr.splitlines() if "|" in line}
        # Some systems load more modules at each start of Python, for example
        # Ubuntu loads threading for apport. Those do not count.
        bare = subprocess.run([sys.executable, "-I", "-B", "-X", "importtime", "-c", "pass"], capture_output=True,
                              text=True)
        loaded -= {line.split("|")[-1].strip() for line in bare.stderr.splitlines() if "|" in line}
        self.assertIn("hopen.opener", loaded)
        for heavy in ("hopen.panes", "hopen.palette", "hopen.markdown", "hopen.reader", "hopen.main", "hopen.cli",
                      "hopen.lists", "subprocess", "threading"):
            self.assertNotIn(heavy, loaded)


class PseudoTerminalTest(Base):
    def run_picker(self, steps, size=(20, 80), start=None):
        """Run bin/hopen --open in a pseudo terminal, and press STEPS one after
        the other, each after a new frame. Returns the text and the exit status."""
        env_home = self.home
        pid, fd = pty.fork()
        if pid == 0:
            os.environ["HOME"] = env_home
            os.environ["HOPEN_ICONS"] = "off"
            for key in [k for k in os.environ if k.startswith("HERDR_")]:
                del os.environ[key]
            os.chdir(start or self.work)
            os.execv(str(helpers.BIN), [str(helpers.BIN), "--open"])
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", size[0], size[1], 0, 0))
        out, steps, began, frames, status = b"", list(steps), time.time(), 0, None
        try:
            while time.time() - began < 15:
                if select.select([fd], [], [], 0.1)[0]:
                    try:
                        chunk = os.read(fd, 65536)
                    except OSError:
                        chunk = b""
                    if not chunk:
                        break
                    out += chunk
                elif steps and out.count(b"\033[?2026l") > frames:
                    frames = out.count(b"\033[?2026l")
                    os.write(fd, steps.pop(0))
                done, code = os.waitpid(pid, os.WNOHANG)
                if done:
                    status, pid = code, 0
                    break
            for _ in range(40):
                if not pid:
                    break
                done, code = os.waitpid(pid, os.WNOHANG)
                if done:
                    status, pid = code, 0
                else:
                    time.sleep(0.05)
        finally:
            if pid:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
            os.close(fd)
        return PLAIN.sub("", out.decode(errors="replace")), status

    def test_filter_go_in_and_close_with_escape(self):
        touch(os.path.join(self.work, "alpha", "inner.txt"))
        touch(os.path.join(self.work, "beta.txt"))
        text, status = self.run_picker([b"alp", b"\r", b"\033"])
        self.assertIn("inner.txt", text, "Enter went into alpha")
        self.assertIsNotNone(status, "Esc closes")
        self.assertEqual(os.waitstatus_to_exitcode(status), 0)

    def test_the_first_frame_shows_the_folder_name_and_the_keys(self):
        touch(os.path.join(self.work, "a.txt"))
        text, _ = self.run_picker([b"\033"])
        self.assertIn("Open", text)
        self.assertIn("a.txt", text)
        self.assertIn("Esc: close", text)


if __name__ == "__main__":
    unittest.main()
