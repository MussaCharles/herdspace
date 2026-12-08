"""The themes of hopen: a palette for each theme of Herdr with a readable
contrast for each pair, the choice of the look (the theme of hopen, the theme of
Herdr, auto_switch), the watch for a new look, and a screen that changes its
colors while it runs."""
import os
import pty
import re
import select
import shutil
import struct
import tempfile
import time
import unittest
from unittest import mock

import helpers
from hopen import completion, folder, icons, look, mode, pager, themes, tree, viewer
from hopen.palette import layout as palette_layout
from test_mode import contrast

PLAIN = re.compile(r"\033\[[0-9;?]*[A-Za-z]")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class Base(unittest.TestCase):
    def setUp(self):
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        for name in [n for n in os.environ if n.startswith(("HERDR_", "HOPEN_")) or n in ("XDG_CONFIG_HOME",)]:
            del os.environ[name]
        os.environ["HOPEN_ICONS"] = "off"
        self.dir = tempfile.mkdtemp()
        self.home = os.path.join(self.dir, "home")
        os.makedirs(self.home)
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.addCleanup(mode.apply, "dark")

    def herdr(self, text):
        write(os.path.join(self.home, ".config", "herdr", "config.toml"), text)


class PaletteTest(unittest.TestCase):
    def test_each_theme_of_herdr_has_a_palette(self):
        names = [name for name, _, _ in look.THEMES]
        self.assertEqual(list(themes.NAMES), names, "the themes of look.py and of themes.py are the same")
        self.assertEqual(set(themes.DATA) | {"dracula", "catppuccin-latte", "terminal"}, set(names))
        self.assertEqual(look.HERDR_THEME, themes.DEFAULT)
        for name in names:
            p = mode.palette(name)
            self.assertTrue(p["bg"] or name == "terminal", name)
            self.assertIs(p, mode.palette(name), "the palette is built once")

    def test_a_palette_has_the_keys_of_the_modes(self):
        keys = set(mode.PALETTES["dark"])
        for name in themes.DATA:
            p = mode.palette(name)
            self.assertEqual(set(p) - {"syntax"}, keys, name)
            self.assertEqual(set(p["groups"]), set(mode.PALETTES["dark"]["groups"]), name)
            self.assertEqual(set(p["syntax"]), set(themes.SYNTAX_KEYS), name)
            for color in [v for k, v in p.items() if k not in ("groups", "syntax")]:
                self.assertRegex(color, r"^#[0-9a-f]{6}$", name)

    def test_three_themes_are_the_palettes_of_the_modes(self):
        self.assertIs(mode.palette("dracula"), mode.PALETTES["dark"])
        self.assertIs(mode.palette("catppuccin-latte"), mode.PALETTES["light"])
        self.assertIs(mode.palette("terminal"), mode.PALETTES["auto"])
        self.assertEqual((mode.kind("dracula"), mode.kind("catppuccin-latte"), mode.kind("terminal")),
                         ("dark", "light", "auto"))

    def test_an_unknown_theme_gets_the_palette_of_its_kind(self):
        self.assertIs(mode.palette("no-such-theme"), mode.PALETTES["dark"])
        self.assertEqual(mode.kind("no-such-theme"), "dark")
        self.assertEqual(mode.kind("one-light"), "light")
        self.assertEqual(mode.kind("nord"), "dark")
        self.assertEqual(mode.kind("auto"), "auto")

    def test_the_text_and_the_colors_can_be_read_on_the_background_and_the_selection(self):
        for name in themes.DATA:
            p = mode.palette(name)
            for ground in ("bg", "row"):
                self.assertGreaterEqual(contrast(p["fg"], p[ground]), 4.5, f"{name} text on {ground}")
                for key in ("dim", "red", "orange", "yellow", "green", "cyan", "blue", "purple", "pink", "accent"):
                    self.assertGreaterEqual(contrast(p[key], p[ground]), 3.0, f"{name} {key} on {ground}")

    def test_the_syntax_the_git_colors_and_the_icons_can_be_read(self):
        for name in themes.DATA:
            p = mode.palette(name)
            groups = {"syntax": mode.syntax_colors(name), "tree": mode.tree_colors(name),
                      "icons": mode.icon_colors(name)}
            for what, colors in groups.items():
                for style, color in colors.items():
                    for ground in ("bg", "row"):
                        self.assertGreaterEqual(contrast(color, p[ground]), 3.0, f"{name} {what} {style} on {ground}")
            tree_colors = mode.tree_colors(name)
            for style in ("t_add", "t_mod", "t_new", "t_del", "t_conflict", "t_ignored"):
                self.assertIn(style, tree_colors, name)

    def test_the_main_syntax_styles_differ(self):
        for name in themes.DATA:
            colors = mode.syntax_colors(name)
            self.assertEqual(len({colors[s] for s in ("kw", "str", "com", "fn", "type")}), 5, name)
            self.assertNotEqual(colors["kw"], mode.palette(name)["fg"], name)
            for style in ("kw", "str", "num", "com", "fn", "type", "var", "head"):
                self.assertTrue(colors[style], f"{name} {style}")

    def test_a_light_theme_has_a_light_background(self):
        for name in themes.DATA:
            bg = mode.palette(name)["bg"]
            self.assertEqual(mode.appearance_of(bg) == "light", name in themes.LIGHT_THEMES, name)

    def test_the_git_and_icon_colors_follow_the_theme(self):
        a, b = mode.tree_colors("nord"), mode.tree_colors("gruvbox")
        self.assertNotEqual(a["t_add"], b["t_add"])
        self.assertEqual(a["t_add"], mode.palette("nord")["green"])
        self.assertEqual(mode.icon_colors("nord")["blue"], mode.palette("nord")["blue"])
        self.assertNotEqual(mode.icon_colors("nord")["blue"], mode.icon_colors("gruvbox")["blue"])

    def test_the_light_themes_are_the_same_in_every_list(self):
        self.assertEqual(mode.LIGHT_THEMES, themes.LIGHT_THEMES)
        self.assertLessEqual(set(themes.LIGHT_THEMES), {name for name, _, _ in look.THEMES})

    def test_apply_gives_the_menus_and_the_reader_the_colors_of_the_theme(self):
        mode.apply("nord")
        from hopen import markdown, ui
        p = mode.palette("nord")
        self.assertEqual((ui.UI_BG, ui.UI_FG, ui.UI_ACCENT), (p["bg"], p["fg"], p["accent"]))
        self.assertEqual((markdown.FG, markdown.CODE_BG), (p["fg"], p["code"]))


