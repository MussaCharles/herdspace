"""Symbols, go to symbol, the outline, and folding: with no language server."""
import contextlib
import io
import os
import re
import shutil
import tempfile
import time
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib on the path)
from hopen import outline, symbols, syntax, viewer
import test_viewer
from test_viewer import PLAIN, screen, write


def scan(text, lang):
    return symbols.scan(text.split("\n"), lang)


def names(result):
    return [(s.name, s.kind, s.parent) for s in result.symbols]


class SymbolsTest(unittest.TestCase):
    def test_python(self):
        r = scan('import os\nX_LIMIT = 3\n\nclass A:\n    """doc\n    def not_here(self): pass\n    """\n\n    def m(self, a,\n          b):\n        if a:\n            return 1\n\n    async def n(self):\n        pass\n\n# def commented(): pass\ndef f():\n    s = "def in_string(): pass"\n    return s\n', "python")
        self.assertEqual([(s.name, s.kind) for s in r.symbols],
                         [("X_LIMIT", "constant"), ("A", "class"), ("m", "method"), ("n", "method"), ("f", "function")])
        self.assertEqual([s.parent for s in r.symbols], [-1, -1, 1, 1, -1], "a method has its class as parent")
        a = r.symbols[1]
        self.assertEqual((a.line, a.end), (3, 14), "the class ends at its last line of text")
        self.assertIn(8, r.folds, "a block of indentation folds, also with a signature on two lines")
        self.assertEqual(r.folds[8], 11)

    def test_go(self):
        r = scan('package main\n\nfunc (s *Server) Run() error {\n\treturn nil\n}\n\nfunc main() {\n}\n\ntype Server struct {\n\tn int\n}\n\ntype Doer interface {\n\tDo()\n}\n\ntype ID string\n\nconst Max = 3\n', "go")
        self.assertEqual([(s.name, s.kind) for s in r.symbols],
                         [("Run", "method"), ("main", "function"), ("Server", "struct"), ("Doer", "interface"),
                          ("ID", "type"), ("Max", "constant")])
        self.assertEqual(r.folds[2], 4)

    def test_rust(self):
        r = scan('use std::fmt;\n\npub struct Point {\n    x: i32,\n}\n\nimpl Point {\n    pub fn new() -> Self {\n        Point { x: 0 }\n    }\n    pub async fn run(&self) {}\n}\n\ntrait Shape {\n    fn area(&self) -> f64;\n}\n\nenum Kind { A, B }\n\nfn main() {\n    // fn nope() {}\n}\n', "rust")
        self.assertEqual([(s.name, s.kind) for s in r.symbols],
                         [("Point", "struct"), ("Point", "module"), ("new", "method"), ("run", "method"),
                          ("Shape", "interface"), ("area", "method"), ("Kind", "enum"), ("main", "function")])
        self.assertEqual(r.symbols[2].parent, 1, "a method shows under its impl")

    def test_javascript_and_typescript(self):
        r = scan('export class Box {\n  constructor(a) {\n    this.a = a;\n  }\n  async load(x) {\n    if (x) {\n      return 1;\n    }\n  }\n}\n\nexport function plain() {}\nexport const arrow = async (a) => {\n  return a;\n};\nconst LIMIT = 10;\ninterface Opts {\n  a: number;\n}\ntype Id = string;\nenum Color { Red }\n// function nope() {}\n/*\nfunction hidden() {}\n*/\n', "js")
        self.assertEqual([(s.name, s.kind) for s in r.symbols],
                         [("Box", "class"), ("constructor", "method"), ("load", "method"), ("plain", "function"),
                          ("arrow", "function"), ("LIMIT", "constant"), ("Opts", "interface"), ("Id", "type"),
                          ("Color", "enum")], "if is not a method, and a comment holds no symbol")
        self.assertEqual(r.symbols[2].parent, 0)

    def test_swift(self):
        r = scan('import UIKit\n\nprotocol Drawable {\n    func draw()\n}\n\nstruct Point {\n    var x: Int\n    init(x: Int) {\n        self.x = x\n    }\n}\n\nclass View: Drawable {\n    func draw() {}\n}\n\nextension View {\n    func more() {}\n}\n\nenum Mode { case a }\n', "swift")
        self.assertEqual([(s.name, s.kind) for s in r.symbols],
                         [("Drawable", "interface"), ("draw", "method"), ("Point", "struct"), ("init", "method"),
                          ("View", "class"), ("draw", "method"), ("View", "module"), ("more", "method"),
                          ("Mode", "enum")])

    def test_markdown_headings_and_a_fence(self):
        r = scan('# One\n\ntext\n\n## Two\n\n```\n# not a heading\n```\n\n# Three\n', "markdown")
        self.assertEqual([(s.name, s.parent) for s in r.symbols], [("One", -1), ("Two", 0), ("Three", -1)])
        self.assertEqual((r.symbols[0].end, r.symbols[1].end), (8, 8), "a section goes on to the next heading")

    def test_yaml_toml_and_json_keep_the_top_two_levels(self):
        r = scan('name: x\nserver:\n  port: 1\n  tls:\n    cert: a\nitems:\n  - a: 1\n', "yaml")
        self.assertEqual([s.name for s in r.symbols], ["name", "server", "port", "tls", "items", "a"],
                         "the third level (cert) is left out")
        r = scan('title = "x"\n[server]\nport = 1\n[server.tls]\ncert = "a"\n[[items]]\n', "toml")
        self.assertEqual([(s.name, s.parent) for s in r.symbols], [("server", -1), ("server.tls", 0), ("items", -1)])
        r = scan('{\n  "a": {\n    "b": {\n      "c": 1\n    }\n  },\n  "d": [1, 2]\n}\n', "json")
        self.assertEqual([s.name for s in r.symbols], ["a", "b", "d"])
        self.assertEqual(r.symbols[1].parent, 0)

    def test_c_family_and_others(self):
        r = scan('#define MAX 3\n\nstruct node {\n    int v;\n};\n\nstatic int add(int a, int b)\n{\n    return a + b;\n}\n\n/* int hidden(void) { } */\nvoid run(void) {\n    if (x) {\n    }\n}\n', "c")
        self.assertEqual([(s.name, s.kind) for s in r.symbols],
                         [("MAX", "constant"), ("node", "struct"), ("add", "function"), ("run", "function")])
        self.assertEqual(r.folds[6], 9, "a brace on its own line belongs to the line above")
        r = scan('class A\n  def b\n  end\nend\nmodule M\nend\n', "ruby")
        self.assertEqual([(s.name, s.kind) for s in r.symbols], [("A", "class"), ("b", "method"), ("M", "module")])
        r = scan('f() {\n  echo hi\n}\nfunction g {\n  :\n}\n', "shell")
        self.assertEqual([s.name for s in r.symbols], ["f", "g"])
        r = scan('public class A {\n    private int x;\n    public static void main(String[] args) {\n        return foo(x);\n    }\n}\n', "java")
        self.assertEqual([(s.name, s.kind) for s in r.symbols], [("A", "class"), ("main", "method")])

    def test_every_language_with_definitions_compiles(self):
        for lang in syntax.DEFS:
            self.assertIn(lang, syntax.LANGUAGES)
            self.assertIsNotNone(symbols.compiled(lang), lang)
            self.assertEqual(scan("", lang).symbols, [])

    def test_navigation_helpers(self):
        r = scan('class A:\n    def m(self):\n        pass\n\n    def n(self):\n        pass\n\ndef f():\n    pass\n', "python")
        self.assertEqual(r.symbols[r.current(2)].name, "m")
        self.assertEqual(r.symbols[r.current(7)].name, "f")
        self.assertEqual(r.current(6), -1, "a blank line between two symbols has none")
        self.assertEqual(r.top_level(0, 1), 7)
        self.assertEqual(r.top_level(7, -1), 0)
        self.assertIsNone(r.top_level(7, 1))
        self.assertEqual(r.fold_at(2), 1, "the innermost fold of a line")
        self.assertEqual(r.fold_at(2, {0}), 0, "a closed fold that holds it wins")


