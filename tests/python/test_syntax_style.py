"""The syntax style of the viewer: the finer token kinds of the tokenizer, the
Neovim color schemes, the setting, and the painted background."""
import io
import os
import re
import shutil
import tempfile
import time
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib on the path)
from hopen import cells, completion, folder, look, main, mode, neovim, pager, syntax, syntaxstyle, themes, viewer
import test_viewer
from test_viewer import Base, write

ANSI = re.compile(r"\033\[[0-9;?]*[A-Za-z]")
HEX = re.compile(r"#[0-9a-f]{6}$")


def kinds(language, text, state=None):
    """[(text, style)] of the rich spans of TEXT."""
    spans, _ = syntax.lexer(language).line(text, state, True)
    return [(text[a:b], style) for a, b, style in spans]


def styled(language, text):
    return dict(kinds(language, text))


class Neovim:
    """A test that runs in the Neovim style, and puts the style back."""

    def use(self, style="neovim", paint=True):
        before = (mode.STYLE, mode.PAINT)
        mode.STYLE, mode.PAINT = style, paint
        self.addCleanup(lambda: (setattr(mode, "STYLE", before[0]), setattr(mode, "PAINT", before[1])))


class TokenKindsTest(unittest.TestCase):
    def test_the_plain_kinds_do_not_change(self):
        text = 'def f(self, a="x\\n"):  # TODO: x\n'
        plain, _ = syntax.lexer("python").line(text, None)
        self.assertEqual({s for _, _, s in plain}, {"kw", "fn", "str", "com"}, "the herdspace style has the old kinds")

    def test_python(self):
        found = styled("python", 'def load(self, path: str = "a\\n", *args) -> None:  # TODO: cache')
        self.assertEqual(found["def"], "kwf")
        self.assertEqual(found["load"], "fdef", "the name at a definition")
        self.assertEqual(found["self"], "selfv")
        self.assertEqual(found["path"], "param")
        self.assertEqual(found["args"], "param")
        self.assertEqual(found["str"], "btype", "a built-in type")
        self.assertEqual(found["None"], "cb")
        self.assertEqual(found["\\n"], "esc", "an escape in a string")
        self.assertEqual(found["TODO:"], "todo")
        self.assertEqual(found["->"], "op")

    def test_control_flow_calls_properties_and_constants(self):
        found = styled("python", "if x == MAX_SIZE and True: return os.path.join(a, b).size")
        self.assertEqual(found["if"], "ctl")
        self.assertEqual(found["return"], "ctl")
        self.assertEqual(found["MAX_SIZE"], "const")
        self.assertEqual(found["True"], "bool")
        self.assertEqual(found["join"], "fn", "a call after a dot")
        self.assertEqual(found["path"], "prop", "a property after a dot")
        self.assertEqual(found["size"], "prop")
        self.assertEqual(found[","], "pun")
        self.assertEqual(found["("], "br")

    def test_a_call_and_a_definition_differ(self):
        found = kinds("python", "def run(): run()")
        self.assertEqual([s for _, s in found if s in ("fdef", "fn")], ["fdef", "fn"])
        self.assertEqual(dict(kinds("js", "new Foo(1)"))["Foo"], "ctor", "a capital letter and a call: a constructor")

    def test_rust_storage_words_and_types(self):
        found = styled("rust", "pub fn run(x: u32, name: &str) -> Result<(), Error> {")
        self.assertEqual((found["pub"], found["fn"], found["run"]), ("stor", "kwf", "fdef"))
        self.assertEqual((found["x"], found["name"], found["u32"], found["str"]), ("param", "param", "btype", "btype"))
        self.assertEqual((found["Result"], found["Error"]), ("type", "type"))

    def test_c_takes_its_parameters_from_the_patterns_of_the_definitions(self):
        found = styled("c", "static int add(int a, const char *b) {")
        self.assertEqual((found["static"], found["int"], found["add"]), ("stor", "ktype", "fdef"))
        self.assertEqual((found["a"], found["b"]), ("param", "param"), "the name is the last word of a parameter")
        self.assertEqual(styled("c", "x = add(1, 2);")["add"], "fn", "a call is not a definition")
        self.assertEqual(styled("c", "#include <stdio.h>")["#include"], "pre")

    def test_java_and_csharp_methods(self):
        self.assertEqual(styled("java", "    public static void main(String[] args) {")["main"], "fdef")
        self.assertEqual(styled("java", "    public static void main(String[] args) {")["args"], "param")
        self.assertEqual(styled("csharp", "    public int Add(int a, int b)")["Add"], "fdef")

    def test_booleans_nothing_and_imports(self):
        found = styled("js", "import x from 'y'; const a = true, b = null;")
        self.assertEqual((found["import"], found["from"]), ("imp", "imp"))
        self.assertEqual((found["const"], found["true"], found["null"]), ("stor", "bool", "cb"))

    def test_the_markers_of_a_comment(self):
        found = styled("python", "# TODO: a FIXME b NOTE c HACK d")
        self.assertEqual((found["TODO:"], found["FIXME"], found["NOTE"], found["HACK"]),
                         ("todo", "fixme", "note", "hack"))
        found = kinds("c", "/* FIXME: x\n")
        self.assertIn(("FIXME:", "fixme"), found)

    def test_a_marker_in_a_block_comment_on_the_next_line(self):
        lexer = syntax.lexer("c")
        _, state = lexer.line("/* start", None, True)
        spans, _ = lexer.line("TODO: here */", state, True)
        self.assertEqual(spans[0][2], "todo")

    def test_the_escapes_of_a_string(self):
        found = kinds("python", 'x = "a\\tb\\x41"')
        self.assertEqual([s for _, s in found if s in ("str", "esc")], ["str", "esc", "str", "esc", "str"])
        self.assertEqual(dict(kinds("go", '"plain"'))['"plain"'], "str", "a string with no escape stays one span")

    def test_keys_tags_and_decorators(self):
        self.assertEqual(styled("json", '{"a": 1}')['"a"'], "prop")
        self.assertEqual(styled("yaml", "name: x")["name"], "prop")
        self.assertEqual(styled("python", "@cache\ndef f(): pass")["@cache"], "pre")

    def test_a_language_with_no_words_gets_no_operators(self):
        self.assertNotIn("op", [s for _, s in kinds("json", '{"a": 1 + 2}')])
        self.assertNotIn("br", [s for _, s in kinds("markdown", "## a (b)")])

    def test_the_masks_of_the_symbols_hide_the_new_kinds(self):
        from hopen import symbols
        masked = symbols.masked('x = "a\\nb"  # TODO def fake(): pass', None, syntax.lexer("python"))
        self.assertNotIn("TODO", masked)
        self.assertNotIn("fake", masked)

    def test_every_language_runs_with_the_rich_kinds(self):
        for name in syntax.LANGUAGES:
            lexer = syntax.lexer(name)
            state = None
            for text in ("", "x = 1 + foo(a, b) # TODO", '"s\\n" /* c */ <a href="b"> if (x) {', "class A: pass",
                         "def f(a, (b): x"):
                spans, state = lexer.line(text, state, True)
                self.assertTrue(all(0 <= a <= b <= len(text) for a, b, _ in spans), (name, text))
                self.assertEqual(spans, sorted(spans), (name, text, "the spans come in order"))

    def test_the_speed_of_the_rich_kinds(self):
        with open(os.path.join(helpers.ROOT, "lib", "hopen", "viewer.py"), encoding="utf-8") as handle:
            lines = handle.read().split("\n")[:2000]
        lexer = syntax.lexer("python")
        start = time.perf_counter()
        for text in lines:
            lexer.line(text, None, True)
        self.assertLess((time.perf_counter() - start) / len(lines) * 1000, 0.25, "ms per line, rich")