class LookTest(Base):
    def test_no_configuration_means_the_default_theme_of_herdr(self):
        self.assertEqual(mode.look(self.home), themes.DEFAULT)

    def test_the_theme_of_herdr_is_the_look(self):
        self.herdr('[theme]\nname = "gruvbox"\n')
        self.assertEqual(mode.look(self.home), "gruvbox")
        self.herdr('[theme]\nname = "dracula"\n')
        self.assertEqual(mode.look(self.home), "dracula")
        self.assertIs(mode.palette(mode.look(self.home)), mode.PALETTES["dark"], "dracula keeps its colors")

    def test_the_setting_of_hopen_wins_over_herdr(self):
        self.herdr('[theme]\nname = "gruvbox"\n')
        mode.save(self.home, "nord")
        self.assertEqual(mode.look(self.home), "nord")
        os.environ["HOPEN_THEME"] = "one-light"
        self.assertEqual(mode.look(self.home), "one-light", "the environment wins over the file")
        os.environ["HOPEN_THEME"] = "nonsense"
        self.assertEqual(mode.look(self.home), "nord", "an unknown value is ignored")
        mode.save(self.home, "herdr")
        del os.environ["HOPEN_THEME"]
        self.assertEqual(mode.look(self.home), "gruvbox")

    def test_a_bad_saved_value_means_follow_herdr(self):
        write(mode.config_file(self.home, "theme"), "purple-haze\n")
        self.assertEqual(mode.saved(self.home), "herdr")

    def test_auto_switch_follows_the_terminal(self):
        self.herdr('[theme]\nname = "dracula"\nauto_switch = true\ndark_name = "tokyo-night"\n'
                   'light_name = "tokyo-night-day"\n')
        self.assertEqual(mode.look(self.home), "auto", "no answer of the terminal yet")
        self.assertEqual(mode.look(self.home, "dark"), "tokyo-night")
        self.assertEqual(mode.look(self.home, "light"), "tokyo-night-day")
        mode.save(self.home, "nord")
        self.assertEqual(mode.look(self.home, "light"), "nord", "a chosen theme does not switch")

    def test_the_mode_function_keeps_its_meaning(self):
        self.herdr('[theme]\nname = "one-light"\n')
        self.assertEqual(mode.current(self.home), "light")
        self.herdr('[theme]\nname = "nord"\nauto_switch = true\n')
        self.assertEqual(mode.current(self.home), "auto")

    def test_the_appearance_of_a_background(self):
        self.assertEqual(mode.appearance_of("#1b1313"), "dark")
        self.assertEqual(mode.appearance_of("#eff1f5"), "light")
        self.assertEqual(mode.appearance_of("#777777"), "dark")
        self.assertEqual(mode.appearance_of("#ffffff"), "light")

    def test_show_saves_and_reports(self):
        text, code = mode.show(self.home, "Nord")
        self.assertEqual(code, 0)
        self.assertIn("Theme of hopen: nord (the colors now: nord)", text)
        self.assertEqual(mode.saved(self.home), "nord")
        text, code = mode.show(self.home, "herdr")
        self.assertIn("herdr", text)
        text, code = mode.show(self.home, "neon")
        self.assertEqual(code, 2)
        self.assertEqual(mode.saved(self.home), "herdr", "a bad value changes nothing")
        os.environ["HOPEN_THEME"] = "nord"
        self.assertIn("HOPEN_THEME is set", mode.show(self.home)[0])

    def test_the_command_runs_and_the_completion_lists_the_themes(self):
        out = helpers.launch("--theme", "tokyo-night", home=self.home)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("tokyo-night", out.stdout)
        out = helpers.launch("--theme", "neon", home=self.home)
        self.assertEqual(out.returncode, 2)
        out = helpers.launch("--complete", "themes", home=self.home)
        self.assertEqual(out.stdout.split(), list(mode.CHOICES))
        for shell in ("zsh", "bash"):
            self.assertIn("--theme", completion.completion_script(shell))
            self.assertIn("complete themes", completion.completion_script(shell))

    def test_the_palette_action(self):
        ctx = mock.Mock(home=self.home, pane="")
        ctx.add = mock.Mock()
        palette_layout.items(ctx)
        added = {c.args[0]: c.args for c in ctx.add.call_args_list}
        self.assertEqual(added["view-theme"][3], "now herdr")
        self.assertIn("view-theme", palette_layout.ACTIONS)
        rows = look.view_rows("nord", False).split("\n")
        self.assertEqual([r.split("\t")[0] for r in rows], list(mode.CHOICES))
        self.assertIn("(now)", rows[1 + [n for n, _, _ in look.THEMES].index("nord")])
        ctx.self_path = "/bin/hopen"
        with mock.patch.object(palette_layout.ui, "choose", return_value="nord"), \
                mock.patch.object(palette_layout, "then_wait", return_value=0) as wait:
            palette_layout.view_theme(ctx, "view-theme")
        wait.assert_called_once_with("/bin/hopen", "--theme", "nord")
        with mock.patch.object(palette_layout.ui, "choose", return_value="herdr"), \
                mock.patch.object(palette_layout, "then_wait", return_value=0) as wait:
            palette_layout.view_theme(ctx, "view-theme")
        wait.assert_not_called()


