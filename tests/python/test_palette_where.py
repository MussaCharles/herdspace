"""The menu "Where?" of the palette: where a live program, for example btop,
opens. Herdr is not called: the pane functions are replaced."""
import os
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib/ on sys.path)
from hopen import panes, palette, ui


class WhereTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        env = mock.patch.dict(os.environ, {"XDG_CACHE_HOME": ""})
        env.start()
        self.addCleanup(env.stop)
        self.ctx = palette.Context(self.home, "hopen", self.home, panes.Place("w1:p1", "w1", "w1:t1"))
        self.shown = []

    def pick(self, answer):
        def choose(prompt, items, **kwargs):
            self.shown.append(items.split("\n"))
            if answer is None:
                raise ui.NoItem("none")
            return answer
        return mock.patch.object(ui, "choose", choose)

    def run_tool(self, answer, popup=True):
        with self.pick(answer), mock.patch.object(panes, "in_popup", lambda: popup), \
                mock.patch.object(panes, "run_at") as run_at, \
                mock.patch.object(palette.core, "run") as run, \
                mock.patch.object(palette, "then_wait", lambda *a: 0):
            result = palette.run_tool(self.ctx, "btop", "btop")
        return result, run_at, run

    def test_the_menu_has_every_place(self):
        self.run_tool("popup")
        keys = [row.split("\t")[0] for row in self.shown[0]]
        self.assertEqual(keys, ["popup", "right", "left", "down", "up", "tab"])

    def test_popup_runs_in_the_popup(self):
        result, run_at, run = self.run_tool("popup")
        run_at.assert_not_called()
        self.assertEqual(run.call_args[0][0], ["bash", "-c", "btop"])
        self.assertEqual(result, 0)

    def test_a_side_opens_a_new_pane(self):
        for side in ("right", "left", "down", "up", "tab"):
            self.ctx.place.where = ""
            _, run_at, run = self.run_tool(side)
            run.assert_not_called()
            self.assertEqual(run_at.call_args[0][0].where, side)

    def test_esc_goes_back_to_the_palette(self):
        result, run_at, run = self.run_tool("")
        self.assertEqual(result, palette.BACK)
        run_at.assert_not_called()
        run.assert_not_called()

    def test_the_last_place_comes_first(self):
        self.run_tool("left")
        self.ctx.place.where = ""
        self.run_tool("down")
        self.assertEqual(self.shown[1][0].split("\t")[0], "left")
        self.assertEqual(palette.last_places(palette.places_file(self.home)), {"btop": "down"})

    def test_a_key_of_the_palette_skips_the_menu(self):
        self.ctx.place.where = "right"
        _, run_at, _ = self.run_tool("popup")
        self.assertEqual(self.shown, [])
        self.assertEqual(run_at.call_args[0][0].where, "right")

    def test_outside_a_popup_no_menu(self):
        _, run_at, _ = self.run_tool("popup", popup=False)
        self.assertEqual(self.shown, [])
        run_at.assert_called_once()

    def test_a_broken_places_file_is_skipped(self):
        path = palette.places_file(self.home)
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as f:
            f.write("junk\nbtop\tnowhere\n")
        self.assertEqual(palette.last_places(path), {})


class SplitSideTest(unittest.TestCase):
    def split(self, side):
        calls = []
        with mock.patch.object(panes, "herdr_json", lambda field, *a: calls.append(list(a)) or "w1:p9"), \
                mock.patch.object(panes, "herdr_run", lambda *a: calls.append(list(a)) or 0):
            panes.split_run(panes.Place("w1:p1", "w1", "w1:t1"), side, "/work")
        return calls

    def test_right_and_down_need_no_swap(self):
        for side in ("right", "down"):
            calls = self.split(side)
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][calls[0].index("--direction") + 1], side)

    def test_left_and_up_split_and_swap(self):
        for side, split in (("left", "right"), ("up", "down")):
            calls = self.split(side)
            self.assertEqual(calls[0][calls[0].index("--direction") + 1], split)
            # The new pane is the source, so that the focus stays on it.
            self.assertEqual(calls[1], ["pane", "swap", "--source-pane", "w1:p9", "--target-pane", "w1:p1"])

    def test_the_numbered_menu_takes_left_and_up(self):
        ctx = palette.Context("/", "hopen", tempfile.mkdtemp(), panes.Place("w1:p1", "w1", "w1:t1"))
        ctx.add("system-btop", "System", "Open btop")
        with mock.patch.object(ui, "has_fzf", lambda: False), mock.patch("sys.stderr"):
            for word in ("left", "up"):
                self.assertEqual(palette.menu(ctx, "/nonexistent", read=lambda: f"system-btop {word}"),
                                 ("system-btop", word))


if __name__ == "__main__":
    unittest.main()