class SchemeTest(unittest.TestCase):
    def test_each_scheme_has_every_role_as_a_color(self):
        for name in neovim.NAMES:
            s = neovim.scheme(name)
            for style in neovim.STYLES:
                key = {"add": "added", "del": "removed"}.get(style, style)
                self.assertRegex(s[key], HEX, f"{name} {style}")
            for key in ("bg", "fg", "side", "status", "status_fg", "cursorline", "linenr", "cursor_nr", "visual",
                        "search", "search_fg", "incsearch", "incsearch_fg", "folded", "folded_fg", "add", "change",
                        "delete", "text", "git_add", "git_change", "git_delete"):
                self.assertRegex(s[key], HEX, f"{name} {key}")

    def test_the_text_reads_on_the_background(self):
        def luminance(color):
            channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
            return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

        def contrast(a, b):
            hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
            return (hi + 0.05) / (lo + 0.05)

        for name in neovim.NAMES:
            s = neovim.scheme(name)
            self.assertGreaterEqual(contrast(s["fg"], s["bg"]), 4.0, name)  # Solarized light: 4.1, as published.
            for style in ("kw", "fn", "str", "num", "type", "prop", "param", "bool"):
                self.assertGreaterEqual(contrast(s[style], s["bg"]), 2.2, f"{name} {style} on the background")
            self.assertGreaterEqual(contrast(s["com"], s["bg"]), 1.8, f"{name} comment")

    def test_a_theme_gets_its_scheme_and_the_others_get_tokyo_night(self):
        for theme, name in neovim.SCHEME_OF.items():
            self.assertEqual(neovim.scheme_name(theme), name)
        self.assertEqual(neovim.scheme_name("nord"), "tokyonight")
        self.assertEqual(neovim.scheme_name("rose-pine-dawn"), "tokyonight-day", "a light theme gets the day scheme")
        self.assertEqual(neovim.scheme_name("terminal"), "tokyonight")
        self.assertEqual(neovim.scheme_name("auto"), "tokyonight")

    def test_the_palette_has_what_the_screens_need(self):
        for theme in themes.NAMES + ("dark", "light", "auto"):
            p = neovim.palette(theme)
            for key in mode.PALETTES["dark"]:
                self.assertIn(key, p, f"{theme} {key}")
            self.assertEqual(set(p["groups"]), set(mode.PALETTES["dark"]["groups"]))
            self.assertEqual(p["bg"], p["ui"]["bg"])

    def test_the_colors_of_tokyo_night_are_those_of_lazyvim(self):
        s = neovim.scheme("tokyonight")
        self.assertEqual((s["bg"], s["fg"], s["kw"], s["fn"], s["str"], s["num"], s["prop"], s["param"]),
                         ("#1a1b26", "#c0caf5", "#9d7cd8", "#7aa2f7", "#9ece6a", "#ff9e64", "#73daca", "#e0af68"))
        self.assertEqual((s["cursorline"], s["visual"], s["linenr"], s["cursor_nr"]),
                         ("#292e42", "#283457", "#3b4261", "#ff9e64"))
        self.assertEqual((s["add"], s["change"], s["delete"], s["text"]),
                         ("#243e4a", "#1f2231", "#4a272f", "#394b70"))


