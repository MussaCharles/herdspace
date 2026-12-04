"""The palette actions that open a file, a folder, or a program ask where: a
new pane on any side, or a new tab. Herdr is not called."""
import os
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib/ on sys.path)
from hopen import panes, palette, places, quickopen, ui
from hopen.palette import agents, files, git, herdspace


class OpenPlaceTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        env = mock.patch.dict(os.environ, {"XDG_CACHE_HOME": ""})
        env.start()
        self.addCleanup(env.stop)
        self.ctx = palette.Context(self.home, "hopen", self.home, panes.Place("w1:p1", "w1", "w1:t1"))
        self.shown, self.opened = [], []

    def open(self, answer, popup=False, use_popup=True, **kwargs):
        def choose(prompt, items, **kw):
            self.shown.append([row.split("\t")[0] for row in items.split("\n")])
            return answer
        with mock.patch.object(ui, "choose", choose), mock.patch.object(panes, "in_popup", lambda: use_popup), \
                mock.patch.object(panes, "run_at", lambda place, default, label, folder, command="":
                                  self.opened.append((place.where, default, label, folder, command))):
            return palette.open_place(self.ctx, "edit", "edit", "/work", "nvim .", popup=popup, **kwargs)

    def test_a_pane_on_the_right_comes_first(self):
        self.open("right")
        self.assertEqual(self.shown[0], ["right", "left", "down", "up", "tab"])
        self.assertEqual(self.opened, [("right", "right", "edit", "/work", "nvim .")])

    def test_every_side_and_the_tab(self):
        for side in ("left", "down", "up", "tab"):
            self.ctx.place.where = ""
            self.opened = []
            self.open(side)
            self.assertEqual(self.opened[0][:2], (side, side))

    def test_the_default_comes_first_the_first_time(self):
        self.open("down", default="down")
        self.assertEqual(self.shown[0][0], "down")

    def test_the_last_place_comes_first(self):
        self.open("left")
        self.ctx.place.where = ""
        self.open("left")
        self.assertEqual(self.shown[1][0], "left")

    def test_esc_goes_back(self):
        self.assertEqual(self.open(""), palette.BACK)
        self.assertEqual(self.opened, [])

    def test_popup_only_when_asked_and_in_a_popup(self):
        self.open("popup", popup=True)
        self.assertIn("popup", self.shown[0])
        self.assertEqual(self.opened[0][:2], ("", "here"))
        self.ctx.place.where = ""
        self.open("right", popup=True, use_popup=False)
        self.assertNotIn("popup", self.shown[1])
        self.ctx.place.where = ""
        self.open("right")
        self.assertNotIn("popup", self.shown[2])

    def test_a_key_of_the_palette_skips_the_menu(self):
        self.ctx.place.where = "up"
        self.open("right")
        self.assertEqual(self.shown, [])
        self.assertEqual(self.opened[0][0], "up")

    def test_outside_herdr_no_menu(self):
        self.ctx.place = panes.Place()
        self.open("right")
        self.assertEqual(self.shown, [])


class ActionsTest(unittest.TestCase):
    """Each action that opened a new tab now asks where."""

    def setUp(self):
        self.ctx = palette.Context("/work", "hopen", tempfile.mkdtemp(), panes.Place("w1:p1", "w1", "w1:t1"))
        self.calls = []
        for module in (files, git, herdspace, agents):
            patch = mock.patch.object(module, "open_place", lambda ctx, name, *a, **k: self.calls.append(name) or 0)
            patch.start()
            self.addCleanup(patch.stop)

    def test_the_actions(self):
        files.edit(self.ctx, "edit")
        git.ACTIONS["git-tab"](self.ctx, "git-tab")
        agents.start(self.ctx, "start:claude")
        with mock.patch.object(herdspace.core, "run", lambda *a, **k: None), \
                mock.patch.object(herdspace, "choose", lambda *a: "herdr"):
            herdspace.update(self.ctx, "hs-update")
            herdspace.keys(self.ctx, "hs-keys")
        self.assertEqual(self.calls, ["edit", "lazygit", "agent", "hs-update", "hs-keys"])


class KeysTest(unittest.TestCase):
    def test_alt_keys_choose_left_and_above(self):
        for keys in (palette.KEYS, quickopen.KEYS):
            self.assertEqual(keys["alt-v"], "left")
            self.assertEqual(keys["alt-s"], "up")
        self.assertIn("alt-v", quickopen.EXPECT)
        self.assertIn("ctrl-e", quickopen.EXPECT)

    def test_the_rows_of_the_places(self):
        self.assertEqual([row[0] for row in places.PLACES], ["popup", "right", "left", "down", "up", "tab"])


if __name__ == "__main__":
    unittest.main()
