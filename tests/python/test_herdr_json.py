"""Tests of tests/herdr_json.py, the reader of the JSON of herdr for verify-server.sh."""
import json
import subprocess
import sys
import unittest

from helpers import ROOT

DATA = {"result": {
    "layout": {"focused_pane_id": "p2"},
    "workspaces": [{"label": "one", "workspace_id": "w1"}, {"label": "two", "workspace_id": "w2"}],
    "panes": [
        {"pane_id": "p1", "tab_id": "t1", "label": "b", "cwd": "/x/hb-set/web"},
        {"pane_id": "p2", "tab_id": "t1"},
        {"pane_id": "p3", "tab_id": "t2", "label": "git"},
    ],
}}


def read(*args):
    result = subprocess.run([sys.executable, "-I", str(ROOT / "tests" / "herdr_json.py"), *args],
                            input=json.dumps(DATA), capture_output=True, text=True)
    return result.stdout


class HerdrJsonTest(unittest.TestCase):
    def test_a_field(self):
        self.assertEqual(read("result.layout.focused_pane_id"), "p2\n")

    def test_a_list_field_is_joined_by_commas(self):
        self.assertEqual(read("result.workspaces[].label"), "one,two\n")

    def test_a_missing_label_is_empty_and_can_have_a_default(self):
        self.assertEqual(read("result.panes[].label"), "b,,git\n")
        self.assertEqual(read("result.panes[].label", "--sort", "--default", "-"), "-,b,git\n")

    def test_filters(self):
        self.assertEqual(read("result.panes[tab_id=t1][pane_id!=p1].pane_id", "--last"), "p2\n")
        self.assertEqual(read("result.panes[cwd$=/hb-set/web].pane_id", "--first"), "p1\n")
        self.assertEqual(read("result.workspaces[label=two].workspace_id", "--first"), "w2\n")

    def test_count_lines_and_join(self):
        self.assertEqual(read("result.panes[tab_id=t1].pane_id", "--count"), "2\n")
        self.assertEqual(read("result.panes[].pane_id", "--lines"), "p1\np2\np3\n")
        self.assertEqual(read("result.panes[].pane_id", "--join", " "), "p1 p2 p3\n")

    def test_no_match_gives_an_empty_line(self):
        self.assertEqual(read("result.panes[label=none].pane_id", "--first"), "\n")


if __name__ == "__main__":
    unittest.main()