class Isolated(Base):
    def setUp(self):
        super().setUp()
        # XDG_CONFIG_HOME, when set (as in CI), wins over the home folder: keep the files in the test home.
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": os.path.join(self.home, ".config")})
        patch.start()
        self.addCleanup(patch.stop)


class SettingTest(Isolated):

    def test_the_defaults_and_the_saved_choice(self):
        self.assertEqual(syntaxstyle.setting(self.home, "style", {}), "herdspace")
        self.assertEqual(syntaxstyle.setting(self.home, "background", {}), "auto")
        syntaxstyle.save(self.home, "style", "neovim")
        syntaxstyle.save(self.home, "background", "off")
        self.assertEqual(syntaxstyle.setting(self.home, "style", {}), "neovim")
        self.assertEqual(syntaxstyle.setting(self.home, "background", {}), "off")

    def test_the_environment_wins_and_a_bad_value_is_ignored(self):
        syntaxstyle.save(self.home, "style", "neovim")
        self.assertEqual(syntaxstyle.setting(self.home, "style", {"HOPEN_SYNTAX_STYLE": "herdspace"}), "herdspace")
        self.assertEqual(syntaxstyle.setting(self.home, "style", {"HOPEN_SYNTAX_STYLE": "nope"}), "neovim")
        with open(syntaxstyle.config_file(self.home, "syntax-style"), "w") as f:
            f.write("junk\n")
        self.assertEqual(syntaxstyle.setting(self.home, "style", {}), "herdspace")

    def test_the_background_is_painted_in_the_neovim_style_only_with_auto(self):
        self.assertFalse(syntaxstyle.painted("herdspace", "auto"))
        self.assertTrue(syntaxstyle.painted("neovim", "auto"))
        self.assertTrue(syntaxstyle.painted("herdspace", "on"))
        self.assertFalse(syntaxstyle.painted("neovim", "off"))

    def test_show_saves_and_checks(self):
        text, code = syntaxstyle.show(self.home, "style", "neovim")
        self.assertEqual(code, 0)
        self.assertIn("neovim", text)
        self.assertEqual(syntaxstyle.show(self.home, "style", "x")[1], 2)
        self.assertEqual(syntaxstyle.show(self.home, "background", "maybe")[1], 2)
        self.assertEqual(syntaxstyle.show(self.home, "background", "on")[1], 0)
        with mock.patch.dict(os.environ, {"HOPEN_SYNTAX_STYLE": "herdspace"}):
            self.assertIn("wins over", syntaxstyle.show(self.home, "style")[0])

    def test_the_command_line_and_the_completion(self):
        for flag, choices in (("--syntax-style", "herdspace neovim"), ("--background", "auto on off")):
            self.assertIn(flag, completion.ZSH)
            self.assertIn(flag, completion.BASH)
            for choice in choices.split():
                self.assertIn(choice, completion.BASH + completion.ZSH)
        env = {"HOME": self.home, "XDG_CONFIG_HOME": os.path.join(self.home, ".config")}
        before = (mode.STYLE, mode.PAINT)
        self.addCleanup(lambda: (setattr(mode, "STYLE", before[0]), setattr(mode, "PAINT", before[1])))
        with mock.patch.dict(os.environ, env), mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(main.main("test", "hopen", ["--syntax-style", "neovim"]), 0)
            self.assertEqual(main.main("test", "hopen", ["--background", "off"]), 0)
        self.assertEqual(syntaxstyle.setting(self.home, "style", {}), "neovim")
        self.assertIn("Syntax style", out.getvalue())

    def test_look_reads_the_setting(self):
        before = (mode.STYLE, mode.PAINT)
        self.addCleanup(lambda: (setattr(mode, "STYLE", before[0]), setattr(mode, "PAINT", before[1])))
        syntaxstyle.save(self.home, "style", "neovim")
        mode.look(self.home, env={})
        self.assertEqual((mode.STYLE, mode.PAINT), ("neovim", True))
        mode.look(self.home, env={"HOPEN_SYNTAX_STYLE": "herdspace"})
        self.assertEqual((mode.STYLE, mode.PAINT), ("herdspace", False))

    def test_the_menu_of_the_palette_shows_a_sample_of_each_style(self):
        rows = look.style_rows("herdspace", "tokyo-night", True)
        self.assertEqual([r.split("\t")[0] for r in rows.split("\n")], ["herdspace", "herdspace", "neovim", "neovim", "lazygit", "lazygit"])
        self.assertIn("\033[48;2;26;27;38m", rows, "the Neovim sample has the background of its scheme")
        self.assertIn("(now)", rows)
        self.assertEqual(len(look.style_rows("neovim", "tokyo-night", False).split("\n")), 3, "no samples without color")
        self.assertEqual(mode.STYLE, "herdspace", "a sample does not change the style")