class PickerTest(unittest.TestCase):
    ENTRIES = [(0, "Server", "class", 0, ""), (4, "run", "method", 1, "Server"), (9, "stop", "method", 1, "Server"),
               (20, "main", "function", 0, "")]

    def test_filter_ranks_and_keeps_the_order_of_the_file(self):
        self.assertEqual(outline.choose(self.ENTRIES, ""), [0, 1, 2, 3])
        self.assertEqual(outline.choose(self.ENTRIES, "ru"), [1])
        self.assertEqual(outline.choose(self.ENTRIES, "sr"), [0], "the letters in order")
        self.assertEqual(outline.choose(self.ENTRIES, "zz"), [])

    def test_keys(self):
        p = outline.Picker(self.ENTRIES, 9, True)
        self.assertEqual(p.index, 2, "the list starts at the symbol of the place")
        self.assertIsNone(p.key("m"))
        self.assertEqual(p.found, [3])
        self.assertEqual(p.key("\r"), ("go", 20))
        self.assertEqual(p.key("esc"), "close")
        p = outline.Picker(self.ENTRIES, -1, True)
        p.key("down")
        self.assertEqual(p.key("\r"), ("go", 4))


class ViewerSymbolsTest(test_viewer.Base):
    CODE = "".join(f"def f{n}(a):\n    if a:\n        return {n}\n    return 0\n\n" for n in range(40))

    def viewer(self, text=None, name="a.py", **options):
        v = super().viewer(self.CODE if text is None else text, name, **options)
        v.rows, v.height = 20, 19
        v.scan_result = (v.lines, symbols.scan(v.lines, v.lang))
        v.apply_scan()
        return v

    def size(self, v, rows, cols):
        """Lay out the viewer in a terminal of ROWS x COLS."""
        v.fd_out = os.open(os.devnull, os.O_WRONLY)
        with mock.patch("hopen.pager.terminal_size", return_value=(rows, cols, None)):
            v.layout()

    def test_gs_opens_the_picker_and_enter_goes_to_the_line(self):
        v = self.viewer()
        v.handle("g")
        v.handle("s")
        self.assertIsNotNone(v.picker)
        self.assertEqual(v.top, 0)
        self.assertIn("Go to symbol", PLAIN.sub("", v.picker_over()))
        for key in ("f", "3", "7", "\r"):
            v.handle(key)
        self.assertIsNone(v.picker)
        self.assertEqual(v.line, 5 * 37 + 1)

    def test_gs_right_after_the_start_runs_the_scan_at_once(self):
        v = test_viewer.Base.viewer(self, self.CODE)  # No scan yet: the thread starts when the viewer is idle.
        v.rows, v.height = 20, 19
        self.assertIsNone(v.scan)
        v.handle("g")
        v.handle("s")
        self.assertIsNotNone(v.picker, "the key does not say that it is still looking")
        self.assertEqual(len(v.picker.entries), 40)

    def test_brackets_go_to_the_next_symbol(self):
        v = self.viewer()
        v.handle("]")
        v.handle("]")
        self.assertEqual(v.line, 6, "]] goes to the second function, not to a change twice")
        v.handle("[")
        v.handle("[")
        self.assertEqual(v.line, 1)
        v.handle("[")
        v.handle("[")
        self.assertIn("No more symbols above", v.message)

    def test_outline_pane_follows_the_place_and_goes_to_a_symbol(self):
        v = self.viewer()
        v.handle("g")
        v.handle("o")
        self.assertTrue(v.outline_on)
        self.size(v, 20, 100)
        self.assertEqual(v.text_width, 100 - v.number_width - 2 - (v.side + 1))
        v.fd_out = os.open(os.devnull, os.O_WRONLY)
        cells_ = v.outline_cells()
        self.assertEqual(len(cells_), v.height)
        self.assertIn("f0", PLAIN.sub("", cells_[0]))
        self.assertTrue(v.outline_focus)
        v.handle("j")
        v.handle("j")
        v.handle("\r")
        self.assertEqual(v.line, 11)
        self.assertFalse(v.outline_focus)
        v.top = 9
        self.assertEqual(v.scan.symbols[v.scan.current(v.current() - 1)].name, "f2")
        v.handle("g")
        v.handle("o")
        self.assertFalse(v.outline_on, "go again hides it")

    def test_a_click_in_the_pane_goes_to_the_symbol(self):
        v = self.viewer()
        v.outline_on = True
        self.size(v, 20, 100)
        v.outline_cells()
        v.handle(("click", 1 + 1 + v.head, v.cols - 3))
        self.assertEqual(v.line, 6)

    def test_the_pane_needs_a_wide_window(self):
        v = self.viewer()
        v.outline_on = True
        self.size(v, 20, 50)
        self.assertEqual(v.side, 0)

    def test_no_symbols_message(self):
        v = self.viewer("just text\n", "a.txt")
        v.handle("g")
        v.handle("s")
        self.assertIsNone(v.picker)
        self.assertIn("no symbols", v.message)


