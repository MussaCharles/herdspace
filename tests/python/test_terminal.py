"""hopen --terminal: show, hide, and open the terminal below the editor, with a
fake Herdr that keeps its tabs and panes in memory."""
import os
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib/ on sys.path)
from hopen import completion, core, panes, terminal
from hopen.palette import layout as palette_layout


class FakeHerdr:
    """Tabs of panes, from top to bottom, each with a height."""

    def __init__(self):
        self.tabs = {"w1:t1": [["w1:p1", 28], ["w1:p2", 40]]}
        self.next_pane, self.next_tab = 3, 2
        self.calls, self.focus = [], ""

    def where(self, pane):
        for tab, rows in self.tabs.items():
            for i, row in enumerate(rows):
                if row[0] == pane:
                    return tab, i
        return None, None

    def take(self, pane):
        tab, i = self.where(pane)
        self.tabs[tab].pop(i)
        if not self.tabs[tab]:
            del self.tabs[tab]

    def put(self, pane, tab, target, ratio):
        rows = self.tabs[tab]
        i = next((n for n, row in enumerate(rows) if row[0] == target), 0)
        total = rows[i][1]
        rows[i][1] = round(total * ratio)
        rows.insert(i + 1, [pane, total - rows[i][1]])

    def opt(self, args, name):
        return args[args.index(name) + 1] if name in args else ""

    def __call__(self, *args):
        args = list(args)
        self.calls.append(args)
        verb = args[:2]
        if verb == ["pane", "get"]:
            tab, _ = self.where(args[2])
            return {"pane": {"pane_id": args[2], "tab_id": tab}} if tab else None
        if verb == ["pane", "list"]:
            return {"panes": [{"pane_id": p, "tab_id": t} for t, rows in self.tabs.items() for p, _ in rows]}
        if verb == ["pane", "layout"]:
            tab, _ = self.where(self.opt(args, "--pane"))
            return {"layout": {"panes": [{"pane_id": p, "rect": {"height": h}} for p, h in self.tabs[tab]]}}
        if verb == ["pane", "neighbor"]:
            tab, i = self.where(self.opt(args, "--pane"))
            return {"neighbor": {"neighbor_pane_id": self.tabs[tab][i - 1][0] if i else ""}}
        if verb == ["pane", "split"]:
            pane = f"w1:p{self.next_pane}"
            self.next_pane += 1
            tab, _ = self.where(args[2])
            self.put(pane, tab, args[2], float(self.opt(args, "--ratio")))
            self.focus = pane
            return {"pane": {"pane_id": pane}}
        if verb == ["pane", "move"]:
            pane = args[2]
            if "--new-tab" in args:
                self.take(pane)
                tab = f"w1:t{self.next_tab}"
                self.next_tab += 1
                self.tabs[tab] = [[pane, 40]]
                return {"created_tab": {"tab_id": tab}}
            tab = self.opt(args, "--tab")
            if tab not in self.tabs:
                return None
            self.take(pane)
            self.put(pane, tab, self.opt(args, "--target-pane") or self.tabs[tab][0][0], float(self.opt(args, "--ratio")))
            self.focus = pane
            return {"changed": True}
        raise AssertionError(f"unexpected Herdr call: {args}")


class TerminalTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.herdr = FakeHerdr()
        patches = [mock.patch.object(terminal, "call", self.herdr),
                   mock.patch.object(terminal, "notify", lambda text: self.notes.append(text)),
                   mock.patch.dict(os.environ, {"HERDR_SOCKET_PATH": "/run/herdr.sock", "XDG_STATE_HOME": ""})]
        self.notes = []
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def press(self, pane="w1:p1", tab="w1:t1"):
        return terminal.toggle(self.home, panes.Place(pane, "w1", tab), "/work")

    def panes_of(self, tab):
        return [p for p, _ in self.herdr.tabs.get(tab, [])]

    def test_first_press_splits_down_in_the_folder(self):
        self.assertEqual(self.press(), 0)
        self.assertEqual(self.panes_of("w1:t1"), ["w1:p1", "w1:p3", "w1:p2"])
        split = self.herdr.calls[-1]
        self.assertEqual(split[:3], ["pane", "split", "w1:p1"])
        self.assertIn("--focus", split)
        self.assertEqual(split[split.index("--cwd") + 1], "/work")
        self.assertEqual(split[split.index("--direction") + 1], "down")

    def test_second_press_hides_it_and_keeps_the_other_panes(self):
        self.press()
        self.assertEqual(self.press(pane="w1:p3"), 0)
        self.assertEqual(self.panes_of("w1:t1"), ["w1:p1", "w1:p2"])
        self.assertEqual(self.panes_of("w1:t2"), ["w1:p3"])
        move = self.herdr.calls[-1]
        self.assertIn("--no-focus", move)
        self.assertEqual(move[move.index("--label") + 1], "terminal")

    def test_hide_works_from_another_pane_of_the_tab(self):
        self.press()
        self.press(pane="w1:p2")
        self.assertEqual(self.panes_of("w1:t2"), ["w1:p3"])

    def test_third_press_shows_the_same_pane_below_the_same_pane(self):
        self.press()
        self.press(pane="w1:p3")
        self.assertEqual(self.press(pane="w1:p2"), 0)
        self.assertEqual(self.panes_of("w1:t1"), ["w1:p1", "w1:p3", "w1:p2"])
        self.assertNotIn("w1:t2", self.herdr.tabs)
        move = self.herdr.calls[-1]
        self.assertEqual(move[move.index("--target-pane") + 1], "w1:p1")
        self.assertEqual(self.herdr.focus, "w1:p3")

    def test_the_height_comes_back(self):
        self.press()
        # The person makes the terminal taller: 10 rows for the editor, 18 for it.
        self.herdr.tabs["w1:t1"][0][1], self.herdr.tabs["w1:t1"][1][1] = 10, 18
        self.press(pane="w1:p3")
        self.press()
        move = self.herdr.calls[-1]
        self.assertEqual(move[move.index("--ratio") + 1], "0.36")

    def test_press_in_the_terminal_tab_shows_it_in_its_own_tab(self):
        self.press()
        self.press(pane="w1:p3")
        self.assertEqual(self.press(pane="w1:p3", tab="w1:t2"), 0)
        self.assertEqual(self.panes_of("w1:t1"), ["w1:p1", "w1:p3", "w1:p2"])

    def test_a_closed_terminal_gives_a_new_one(self):
        self.press()
        self.herdr.take("w1:p3")
        self.press()
        self.assertIn("w1:p4", self.panes_of("w1:t1"))

    def test_the_pane_above_is_gone_so_it_goes_below_the_current_pane(self):
        self.press()
        self.press(pane="w1:p3")
        self.herdr.take("w1:p1")
        self.assertEqual(self.press(pane="w1:p2"), 0)
        self.assertEqual(self.panes_of("w1:t1"), ["w1:p2", "w1:p3"])

    def test_the_only_pane_stays(self):
        self.herdr.tabs = {"w1:t1": [["w1:p1", 40]]}
        self.herdr.next_pane = 2
        self.press()
        self.herdr.take("w1:p1")
        self.assertEqual(self.press(pane="w1:p2"), 1)
        self.assertEqual(self.panes_of("w1:t1"), ["w1:p2"])
        self.assertTrue(self.notes)

    def test_each_tab_has_its_own_terminal(self):
        self.herdr.tabs["w1:t9"] = [["w1:p9", 40]]
        self.press()
        self.press(pane="w1:p9", tab="w1:t9")
        self.assertEqual(len(self.panes_of("w1:t9")), 2)
        self.assertEqual(len(self.panes_of("w1:t1")), 3)

    def test_another_session_does_not_reuse_the_pane(self):
        self.press()
        self.press(pane="w1:p3")
        with mock.patch.dict(os.environ, {"HERDR_SOCKET_PATH": "/run/other.sock"}):
            self.press()
        # The other session splits its own pane, and leaves the hidden one.
        self.assertEqual(self.panes_of("w1:t2"), ["w1:p3"])

    def test_outside_herdr_it_fails(self):
        with self.assertRaises(core.Fail):
            terminal.toggle(self.home, panes.Place(), "/work")

    def test_a_broken_state_line_is_skipped(self):
        path = terminal.state_file(self.home)
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as f:
            f.write("junk\n")
        self.assertEqual(self.press(), 0)
        self.assertEqual(len(terminal.read_state(path)), 1)


class WiringTest(unittest.TestCase):
    def test_palette_action(self):
        self.assertIn("terminal", palette_layout.ACTIONS)

    def test_completion(self):
        for shell in ("zsh", "bash"):
            self.assertIn("--terminal", completion.completion_script(shell))

    def test_option_without_herdr(self):
        out = helpers.launch("--terminal", home=tempfile.mkdtemp())
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("Herdr", out.stdout + out.stderr)


if __name__ == "__main__":
    unittest.main()