class PaintTest(Neovim, Isolated):
    """The painted background: every cell, after a resize, and on leaving."""

    def viewer(self, text, name="a.py", look_name="tokyo-night", rows=12, cols=60, **options):
        path = write(os.path.join(self.dir, name), text)
        v = viewer.Viewer(path, self.home, look=look_name, **options)
        test_viewer.screen(v, rows, cols)
        v.sent = []
        v.send = v.sent.append
        return v

    def test_paint_puts_the_background_after_each_reset_and_each_erase(self):
        code, fore = cells.bg("#102030"), "\033[38;2;1;2;3m"
        out = cells.paint("\033[1;1H\033[2Ka\033[0mb\033[49mc\033[2Jd\033[39me\033[22;39;49mf", code, fore)
        self.assertTrue(out.startswith(code + fore))
        self.assertNotIn("\033[49m", out)
        self.assertNotIn("\033[39m", out, "the text color of the screen, not the one of the terminal")
        self.assertEqual(out.count(code + "\033[2K"), 1)
        self.assertEqual(out.count("\033[0m" + code + fore), 1)
        self.assertIn("\033[22m" + code + fore + "f", out, "the end of a badge")

    def test_every_row_of_a_frame_is_erased_with_the_background(self):
        self.use()
        v = self.viewer("a = 1\n" * 3, rows=14, cols=50)
        v.draw()
        frame = "".join(v.sent)
        back = cells.bg("#1a1b26")
        for y in range(1, 15):
            self.assertIn(f"\033[{y};1H" + back + "\033[2K", frame, f"row {y} is erased with the background")
        self.assertNotIn("\033[49m", frame)
        for m in re.finditer(r"\033\[0m", frame):
            self.assertTrue(frame.startswith(back, m.end()), "each reset goes back to the background")

    def test_a_resize_paints_the_new_size(self):
        self.use()
        v = self.viewer("a = 1\n" * 30, rows=10, cols=40)
        v.draw()
        v.sent.clear()
        test_viewer.screen(v, 24, 100)
        v.sent = []
        v.send = v.sent.append
        v.draw()
        frame = "".join(v.sent)
        self.assertEqual(len(re.findall(r"\033\[\d+;1H" + re.escape(cells.bg("#1a1b26")) + r"?\033\[2K", frame)), 24)
        self.assertNotIn("\033[49m", frame)

    def test_leaving_gives_back_the_colors_of_the_terminal(self):
        self.use()
        v = self.viewer("x\n")
        v.saved = None
        with mock.patch("termios.tcsetattr"):
            v.leave()
        self.assertEqual("".join(v.sent), cells.RESET + pager.LEAVE, "a reset, and the main screen, with no background")

    def test_the_herdspace_style_keeps_the_background_of_the_terminal(self):
        self.use("herdspace", False)
        v = self.viewer("a = 1\n")
        v.draw()
        self.assertNotIn("\033[48;2;26;27;38m", "".join(v.sent))

    def test_the_background_setting_paints_the_herdspace_style_too(self):
        self.use("herdspace", True)
        v = self.viewer("a = 1\n")
        v.draw()
        self.assertIn(cells.bg(mode.palette("tokyo-night")["bg"]) + "\033[2K", "".join(v.sent))
        self.assertIn(ui_sgr(mode.palette("tokyo-night")["fg"]), "".join(v.sent), "plain text has the text color of the theme")

    def test_a_terminal_look_with_no_background_paints_nothing(self):
        self.use("herdspace", True)
        v = self.viewer("a = 1\n", look_name="terminal")
        v.draw()
        self.assertEqual(mode.canvas("terminal"), ("", ""))

    def test_the_other_screens_paint_too(self):
        self.use()
        sent = []
        view = folder.FolderView(self.dir, self.home, look="tokyo-night")
        view.send = sent.append
        view.write("\033[1;1H\033[2Kx\033[0m")
        self.assertIn(cells.bg("#1a1b26") + "\033[2K", sent[0])
        from hopen import reader, tree
        for kind in (reader.Reader, tree.Tree):
            self.assertTrue(hasattr(kind, "canvas"), kind.__name__)

    def test_a_new_style_while_the_viewer_runs(self):
        self.use("herdspace", False)
        v = self.viewer("a = 1\n")
        v.draw()
        self.assertFalse(v.rich)
        self.use()
        v.apply_look("tokyo-night")
        v.sent.clear()
        v.draw()
        self.assertTrue(v.rich)
        self.assertIn(cells.bg("#1a1b26") + "\033[2K", "".join(v.sent))

    def test_the_watch_sees_a_new_style(self):
        self.use("herdspace", False)
        mode.configure(self.home, {})
        watch = mode.Watch(self.home, mode.look(self.home, env={}))
        syntaxstyle.save(self.home, "style", "neovim")
        os.utime(syntaxstyle.config_file(self.home, "syntax-style"), ns=(1, 2))
        self.assertEqual(watch.poll(lambda text: None, 0.0), mode.look(self.home, env={}),
                         "the same look is drawn again")
        self.assertEqual(mode.STYLE, "neovim")