class FoldTest(test_viewer.Base):
    CODE = ViewerSymbolsTest.CODE

    def viewer(self, text=None, name="a.py", rows=20, **options):
        v = super().viewer(self.CODE if text is None else text, name, **options)
        screen(v, rows, 80)
        v.scan_result = (v.lines, symbols.scan(v.lines, v.lang))
        v.apply_scan()
        return v

    def test_za_closes_and_opens_the_fold_under_the_place(self):
        v = self.viewer()
        v.choose(1)
        v.handle("z")
        v.handle("a")
        self.assertEqual(v.closed, {0})
        self.assertEqual(v.vis[0:3], [0, 4, 5], "a closed function is its first line, and the blank line after it stays")
        row = PLAIN.sub("", v.row(0))
        self.assertIn("def f0(a):", row)
        self.assertIn("\u22ef 3 lines", row, "the first line and the number of hidden lines")
        v.handle("z")
        v.handle("a")
        self.assertEqual(v.closed, set())
        self.assertIsNone(v.vis)

    def test_zc_closes_the_inner_fold_first_and_zo_opens_the_outer(self):
        v = self.viewer()
        v.choose(3)  # Inside the if block.
        v.handle("z")
        v.handle("c")
        self.assertEqual(v.closed, {1})
        self.assertEqual(v.line, 2, "the place goes to the first line of the fold")
        v.handle("z")
        v.handle("c")
        self.assertEqual(v.closed, {0, 1})
        v.handle("z")
        v.handle("o")
        self.assertEqual(v.closed, {1}, "zo opens the fold that hides the place")

    def test_zM_and_zR(self):
        v = self.viewer()
        v.handle("z")
        v.handle("M")
        self.assertEqual(len(v.closed), 80, "each function and each if")
        self.assertEqual(len(v.vis), 80, "the first line of each function and the blank line after it")
        v.handle("z")
        v.handle("R")
        self.assertEqual(v.closed, set())

    def test_scroll_counts_the_visible_lines(self):
        v = self.viewer()
        v.handle("z")
        v.handle("M")
        v.scroll(3)
        self.assertEqual(v.top, 9, "three lines down are one and a half closed functions")
        v.scroll(-1)
        self.assertEqual(v.top, 5)
        v.handle("G")
        self.assertEqual(v.top, v.bottom())
        self.assertIn(v.top, v.vis)
        self.assertEqual(v.shown(), 200 - v.top, "the text on the screen goes to the end")

    def test_the_screen_rows_skip_hidden_lines(self):
        v = self.viewer()
        v.handle("z")
        v.handle("M")
        rows = [r[1] for r in v.screen_rows()]
        self.assertEqual(rows[:4], [0, 4, 5, 9])
        v.draw()

    def test_a_search_match_in_a_closed_fold_opens_it(self):
        v = self.viewer()
        v.handle("z")
        v.handle("M")
        v.set_query("return 7")
        v.next_match(1)
        self.assertEqual(v.line, 5 * 7 + 3)
        self.assertNotIn(35, v.closed, "the fold of the match is open")
        self.assertFalse(v.hidden_at(37))

    def test_go_to_line_and_a_symbol_open_the_fold(self):
        v = self.viewer()
        v.handle("z")
        v.handle("M")
        v.go_to_line("3")
        self.assertNotIn(0, v.closed)
        self.assertEqual(v.line, 3)

    def test_copy_copies_the_text_of_the_file_with_the_folded_lines(self):
        v = self.viewer()
        v.handle("z")
        v.handle("M")
        v.choose(1)
        self.assertEqual(v.copy_lines(0, 3), "def f0(a):\n    if a:\n        return 0\n    return 0")

    def test_a_click_on_a_row_after_a_fold_chooses_the_right_line(self):
        v = self.viewer()
        v.handle("z")
        v.handle("M")
        v.handle(("click", 3 + v.head, 10))
        self.assertEqual(v.line, 6, "the third row is the second function")

    def test_refresh_keeps_the_closed_folds(self):
        v = self.viewer()
        v.handle("z")
        v.handle("M")
        write(v.path, self.CODE + "def last():\n    pass\n")
        v.reload()
        self.assertEqual(len(v.closed), 80, "the folds stay closed until the new scan")
        v.scan_busy = False
        v.scan_result = (v.lines, symbols.scan(v.lines, v.lang))
        v.apply_scan()
        self.assertEqual(len(v.closed), 80)
        self.assertEqual(len(v.vis), 82)

    def test_folds_with_the_deleted_lines_of_git(self):
        v = self.viewer()
        v.dels = {6: [("old line", None)]}
        v.dels_on = True
        v.bgs = v.diff_codes(v.look)
        v.handle("z")
        v.handle("M")
        rows = list(v.screen_rows())
        self.assertNotIn(("del", 6, 0), rows, "a deleted line of a hidden line is hidden too")
        v.draw()

    def test_the_status_and_draw_work_with_folds_and_the_pane(self):
        v = self.viewer()
        v.outline_on = True
        ViewerSymbolsTest.size(self, v, 20, 100)
        v.handle("z")
        v.handle("M")
        v.draw()
        v.status()