class TerminalAnswerTest(unittest.TestCase):
    def test_the_answer_about_the_background_is_a_key(self):
        self.assertEqual(pager.keys_of(b"\033]11;rgb:1b1b/1313/1313\033\\"), [("bg", "#1b1313")])
        self.assertEqual(pager.keys_of(b"\033]11;rgb:ff/00/80\007"), [("bg", "#ff0080")])
        self.assertEqual(pager.keys_of(b"\033]11;rgb:f/0/8\033\\"), [("bg", "#ff0088")])
        self.assertEqual(pager.keys_of(b"j\033]11;rgb:efef/f1f1/f5f5\033\\k"), ["j", ("bg", "#eff1f5"), "k"])

    def test_other_answers_are_still_left_out(self):
        self.assertEqual(pager.keys_of(b"\033]10;rgb:ffff/ffff/ffff\033\\q"), ["q"])
        self.assertEqual(pager.keys_of(b"\033]11;nonsense\033\\q"), ["q"])


class WatchTest(Base):
    def watch(self, config='[theme]\nname = "nord"\n'):
        self.herdr(config)
        self.sent = []
        return mode.Watch(self.home, mode.look(self.home))

    def poll(self, w, at=0.0):
        return w.poll(self.sent.append, at)

    def test_it_sees_a_new_theme_of_herdr(self):
        w = self.watch()
        self.assertIsNone(self.poll(w), "nothing changed")
        self.herdr('[theme]\nname = "gruvbox"\n')
        os.utime(os.path.join(self.home, ".config", "herdr", "config.toml"), ns=(1, 1))
        self.assertEqual(self.poll(w), "gruvbox")
        self.assertIsNone(self.poll(w), "it tells a change one time")
        self.assertEqual(self.sent, [], "no question with no auto_switch")

    def test_it_sees_a_new_theme_of_hopen(self):
        w = self.watch()
        mode.save(self.home, "one-light")
        self.assertEqual(self.poll(w), "one-light")
        mode.save(self.home, "herdr")
        os.utime(mode.config_file(self.home, "theme"), ns=(2, 2))
        self.assertEqual(self.poll(w), "nord")

    def test_a_change_to_the_same_look_tells_nothing(self):
        w = self.watch()
        self.herdr('[theme]\nname = "nord"\n# a comment\n')
        os.utime(os.path.join(self.home, ".config", "herdr", "config.toml"), ns=(3, 3))
        self.assertIsNone(self.poll(w))

    AUTO = '[theme]\nname = "dracula"\nauto_switch = true\ndark_name = "tokyo-night"\nlight_name = "tokyo-night-day"\n'

    def test_with_auto_switch_it_asks_the_terminal_and_follows_the_answer(self):
        w = self.watch(self.AUTO)
        self.assertEqual(w.now, "auto")
        w.start(self.sent.append, 0.0)
        self.assertEqual(self.sent, [mode.ASK_BACKGROUND])
        self.assertEqual(w.reply("#1b1313"), "tokyo-night")
        self.assertIsNone(w.reply("#222222"), "the same kind of background")
        self.assertEqual(w.reply("#eff1f5"), "tokyo-night-day", "the computer changed to the light mode")
        self.assertEqual(w.reply("#101010"), "tokyo-night")

    def test_it_asks_about_once_a_second_while_idle(self):
        w = self.watch(self.AUTO)
        w.start(self.sent.append, 10.0)
        self.poll(w, 10.5)
        self.assertEqual(len(self.sent), 1)
        self.poll(w, 11.1)
        self.assertEqual(len(self.sent), 2)

    def test_a_chosen_theme_asks_nothing(self):
        mode.save(self.home, "nord")
        w = self.watch(self.AUTO)
        w.start(self.sent.append, 0.0)
        self.poll(w, 50.0)
        self.assertEqual(self.sent, [])

    def test_a_terminal_that_does_not_answer_changes_nothing(self):
        w = self.watch(self.AUTO)
        for at in range(5):
            self.assertIsNone(self.poll(w, float(at) * 2))
        self.assertEqual(w.now, "auto")

    def test_it_starts_to_ask_when_auto_switch_is_turned_on(self):
        w = self.watch()
        self.assertEqual(self.sent, [])
        self.herdr(self.AUTO)
        os.utime(os.path.join(self.home, ".config", "herdr", "config.toml"), ns=(5, 5))
        self.assertEqual(self.poll(w, 100.0), "auto")
        self.assertEqual(self.sent, [mode.ASK_BACKGROUND])


