"""Quick open for folders: hopen --quick-folder. Herdr and fzf are not called:
their functions are replaced."""
import io
import contextlib
import os
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib/ on sys.path)
from hopen import completion, panes, places, quickopen, search, ui
from hopen.palette import files as palette_files


class GoFolderTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        env = mock.patch.dict(os.environ, {"XDG_CACHE_HOME": ""})
        env.start()
        self.addCleanup(env.stop)
        self.place = panes.Place("w1:p1", "w1", "w1:t1")
        self.shown, self.ran, self.opened = [], [], []

    def go(self, path, where="", shell=True, answer="here"):
        def choose(prompt, items, **kwargs):
            self.shown.append([row.split("\t")[0] for row in items.split("\n")])
            return answer
        with mock.patch.object(ui, "choose", choose), \
                mock.patch.object(panes, "pane_runs", lambda pane, kind: shell), \
                mock.patch.object(panes, "run_in", lambda pane, command: self.ran.append((pane, command))), \
                mock.patch.object(panes, "run_at", lambda place, default, label, folder, command="":
                                  self.opened.append((place.where, default, label, folder))):
            return quickopen.go_folder(self.place, path, where, self.home)

    def test_here_changes_the_folder_of_the_shell(self):
        self.go("/work/a b/it's")
        self.assertEqual(self.ran, [("w1:p1", "cd -- '/work/a b/it'\"'\"'s'")])
        self.assertEqual(self.opened, [])

    def test_a_leading_dash_is_not_an_option(self):
        self.go("/work/-x")
        self.assertTrue(self.ran[0][1].startswith("cd -- "))

    def test_the_menu_has_here_only_for_a_shell(self):
        self.go("/work/src", answer="right")
        self.go("/work/src", shell=False, answer="right")
        self.assertEqual(self.shown[0], ["view-here", "view-right", "view-left", "view-down", "view-up", "view-tab",
                                         "here", "right", "left", "down", "up", "tab"])
        self.assertNotIn("here", self.shown[1])
        self.assertNotIn("view-here", self.shown[1])
        self.assertEqual(self.shown[0][0], "view-here", "the viewer comes first")

    def test_the_viewer_shows_the_folder(self):
        with mock.patch.dict(os.environ, {"HOPEN_SELF": "/b/hopen"}):
            self.go("/work/a b", answer="view-here")
            self.assertEqual(self.ran, [("w1:p1", "/b/hopen --view '/work/a b'")])
            for side in ("right", "left", "down", "up", "tab"):
                self.opened = []
                self.go("/work/src", answer="view-" + side)
                self.assertEqual(self.opened, [(side, side, "src", "/work/src")])

    def test_a_new_pane_or_tab_opens_a_shell_there(self):
        for side in ("right", "left", "down", "up", "tab"):
            self.opened = []
            self.go("/work/src", answer=side)
            self.assertEqual(self.opened, [(side, side, "src", "/work/src")])

    def test_a_key_skips_the_menu(self):
        self.go("/work/src", where="down")
        self.assertEqual(self.shown, [])
        self.assertEqual(self.opened[0][0], "down")

    def test_esc_does_nothing(self):
        self.assertEqual(self.go("/work/src", answer=""), 0)
        self.assertEqual((self.ran, self.opened), ([], []))

    def test_the_last_place_comes_first(self):
        self.go("/work/src", answer="tab")
        self.go("/work/src", answer="tab")
        self.assertEqual(self.shown[1][0], "tab")
        # The places of the palette programs stay apart.
        self.assertEqual(places.last_places(places.places_file(self.home), places.ALL), {"folder-view": "tab"})


class QuickFolderTest(unittest.TestCase):
    def pick(self, out, place):
        printed = io.StringIO()
        root = tempfile.mkdtemp()
        with mock.patch.object(quickopen, "need", lambda *a: None), \
                mock.patch.object(quickopen, "need_terminal", lambda *a: None), \
                mock.patch.object(ui, "run_fzf_from", lambda *a, **k: out), \
                mock.patch.object(panes.Place, "active", classmethod(lambda cls: place)), \
                mock.patch.object(quickopen, "go_folder", lambda *a: self.went.append(a) or 0), \
                contextlib.redirect_stdout(printed):
            quickopen.quick_folder(root, "/home")
        return root, printed.getvalue()

    def setUp(self):
        self.went = []

    def test_outside_herdr_it_prints_the_folder(self):
        root, printed = self.pick("\nsrc/app/", panes.Place())
        self.assertEqual(printed, os.path.join(root, "src", "app") + "\n")

    def test_in_herdr_it_goes_there(self):
        root, _ = self.pick("ctrl-v\n./-x", panes.Place("w1:p1", "w1", "w1:t1"))
        place, path, where, _ = self.went[0]
        self.assertEqual((path, where), (os.path.join(root, "-x"), "right"))

    def test_esc_chooses_nothing(self):
        _, printed = self.pick("", panes.Place("w1:p1", "w1", "w1:t1"))
        self.assertEqual((printed, self.went), ("", []))


class WiringTest(unittest.TestCase):
    def test_folders_command(self):
        with mock.patch.object(search, "fd_command", lambda: "fd"):
            self.assertEqual(search.folders_command(), ["fd", "--type", "d", "--hidden", "--exclude", ".git"])
        with mock.patch.object(search, "fd_command", lambda: None):
            self.assertEqual(search.folders_command()[:2], ["find", "."])

    def test_palette_and_completion(self):
        self.assertIn("quick-folder", palette_files.ACTIONS)
        for shell in ("zsh", "bash"):
            self.assertIn("--quick-folder", completion.completion_script(shell))

    def test_the_option_needs_a_terminal(self):
        out = helpers.launch("--quick-folder", home=tempfile.mkdtemp())
        self.assertNotEqual(out.returncode, 0)


if __name__ == "__main__":
    unittest.main()