class PaletteTest(unittest.TestCase):
    """The palette actions press the keys in the viewer of the pane before it."""

    def ctx(self, pane="w1:p1"):
        from hopen.palette import files
        found = []

        class Ctx:
            home = "/h"
            dir = "/d"
            self_path = "/b/hopen"
            pass_ = None

            def add(self, *row):
                found.append(row)
        ctx = Ctx()
        ctx.pane = pane
        files.items(ctx)
        return files, ctx, found

    def test_the_actions_exist_with_a_pane_only(self):
        files, ctx, found = self.ctx()
        ids = {row[0] for row in found}
        self.assertTrue({"view-symbols", "view-outline", "view-fold-all", "view-unfold-all"} <= ids)
        files, ctx, found = self.ctx(pane="")
        self.assertNotIn("view-symbols", {row[0] for row in found})

    def test_keys_go_only_to_a_pane_that_runs_the_viewer(self):
        from hopen import panes
        files, ctx, found = self.ctx()
        sent = []
        with mock.patch.object(panes, "pane_runs", lambda pane, kind: kind == "viewer"), \
                mock.patch("hopen.core.run", lambda cmd, **kw: sent.append(cmd)):
            self.assertEqual(files.ACTIONS["view-symbols"](ctx, "view-symbols"), 0)
        self.assertEqual(sent, [["herdr", "pane", "send-text", "w1:p1", "gs"]])
        sent.clear()
        with mock.patch.object(panes, "pane_runs", lambda pane, kind: False), \
                mock.patch("hopen.core.run", lambda cmd, **kw: sent.append(cmd)), \
                mock.patch.object(panes, "in_popup", lambda: False):
            with contextlib.redirect_stdout(io.StringIO()):
                files.ACTIONS["view-fold-all"](ctx, "view-fold-all")
        self.assertEqual(sent, [], "a shell would type the keys")

    def test_pane_runs_viewer_reads_the_command_line(self):
        from hopen import panes
        import json
        info = {"result": {"process_info": {"foreground_processes": [
            {"name": "python3", "argv": ["python3", "-I", "/x/hopen/__main__.py", "--view", "a.py"]}]}}}
        with mock.patch.object(panes, "herdr", lambda *a: json.dumps(info)):
            self.assertTrue(panes.pane_runs("w1:p1", "viewer"))
        info["result"]["process_info"]["foreground_processes"] = [{"name": "zsh", "argv": ["zsh"]}]
        with mock.patch.object(panes, "herdr", lambda *a: json.dumps(info)):
            self.assertFalse(panes.pane_runs("w1:p1", "viewer"))