class ScreenTest(Base):
    """A screen with a fake terminal changes its colors when the look changes."""

    def fake(self, view):
        view.fd_out = os.open(os.devnull, os.O_WRONLY)
        view.rows, view.cols, view.height = 12, 50, 11
        return view

    def setUp(self):
        super().setUp()
        self.herdr('[theme]\nname = "nord"\n')
        self.work = os.path.join(self.dir, "work")
        write(os.path.join(self.work, "a.py"), "def f():\n    return 'x'\n")
        write(os.path.join(self.work, "sub", "b.txt"), "b\n")

    def change(self, name):
        self.herdr(f'[theme]\nname = "{name}"\n')
        path = os.path.join(self.home, ".config", "herdr", "config.toml")
        os.utime(path, ns=(os.stat(path).st_mtime_ns + 10**9,) * 2)

    def test_the_viewer_draws_again_with_the_new_colors(self):
        v = self.fake(viewer.Viewer(os.path.join(self.work, "a.py"), self.home, look=mode.look(self.home)))
        v.load()
        v.layout()
        v.watch_start()
        before = v.row(0)
        self.assertIn("\033[38;2;", before)
        self.assertFalse(v.watch_poll(), "nothing changed")
        self.change("gruvbox")
        self.assertTrue(v.watch_poll())
        self.assertEqual(v.look, "gruvbox")
        self.assertEqual(v.codes["kw"], viewer.ui.sgr(mode.syntax_colors("gruvbox")["kw"]))
        self.assertNotEqual(v.row(0), before, "the cached row is built again")
        self.assertEqual(viewer.ui.UI_ACCENT, mode.palette("gruvbox")["accent"], "the status line")

    def test_the_folder_list_and_its_icons_follow_the_theme(self):
        os.environ["HOPEN_ICONS"] = "on"
        v = self.fake(folder.FolderView(self.work, self.home, look=mode.look(self.home)))
        v.watch_start()
        before = v.row(0)
        self.change("one-light")
        self.assertTrue(v.watch_poll())
        self.assertEqual(v.icon_codes, icons.codes("one-light"))
        self.assertEqual(v.codes["head"], viewer.ui.sgr(mode.palette("one-light")["accent"]))
        self.assertNotEqual(v.row(0), before)

    def test_the_tree_follows_the_theme(self):
        t = self.fake(tree.Tree(self.work, self.home, look=mode.look(self.home)))
        t.watch_start()
        self.assertEqual(t.codes["t_add"], viewer.ui.sgr(mode.palette("nord")["green"]))
        self.change("solarized-light")
        self.assertTrue(t.watch_poll())
        self.assertEqual(t.codes["t_add"], viewer.ui.sgr(mode.palette("solarized-light")["green"]))
        self.assertEqual(t.look, "solarized-light")
        self.assertFalse(t.watch_poll())

    def test_a_screen_with_no_look_watches_nothing(self):
        p = pager.Pager(os.path.join(self.dir, "state"))
        p.watch_start()
        self.assertIsNone(p.watch)
        self.assertFalse(p.watch_poll())
        self.assertFalse(p.watch_reply("#000000"))

    def test_the_answer_of_the_terminal_changes_the_look(self):
        self.herdr(WatchTest.AUTO)
        t = self.fake(tree.Tree(self.work, self.home, look=mode.look(self.home)))
        self.assertEqual(t.look, "auto")
        sent = []
        t.write = sent.append
        t.watch_start()
        self.assertEqual(sent, [mode.ASK_BACKGROUND])
        self.assertTrue(t.watch_reply("#eff1f5"))
        self.assertEqual(t.look, "tokyo-night-day")
        self.assertTrue(t.watch_reply("#1b1313"))
        self.assertEqual(t.look, "tokyo-night")
        self.assertFalse(t.watch_reply("#101010"))

    def test_the_loop_gives_the_answer_of_the_terminal_to_the_watch(self):
        """A real loop: the answer about the background comes with a key, and the
        screen is drawn again with the colors of the new look."""
        self.herdr(WatchTest.AUTO)
        looks = []

        class Screen(pager.Pager):
            def total(self):
                return 1

            def draw(self):
                looks.append(self.look)

            def handle(self, key):
                return key != "q"

            def apply_look(self, look):
                super().apply_look(look)

        read, write_end = os.pipe()
        screen = Screen(os.path.join(self.dir, "state"), fd_in=read, fd_out=os.open(os.devnull, os.O_WRONLY))
        screen.home, screen.look = self.home, mode.look(self.home)
        os.write(write_end, b"\033]11;rgb:efef/f1f1/f5f5\033\\")
        os.write(write_end, b"q")
        screen.loop()
        self.assertEqual(looks[0], "auto", "the first frame has the colors that read well on both")
        self.assertEqual(screen.look, "tokyo-night-day")

    def test_the_reader_renders_again_with_the_new_colors(self):
        from hopen import markdown, reader
        write(os.path.join(self.work, "r.md"), "# Title\n\nSome `code` here.\n")
        r = self.fake(reader.Reader(os.path.join(self.work, "r.md"), self.home, image_mode="off"))
        r.load()
        r.layout()
        r.watch_start()
        self.assertEqual(r.look, "nord")
        self.change("tokyo-night-day")
        self.assertTrue(r.watch_poll())
        self.assertEqual(markdown.FG, mode.palette("tokyo-night-day")["fg"])
        self.assertEqual(markdown.PURPLE, mode.palette("tokyo-night-day")["accent"])
        accent = mode.palette("tokyo-night-day")["accent"].lstrip("#")
        rgb = "38;2;%d;%d;%d" % tuple(int(accent[i:i + 2], 16) for i in (0, 2, 4))
        self.assertIn(rgb, "".join(r.page.lines), "the heading has the new accent")

    def test_the_viewer_does_not_load_the_heavy_modules_for_the_themes(self):
        import subprocess
        import sys
        # Some Python installs (Ubuntu) load threading at start, before any code
        # of hopen runs, so the check looks only at what the import adds.
        code = ("import sys; sys.path.insert(0, %r); known = set(sys.modules); "
                "from hopen import viewer, folder, tree; "
                "bad = [m for m in ('hopen.markdown', 'hopen.reader', 'hopen.palette', 'hopen.main', 'subprocess', "
                "'threading') if m in sys.modules and m not in known]; print(bad)" % str(helpers.LIB))
        out = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
        self.assertEqual(out.stdout.strip(), "[]", out.stderr)


