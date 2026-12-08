"""The icons of the workspaces: how a workspace opened (a herdspace.toml list,
a VS Code workspace file, or one folder), the icon that a project sets, the
name of a workspace with an icon in every lookup by name, and the places that
show the icons. Herdr is a stub that keeps the labels that it is given."""
import contextlib
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib/ on sys.path)

from hopen import convert, icons, lists, main, opening, quickopen, sessions
from hopen.palette import projects as palette_projects

STUB = f"""#!{sys.executable}
import json, os, sys
args = sys.argv[1:]
state = os.environ["WORKSPACES"]
rows = [line.rstrip("\\n").split("\\t", 1) for line in open(state, encoding="utf-8")] if os.path.exists(state) else []
if args[:2] == ["workspace", "list"]:
    print(json.dumps({{"result": {{"type": "workspace_list", "workspaces": [{{"workspace_id": i, "label": l}} for i, l in rows]}}}}))
elif args[:2] == ["workspace", "create"]:
    label = args[args.index("--label") + 1]
    wid = "w%d" % (len(rows) + 1)
    with open(state, "a", encoding="utf-8") as f:
        f.write(wid + "\\t" + label + "\\n")
    print(json.dumps({{"result": {{"workspace": {{"workspace_id": wid}}, "root_pane": {{"pane_id": wid + ":p1"}}}}}}))
elif args[:2] == ["tab", "create"]:
    print(json.dumps({{"result": {{"root_pane": {{"pane_id": "t1"}}}}}}))
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = pathlib.Path(self.tmp.name).resolve()
        stub = self.home / "bin"
        stub.mkdir()
        (stub / "herdr").write_text(STUB)
        (stub / "herdr").chmod(0o755)
        self.state = self.home / "workspaces.tsv"
        env = {"PATH": f"{stub}:{os.environ['PATH']}", "WORKSPACES": str(self.state), "HOPEN_GUARD_SECONDS": "0",
               "HOPEN_ICONS": "on", "XDG_STATE_HOME": str(self.home / "state"),
               "XDG_CONFIG_HOME": str(self.home / "config"), "HOPEN_TEMPLATES": str(self.home / "templates")}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        for name in [n for n in os.environ if n.startswith("HERDR_")]:
            patcher2 = mock.patch.dict(os.environ)
            patcher2.start()
            self.addCleanup(patcher2.stop)
            del os.environ[name]
        (self.home / "templates").mkdir()
        self.addCleanup(self.tmp.cleanup)
        for name in ("api", "web"):
            (self.home / "w" / name).mkdir(parents=True)

    def labels(self):
        if not self.state.exists():
            return []
        return [line.rstrip("\n").split("\t", 1)[1] for line in self.state.read_text(encoding="utf-8").splitlines()]

    def open(self, path, session, folder=""):
        run = sessions.Run(str(self.home), session, str(path) if path else "", str(folder), "", True)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            run.prepare_session()
        return run, err.getvalue()

    def toml(self, text):
        path = self.home / "w" / "herdspace.toml"
        path.write_text(text, encoding="utf-8")
        return path

    def code(self, data):
        path = self.home / "w" / "w.code-workspace"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path


class IconTest(unittest.TestCase):
    def test_each_way_to_open_has_its_own_icon(self):
        kinds = ("list", "workspace", "folder")
        glyphs = [icons.workspace_icon(kind)[0] for kind in kinds]
        self.assertEqual(len(set(glyphs)), 3)
        self.assertTrue(all(len(glyph) == 1 for glyph in glyphs))
        self.assertEqual(icons.workspace_icon("anything"), icons.workspace_icon("folder"))
        self.assertEqual([icons.workspace_kind(p) for p in ("/a/herdspace.toml", "/a/x.code-workspace", "", None)],
                         ["list", "workspace", "folder", "folder"])

    def test_the_icon_of_a_list_file_is_the_icon_of_its_workspaces(self):
        self.assertEqual(icons.file_icon("herdspace.toml")[0], icons.workspace_icon("list")[0])
        self.assertEqual(icons.file_icon("x.code-workspace")[0], icons.workspace_icon("workspace")[0])
        self.assertEqual(icons.file_icon("x.code-workspace")[1], icons.workspace_icon("workspace")[1])

    def test_each_icon_has_a_family_with_a_color(self):
        for kind in ("list", "workspace", "folder"):
            self.assertIn(icons.workspace_icon(kind)[1], icons.FAMILIES)

    def test_what_counts_as_an_own_icon(self):
        good = ["\ue70c", "\U0001F680", "\u2764\ufe0f", "\uf121"]
        for value in good:
            self.assertEqual(icons.own_icon(value), value, repr(value))
        self.assertEqual(icons.own_icon(" \ue70c "), "\ue70c")
        self.assertEqual(icons.own_icon("none"), "")
        self.assertEqual(icons.own_icon("NONE"), "")
        for value in ("", "a", "ab", "1", "api", "a b", "\x1b", "\ue70c\ue70c\ue70c\ue70c\ue70c", "\u202e", None, 3, ["x"]):
            self.assertIsNone(icons.own_icon(value), repr(value))

    def test_the_name_has_no_icon_after_strip_label(self):
        for icon in ("\uebd2", "\ue70c", "\ue5ff", "\U0001F680", "\u2764\ufe0f"):
            self.assertEqual(icons.strip_label(f"{icon} api"), "api")
            self.assertEqual(icons.strip_label(f"{icon} my api"), "my api")
        for name in ("api", "a b", "1 x", "# x", "- x", "x y z", "", "\ue70c", "\ue70c "):
            self.assertEqual(icons.strip_label(name), name, repr(name))

    def test_label_with_icon_follows_the_setting(self):
        with mock.patch.dict(os.environ, {"HOPEN_ICONS": "on"}):
            self.assertEqual(icons.label_with_icon("/h", "list", "api"), f"{icons.LIST} api")
            self.assertEqual(icons.label_with_icon("/h", "list", "api", "\U0001F680"), "\U0001F680 api")
            self.assertEqual(icons.label_with_icon("/h", "list", "api", ""), "api")
        with mock.patch.dict(os.environ, {"HOPEN_ICONS": "off"}):
            self.assertEqual(icons.label_with_icon("/h", "list", "api", "\U0001F680"), "api")


class ListTest(Base):
    def items(self, path):
        return [line.split("\x1e") for line in lists.read_list(str(path), "items")]

    def test_a_herdspace_toml_gives_an_icon_line_before_each_project(self):
        path = self.toml('icon = "\\U0001F3E0"\n[[project]]\nname = "api"\npath = "api"\nicon = "\\ue70c"\n'
                         '[[project]]\nname = "web"\npath = "web"\nicon = "none"\n[[project]]\nname = "x"\npath = "api"\n')
        got = [(f[0], f[1], f[4] if f[0] == "I" else "") for f in self.items(path)]
        self.assertEqual(got, [("I", "w", "\U0001F3E0"), ("R", "w", ""), ("I", "api", "\ue70c"), ("P", "api", ""),
                               ("I", "web", "none"), ("P", "web", ""), ("P", "x", "")])

    def test_a_code_workspace_file_sets_the_icons_in_hopen_icon(self):
        path = self.code({"folders": [{"path": "api"}, {"path": "web"}],
                          "settings": {"hopen.icon": {"api": "\U0001F680", "web": "none", "w": "\ue70c"}}})
        got = [(f[0], f[1], f[4] if f[0] == "I" else "") for f in self.items(path)]
        self.assertEqual(got, [("I", "w", "\ue70c"), ("R", "w", ""), ("I", "api", "\U0001F680"), ("P", "api", ""),
                               ("I", "web", "none"), ("P", "web", "")])

    def test_a_list_with_no_icon_has_no_icon_line(self):
        path = self.toml('[[project]]\nname = "api"\npath = "api"\n')
        self.assertNotIn("I", [f[0] for f in self.items(path)])

    def test_an_icon_that_is_not_an_icon_warns_and_uses_the_default(self):
        path = self.toml('[[project]]\nname = "api"\npath = "api"\nicon = "api"\n[[project]]\nname = "web"\npath = "web"\nicon = 3\n')
        items = self.items(path)
        self.assertNotIn("I", [f[0] for f in items])
        self.assertEqual(len([f for f in items if f[0] == "W"]), 2)
        self.assertIn("the icon must be one symbol or glyph", items[0][1] + items[1][1])

    def test_a_hopen_icon_that_is_not_a_map_warns(self):
        path = self.code({"folders": [{"path": "api"}], "settings": {"hopen.icon": ["x"]}})
        self.assertTrue([f for f in self.items(path) if f[0] == "W"])

    def test_a_control_character_cannot_come_through_an_icon(self):
        path = self.toml('[[project]]\nname = "api"\npath = "api"\nicon = "\\u001b[31m"\n')
        self.assertNotIn("I", [f[0] for f in self.items(path)])

    def test_convert_keeps_the_icons(self):
        path = self.code({"folders": [{"path": "api"}, {"path": "web"}], "settings": {"hopen.icon": {"api": "\U0001F680", "w": "none"}}})
        text = convert.toml_text(str(path), str(self.home / "w" / "herdspace.toml"), str(self.home),
                                 lists.read_list(str(path), "items"))
        self.assertIn('icon = "\U0001F680"', text)
        self.assertIn('icon = "none"', text)
        again = self.toml(text)
        got = [(f[1], f[4]) for f in self.items(again) if f[0] == "I"]
        self.assertEqual(got, [("w", "none"), ("api", "\U0001F680")])


class WorkspaceTest(Base):
    def test_a_project_of_a_herdspace_toml_gets_the_icon_of_a_list(self):
        path = self.toml('[[project]]\nname = "api"\npath = "api"\n')
        self.open(path, "w")
        self.assertEqual(self.labels(), [f"{icons.LIST} w", f"{icons.LIST} api"])

    def test_a_project_of_a_code_workspace_file_gets_the_icon_of_a_workspace(self):
        path = self.code({"folders": [{"path": "api"}]})
        self.open(path, "w")
        self.assertEqual(self.labels(), [f"{icons.WORKSPACE} w", f"{icons.WORKSPACE} api"])

    def test_one_folder_gets_the_icon_of_a_folder(self):
        run, _ = self.open("", "api", folder=self.home / "w" / "api")
        self.assertEqual(self.labels(), [f"{icons.FOLDER} api"])

    def test_the_icon_that_a_project_sets_wins_and_none_shows_the_name_only(self):
        path = self.toml('parent_workspace = false\n[[project]]\nname = "api"\npath = "api"\nicon = "\\U0001F680"\n'
                         '[[project]]\nname = "web"\npath = "web"\nicon = "none"\n')
        self.open(path, "w")
        self.assertEqual(self.labels(), ["\U0001F680 api", "web"])

    def test_with_the_icons_off_the_names_are_plain(self):
        path = self.toml('[[project]]\nname = "api"\npath = "api"\nicon = "\\U0001F680"\n')
        with mock.patch.dict(os.environ, {"HOPEN_ICONS": "off"}):
            self.open(path, "w")
        self.assertEqual(self.labels(), ["w", "api"])

    def test_a_second_run_finds_each_workspace_by_its_name_and_adds_none(self):
        path = self.toml('[[project]]\nname = "api"\npath = "api"\n[[project]]\nname = "web"\npath = "web"\nicon = "\\U0001F680"\n')
        self.open(path, "w")
        before = self.labels()
        self.assertEqual(len(before), 3)
        run, _ = self.open(path, "w")
        self.assertEqual(self.labels(), before, "no second copy")
        self.assertEqual([name for name, _ in run.workspaces()], ["w", "api", "web"])

    def test_a_workspace_with_no_icon_from_an_older_run_is_found_when_the_icons_are_on(self):
        path = self.toml('[[project]]\nname = "api"\npath = "api"\n')
        with mock.patch.dict(os.environ, {"HOPEN_ICONS": "off"}):
            self.open(path, "w")
        self.assertEqual(self.labels(), ["w", "api"])
        self.open(path, "w")
        self.assertEqual(self.labels(), ["w", "api"])

    def test_the_state_file_keeps_the_name_with_no_icon(self):
        (self.home / "templates" / "two.layout").write_text("# two: two panes\nmain - - - -\nside main right 0.4 echo side\n")
        path = self.toml('[[project]]\nname = "api"\npath = "api"\ntemplate = "two"\n')
        run, _ = self.open(path, "w")
        text = pathlib.Path(run.state_file()).read_text(encoding="utf-8")
        self.assertTrue(text.startswith("api\t"), text)

    def test_restart_finds_the_workspace_of_a_label_with_an_icon(self):
        path = self.toml('[[project]]\nname = "api"\npath = "api"\ntemplate = "two"\n')
        (self.home / "templates" / "two.layout").write_text("# two: two panes\nmain - - - -\nside main right 0.4 echo side\n")
        run, _ = self.open(path, "w")
        calls = []
        with mock.patch.object(sessions.Run, "panes_of", lambda self, ws: calls.append(ws) or []):
            run.restart_programs()
        self.assertEqual(calls, ["w2"], "the workspace api has the id w2, although its label has an icon")

    def test_opening_finds_a_workspace_by_name_when_its_label_has_an_icon(self):
        from hopen import panes
        folder = self.home / "w" / "api"
        answers = {("pane", "list"): {"result": {"panes": [
            {"pane_id": "a:p1", "workspace_id": "a", "cwd": str(folder)},
            {"pane_id": "b:p1", "workspace_id": "b", "cwd": str(folder)}]}},
            ("workspace", "list"): {"result": {"workspaces": [
                {"label": "other", "workspace_id": "a"}, {"label": f"{icons.FOLDER} api", "workspace_id": "b"}]}}}
        with mock.patch.object(panes, "herdr", lambda *a: json.dumps(answers[a[:2]])):
            self.assertEqual(opening.workspace_with(panes, str(folder)), "b")
            self.assertEqual(opening.workspaces(panes), [("other", "a"), ("api", "b")])

    def test_a_new_folder_gets_the_icon_of_a_folder(self):
        from hopen import panes, treepane
        folder = self.home / "w" / "api"
        calls = []

        def herdr(*args):
            calls.append(args)
            if args[:2] == ("workspace", "create"):
                return json.dumps({"result": {"workspace": {"workspace_id": "w9"}, "root_pane": {"pane_id": "w9:p1"},
                                              "tab": {"tab_id": "t"}}})
            return json.dumps({"result": {"panes": []}})

        with mock.patch.object(panes, "herdr", herdr), mock.patch.object(treepane, "start", lambda *a: "x"), \
                mock.patch.object(panes, "focus_pane", lambda pane: True):
            opening.open_folder(panes.Place("w1:p1", "w1", "t"), str(folder), str(self.home), "hopen")
        create = next(c for c in calls if c[:2] == ("workspace", "create"))
        self.assertEqual(create[create.index("--label") + 1], f"{icons.FOLDER} api")


class ShowTest(Base):
    def test_the_list_of_lists_shows_the_icon_of_each_list(self):
        (self.home / "one").mkdir()
        (self.home / "one" / "herdspace.toml").write_text('[[project]]\nname = "a"\npath = "."\n')
        (self.home / "two.code-workspace").write_text(json.dumps({"folders": [{"path": "w/api"}]}))
        run = sessions.Run(str(self.home))
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(sessions.Run, "session_answers", lambda self: False):
            sessions.show_lists(run)
        lines = out.getvalue().splitlines()
        rows = {line.split()[1]: line.split()[0] for line in lines[1:]}
        self.assertEqual(rows, {"one": icons.LIST, "two": icons.WORKSPACE})
        with mock.patch.dict(os.environ, {"HOPEN_ICONS": "off"}), contextlib.redirect_stdout(io.StringIO()) as plain, \
                mock.patch.object(sessions.Run, "session_answers", lambda self: False):
            sessions.show_lists(run)
        self.assertFalse(any(ch in plain.getvalue() for ch in (icons.LIST, icons.WORKSPACE)))

    def test_the_palette_shows_the_icon_in_the_rows_of_the_lists(self):
        (self.home / "one").mkdir()
        (self.home / "one" / "herdspace.toml").write_text('[[project]]\nname = "a"\npath = "."\n')
        from hopen import panes
        from hopen.palette import Context
        ctx = Context(str(self.home), "hopen", str(self.home), panes.Place())
        palette_projects.items(ctx)
        row = next(item for item in ctx.items if item[0] == "open:one")
        self.assertIn(f"Open the list {icons.LIST} one", row[2])
        with mock.patch.dict(os.environ, {"HOPEN_ICONS": "off"}):
            ctx = Context(str(self.home), "hopen", str(self.home), panes.Place())
            palette_projects.items(ctx)
        self.assertIn("Open the list one", next(item for item in ctx.items if item[0] == "open:one")[2])

    def test_quick_open_and_the_picker_show_the_icon_of_a_list_file(self):
        from hopen import opener
        (self.home / "w" / "herdspace.toml").write_text("")
        (self.home / "w" / "x.code-workspace").write_text("{}")
        screen = opener.Opener(str(self.home / "w"), str(self.home), fd_out=os.open(os.devnull, os.O_WRONLY))
        screen.rows, screen.cols, screen.height = 14, 70, 12
        self.addCleanup(screen.reader.close)
        seen = {}
        for row in screen.lines:
            if row.kind == "list":
                seen[row.name] = icons.icon(row.name, False)[0]
        self.assertEqual(seen, {"herdspace.toml": icons.LIST, "x.code-workspace": icons.WORKSPACE})
        shown, extra, _ = quickopen.with_icons(str(self.home), lambda p: p)
        plain = lambda text: __import__("re").sub(r"\033\[[0-9;]*m", "", text)  # noqa: E731
        self.assertTrue(plain(shown("herdspace.toml")).startswith(icons.LIST))
        self.assertTrue(plain(shown("a/x.code-workspace")).startswith(icons.WORKSPACE))


if __name__ == "__main__":
    unittest.main()