class ReaderSymbolsTest(unittest.TestCase):
    def test_the_headings_are_symbols_and_gs_lists_them(self):
        import test_reader_shared as shared
        from hopen import reader
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        path = write(os.path.join(d, "a.md"), "# One\n\ntext\n\n## Two\n\nmore\n\n# Three\n")
        r = reader.Reader(path, d)
        r.fd_out = os.open(os.devnull, os.O_WRONLY)
        r.rows, r.cols, r.height, r.past = 5, 80, 3, 0
        r.layout = lambda: None
        with open(path, encoding="utf-8") as f:
            r.page = shared.markdown.render(f.read(), 60, color=False)
        entries = r.symbol_entries()
        self.assertEqual([(e[1], e[3], e[4]) for e in entries], [("One", 0, ""), ("Two", 1, "One"), ("Three", 0, "")])
        r.handle("g")
        r.handle("s")
        self.assertIsNotNone(r.picker)
        r.handle("T")
        r.handle("h")
        r.handle("r")
        r.handle("\r")
        self.assertIsNone(r.picker)
        self.assertEqual(r.top, entries[2][0])


class ScanSpeedTest(unittest.TestCase):
    def test_a_file_of_100000_lines_scans_fast_in_a_thread_friendly_way(self):
        line = ["def f(a):", "    # def c(): pass", "    x = '''", "    def s(): pass", "    '''", "    return a", ""]
        lines = (line * (100000 // len(line) + 1))[:100000]
        start = time.perf_counter()
        calls = []
        result = symbols.scan(lines, "python", step=lambda: calls.append(1))
        took = time.perf_counter() - start
        self.assertEqual(len(result.symbols), 100000 // len(line) + (1 if 100000 % len(line) else 0))
        self.assertGreater(len(calls), 20, "the scan lets the main loop run")
        self.assertLess(took, 3, "100,000 lines")


if __name__ == "__main__":
    unittest.main()