def rgb(color):
    """The part of the terminal code that sets the text color COLOR."""
    h = color.lstrip("#")
    return "38;2;%d;%d;%d" % tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class RunningTreeTest(Base):
    """The real program in a pseudo terminal: it draws again when the theme
    changes while it runs."""

    def start(self):
        work = os.path.join(self.dir, "work")
        write(os.path.join(work, "sub", "inner.txt"), "x")
        env = helpers.launcher_env(self.home, HOPEN_ICONS="off")
        for name in [n for n in env if n.startswith("HOPEN_") and n != "HOPEN_ICONS"]:
            del env[name]
        pid, self.fd = pty.fork()
        if pid == 0:
            os.chdir(work)
            os.execve(str(helpers.BIN), [str(helpers.BIN), "--tree-here", work], env)
        import fcntl
        import termios
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", 20, 70, 0, 0))
        self.pid = pid
        self.addCleanup(self.stop)

    def stop(self):
        try:
            os.kill(self.pid, 9)
            os.waitpid(self.pid, 0)
        except OSError:
            pass

    def read_until(self, text, seconds=8, answer=None):
        """Read the output until TEXT shows. ANSWER is (question, reply): the
        reply goes to the program when the question shows, as a terminal does."""
        data, end = b"", time.time() + seconds
        while text.encode() not in data and time.time() < end:
            if select.select([self.fd], [], [], 0.2)[0]:
                try:
                    data += os.read(self.fd, 65536)
                except OSError:
                    break
                if answer and answer[0].encode() in data:
                    os.write(self.fd, answer[1])
                    answer = None
        return data.decode("utf-8", "replace")

    def test_a_new_theme_of_herdr_redraws_the_open_tree(self):
        self.herdr('[theme]\nname = "nord"\n')
        self.start()
        first = self.read_until(rgb(mode.palette("nord")["accent"]))
        self.assertIn(rgb(mode.palette("nord")["accent"]), first, "the first frame has the theme of Herdr")
        self.herdr('[theme]\nname = "gruvbox"\n')
        later = os.stat(os.path.join(self.home, ".config", "herdr", "config.toml")).st_mtime_ns + 10**9
        os.utime(os.path.join(self.home, ".config", "herdr", "config.toml"), ns=(later, later))
        change = self.read_until(rgb(mode.palette("gruvbox")["accent"]))
        self.assertIn(rgb(mode.palette("gruvbox")["accent"]), change, "the tree draws again with the new theme")
        os.write(self.fd, b"q")

    def test_the_computer_changing_its_mode_redraws_the_open_tree(self):
        self.herdr(WatchTest.AUTO)
        self.start()
        dark = ("\033]11;?", b"\033]11;rgb:1b1b/1313/1313\033\\")
        first = self.read_until(rgb(mode.palette("tokyo-night")["accent"]), answer=dark)
        self.assertIn(rgb(mode.palette("tokyo-night")["accent"]), first, "a dark terminal: the dark theme")
        # The terminal answers the next question with a light background.
        light = self.read_until(rgb(mode.palette("tokyo-night-day")["accent"]), seconds=8,
                                answer=("\033]11;?", b"\033]11;rgb:e1e1/e2e2/e7e7\033\\"))
        self.assertIn(rgb(mode.palette("tokyo-night-day")["accent"]), light, "the light theme after the change")
        os.write(self.fd, b"q")


if __name__ == "__main__":
    unittest.main()