class ViewerLookTest(Neovim, Isolated):
    def viewer(self, text, name="a.py", rows=14, cols=60, **options):
        path = write(os.path.join(self.dir, name), text)
        v = viewer.Viewer(path, self.home, look="tokyo-night", **options)
        test_viewer.screen(v, rows, cols)
        return v

    def test_the_colors_of_the_scheme_in_the_text(self):
        self.use()
        v = self.viewer('def f(self, n=3):\n    return "a\\n"  # TODO x\n')
        row = v.row(0) + v.row(1)
        for color in ("#bb9af7", "#7aa2f7", "#ff9e64", "#9ece6a"):  # kwf, fdef, number, string
            self.assertIn(cells.bg and re.sub(r"#(..)(..)(..)", lambda m: "38;2;%d;%d;%d" % tuple(
                int(g, 16) for g in m.groups()), color), row)
        self.assertIn(cells.BOLD + cells.bg("#7aa2f7"), row, "a marker of a comment is a badge")
        self.assertIn("\033[22;39;49m", row, "and it ends with its own reset")

    def test_the_chosen_line_has_the_cursor_line_background(self):
        self.use()
        v = self.viewer("a = 1\nb = 2\n")
        v.line = 2
        v.rows_cache = {}
        cursor = cells.bg("#292e42")
        self.assertNotIn(cursor, v.row(0))
        self.assertIn(cursor, v.row(1))
        self.assertTrue(v.row(1).count(cursor) >= 2, "the number and the text")
        self.assertIn(" " * 20 + cells.RESET, v.row(1).replace(cursor, ""), "the line is filled to the right edge")

    def test_a_closed_fold_has_the_folded_colors(self):
        self.use()
        v = self.viewer("def f():\n    return 1\n\ndef g():\n    return 2\n")
        v.need_scan()
        v.closed = {0}
        v.refold()
        v.rows_cache = {}
        row = v.row(0)
        self.assertIn(cells.bg("#3b4261"), row)
        self.assertIn(ui_sgr("#7aa2f7") + "def f():", row)
        self.assertIn("1 line", row)
        self.assertNotIn(ui_sgr("#3b4261"), row.split("def f()")[1], "the label is not the color of the background")

    def test_the_status_line_and_the_header_use_the_status_line_color(self):
        self.use()
        v = self.viewer("x\n")
        v.restyle("tokyo-night")
        mode.apply_ui("tokyo-night")
        self.assertIn(cells.bg("#16161e"), v.status())
        self.assertIn(cells.bg("#16161e"), v.header())
        self.assertEqual(mode.apply_ui("tokyo-night"), None)

    def test_search_matches_and_the_selection_use_their_groups(self):
        self.use()
        v = self.viewer("alpha beta alpha\n")
        v.query = "alpha"
        v.finder.search(v.lines, "alpha") if hasattr(v.finder, "search") else None
        on, off, now_on, now_off = v.search_codes
        self.assertEqual(on, cells.bg("#3d59a1") + ui_sgr("#c0caf5"))
        self.assertIn(cells.bg("#ff9e64"), now_on)
        self.assertEqual(v.select_codes[0], cells.bg("#283457"))

    def test_the_changes_of_git_use_the_diff_groups(self):
        self.use()
        v = self.viewer("a\nb\n")
        v.marks = {1: "add", 2: "chg"}
        v.bgs = v.diff_codes("tokyo-night")
        self.assertEqual(v.line_back("add"), cells.bg("#243e4a"))
        self.assertEqual(v.line_back("chg"), cells.bg("#1f2231"))
        self.assertEqual(v.bgs["del"], cells.bg("#4a272f"))
        self.assertEqual(v.bgs["add_strong"], cells.bg("#394b70"))

    def test_the_herdspace_style_is_what_it_was(self):
        self.use("herdspace", False)
        v = self.viewer('def f(self):\n    return "a"\n')
        self.assertFalse(v.rich)
        self.assertIsNone(v.scheme)
        self.assertNotIn("\033[48;", v.row(0) + v.row(1))

    def test_the_other_themes_get_their_scheme(self):
        self.use()
        for theme, bg in (("catppuccin", "#1e1e2e"), ("gruvbox", "#282828"), ("dracula", "#282a36"),
                          ("solarized", "#002b36"), ("one-dark", "#282c34"), ("catppuccin-latte", "#eff1f5")):
            v = viewer.Viewer(write(os.path.join(self.dir, "t.py"), "x = 1\n"), self.home, look=theme)
            self.assertEqual(v.scheme["bg"], bg, theme)
            self.assertEqual(v.canvas[0], cells.bg(bg), theme)
            self.assertEqual(v.canvas[1], ui_sgr(v.scheme["fg"]), theme)


def ui_sgr(color):
    from hopen import ui
    return ui.sgr(color)


if __name__ == "__main__":
    unittest.main()
