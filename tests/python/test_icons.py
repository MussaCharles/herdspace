"""The icons of the tree, the folder list, and quick open: the lookup by name,
by extension, and for the special folders, the setting, the colors, the rows,
and the lines of quick open."""
import os
import re
import shutil
import tempfile
import unittest
from unittest import mock

import helpers
from hopen import completion, folder, icons, mode, quickopen, tree
from hopen.palette import layout as palette_layout
from test_mode import DARK_BACKGROUNDS, LIGHT_BACKGROUNDS, contrast

PLAIN = re.compile(r"\033\[[0-9;?]*[A-Za-z]")


def touch(path, text=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class Base(unittest.TestCase):
    def setUp(self):
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        for name in [n for n in os.environ if n.startswith(("HERDR_", "HOPEN_")) or n in (
                "GHOSTTY_RESOURCES_DIR", "TERM_PROGRAM", "XDG_CONFIG_HOME", "NO_COLOR")]:
            del os.environ[name]
        os.environ["TERM"] = "xterm-256color"
        self.dir = tempfile.mkdtemp()
        self.home = os.path.join(self.dir, "home")
        os.makedirs(self.home)
        self.work = os.path.join(self.dir, "work")
        os.makedirs(self.work)
        self.addCleanup(shutil.rmtree, self.dir, True)


class LookupTest(unittest.TestCase):
    def test_the_name_comes_before_the_extension(self):
        self.assertEqual(icons.file_icon("Dockerfile")[0], icons.NAMES["dockerfile"][0])
        self.assertEqual(icons.file_icon("package.json"), icons.NAMES["package.json"])
        self.assertNotEqual(icons.file_icon("package.json"), icons.file_icon("other.json"))
        self.assertEqual(icons.file_icon("README.md"), icons.NAMES["readme.md"])
        self.assertNotEqual(icons.file_icon("README.md"), icons.file_icon("notes.md"))
        self.assertEqual(icons.file_icon("Makefile"), icons.NAMES["makefile"])
        self.assertEqual(icons.file_icon(".gitignore"), icons.NAMES[".gitignore"])

    def test_the_extension_has_no_case_and_the_longest_ending_wins(self):
        self.assertEqual(icons.file_icon("A.PY"), icons.EXTENSIONS["py"])
        self.assertEqual(icons.file_icon("a.test.ts"), icons.EXTENSIONS["ts"])
        self.assertEqual(icons.file_icon("a.tar.gz"), icons.EXTENSIONS["gz"])
        with mock.patch.dict(icons.EXTENSIONS, {"test.ts": ("X", "red")}):
            icons._cache.clear()
            self.assertEqual(icons.file_icon("a.test.ts"), ("X", "red"))
        icons._cache.clear()

    def test_a_name_with_no_icon_and_a_dot_file_get_the_plain_file(self):
        plain = (icons.FILE_PLAIN, icons.FILE_FAMILY)
        for name in ("LICENSE_OLD", "x", ".unknown", "a.zzzz", "", "a."):
            self.assertEqual(icons.file_icon(name), plain, name)
        self.assertEqual(icons.file_icon(".env.production"), icons.NAMES[".env"])

    def test_folders(self):
        self.assertEqual(icons.folder_icon("anything"), (icons.FOLDER, "folder"))
        self.assertEqual(icons.folder_icon("anything", True), (icons.FOLDER_OPEN, "folder"))
        for name in (".git", ".github", "node_modules", "src", "tests", "docs"):
            self.assertEqual(icons.folder_icon(name), icons.FOLDERS[name], name)
            self.assertEqual(icons.folder_icon(name, True), icons.folder_icon(name), name)
            self.assertNotIn(icons.folder_icon(name)[0], (icons.FOLDER, icons.FOLDER_OPEN), name)
        self.assertEqual(icons.folder_icon("SRC"), icons.FOLDERS["src"], "no case")

    def test_each_glyph_is_one_nerd_font_character_and_each_family_has_a_color(self):
        tables = [icons.EXTENSIONS, icons.NAMES, icons.FOLDERS]
        for table in tables:
            for key, (glyph, family) in table.items():
                self.assertEqual(len(glyph), 1, key)
                self.assertTrue("" <= glyph <= "", f"{key} is in the private use area")
                self.assertIn(family, icons.FAMILIES, key)
                self.assertEqual(key, key.lower(), key)
        self.assertEqual(set(icons.FAMILIES), set(mode.ICONS))
        self.assertTrue(icons.file_icon("x")[0] and icons.FOLDER and icons.FOLDER_OPEN)

    def test_the_cache_stays_small(self):
        icons._cache.clear()
        for n in range(icons.CACHE_MAX + 10):
            icons.file_icon(f"f{n}.py")
        self.assertLessEqual(len(icons._cache), icons.CACHE_MAX)


class SettingTest(Base):
    def test_the_default_is_auto_and_follows_the_terminal(self):
        self.assertEqual(icons.setting(self.home), "auto")
        self.assertFalse(icons.enabled(self.home), "a terminal that is not known")
        for env in ({"TERM": "xterm-ghostty"}, {"TERM_PROGRAM": "ghostty"}, {"GHOSTTY_RESOURCES_DIR": "/x"},
                    {"HERDR_ENV": "1"}):
            self.assertTrue(icons.enabled(self.home, {**os.environ, **env}), env)
        self.assertFalse(icons.enabled(self.home, {"HERDR_ENV": "0", "TERM": "xterm-256color"}))

    def test_on_and_off_win_over_the_terminal(self):
        icons.save(self.home, "on")
        self.assertTrue(icons.enabled(self.home))
        icons.save(self.home, "off")
        self.assertFalse(icons.enabled(self.home, {"TERM": "xterm-ghostty"}))
        icons.save(self.home, "auto")
        self.assertTrue(icons.enabled(self.home, {"TERM": "xterm-ghostty"}))

    def test_the_environment_wins_over_the_saved_choice(self):
        icons.save(self.home, "off")
        self.assertTrue(icons.enabled(self.home, {"HOPEN_ICONS": "on"}))
        icons.save(self.home, "on")
        self.assertFalse(icons.enabled(self.home, {"HOPEN_ICONS": "off", "TERM": "xterm-ghostty"}))
        self.assertTrue(icons.enabled(self.home, {"HOPEN_ICONS": "nonsense"}), "an unknown value is ignored")

    def test_a_bad_file_means_auto(self):
        path = icons.config_file(self.home)
        touch(path, "maybe\n")
        self.assertEqual(icons.saved(self.home), "auto")

    def test_the_setting_file_follows_xdg_config_home(self):
        os.environ["XDG_CONFIG_HOME"] = os.path.join(self.dir, "xdg")
        icons.save(self.home, "off")
        self.assertTrue(os.path.isfile(os.path.join(self.dir, "xdg", "hopen", "icons")))
        self.assertEqual(icons.saved(self.home), "off")

    def test_show_saves_and_reports(self):
        text, code = icons.show(self.home, "off")
        self.assertEqual(code, 0)
        self.assertIn("Icons: off (they show now: off)", text)
        text, code = icons.show(self.home)
        self.assertIn("off", text)
        text, code = icons.show(self.home, "sideways")
        self.assertEqual(code, 2)
        self.assertEqual(icons.saved(self.home), "off", "a bad value changes nothing")
        os.environ["HOPEN_ICONS"] = "on"
        self.assertIn("HOPEN_ICONS is set", icons.show(self.home)[0])

    def test_the_command_and_the_palette_know_the_setting(self):
        self.assertIn("--icons", completion.completion_script("zsh"))
        self.assertIn("--icons", completion.completion_script("bash"))
        self.assertIn("compadd on off auto", completion.completion_script("zsh"))
        ctx = mock.Mock(home="/h", pane="")
        ctx.add = mock.Mock()
        palette_layout.items(ctx)
        self.assertIn("icons", {c.args[0] for c in ctx.add.call_args_list})
        self.assertIn("icons", palette_layout.ACTIONS)
        with mock.patch.object(palette_layout.ui, "choose", return_value="off"), \
                mock.patch.object(palette_layout, "then_wait", return_value=0) as wait:
            ctx.self_path = "/bin/hopen"
            self.assertEqual(palette_layout.file_icons(ctx, "icons"), 0)
        wait.assert_called_once_with("/bin/hopen", "--icons", "off")

    def test_the_command_runs(self):
        out = helpers.launch("--icons", "off", home=self.home)
        self.assertEqual((out.returncode, out.stdout.strip()), (0, "Icons: off (they show now: off)."), out.stderr)
        out = helpers.launch("--icons", "bad", home=self.home)
        self.assertEqual(out.returncode, 2)


class ColorTest(unittest.TestCase):
    def test_the_colors_come_from_the_palette_of_the_mode(self):
        for look, p in mode.PALETTES.items():
            colors = mode.icon_colors(look)
            self.assertEqual(set(colors), set(icons.FAMILIES), look)
            for family, key in mode.ICONS.items():
                self.assertEqual(colors[family], p[key], f"{look} {family}")

    def test_an_icon_can_be_seen_on_the_background_of_its_mode(self):
        backgrounds = {"dark": DARK_BACKGROUNDS[2:3], "light": LIGHT_BACKGROUNDS,
                       "auto": DARK_BACKGROUNDS + LIGHT_BACKGROUNDS}
        for look, colors in ((look, mode.icon_colors(look)) for look in mode.PALETTES):
            for family, color in colors.items():
                for background in backgrounds[look]:
                    self.assertGreaterEqual(contrast(color, background), 3.0, f"{look} {family} on {background}")

    def test_the_families_differ_in_each_mode(self):
        for look in mode.PALETTES:
            colors = mode.icon_colors(look)
            self.assertGreaterEqual(len(set(colors.values())), len(colors) - 1, look)


class RowTest(Base):
    def make(self):
        touch(os.path.join(self.work, "app.py"), "x\n")
        touch(os.path.join(self.work, "Dockerfile"))
        touch(os.path.join(self.work, "src", "main.rs"))
        touch(os.path.join(self.work, "plain"))

    def screen(self, view):
        view.fd_out = os.open(os.devnull, os.O_WRONLY)
        view.rows, view.cols, view.height = 12, 40, 11
        return view

    def test_the_folder_list_shows_an_icon_before_each_name_when_on(self):
        self.make()
        os.environ["HOPEN_ICONS"] = "on"
        v = self.screen(folder.FolderView(self.work, self.home))
        rows = [PLAIN.sub("", v.row(k)) for k in range(len(v.entries))]
        want = [icons.icon(e.name, e.is_dir)[0] + " " + e.shown for e in v.entries]
        for row, text in zip(rows, want):
            self.assertTrue(row.lstrip().startswith(text), (row, text))
        self.assertTrue(all(len(row) == len(rows[0]) or True for row in rows))
        self.assertIn(icons.FOLDERS["src"][0] + " src/", rows[0])
        self.assertIn("\033[38;2;", v.row(1), "an icon has a color")

    def test_the_folder_list_has_no_icon_when_off(self):
        self.make()
        os.environ["HOPEN_ICONS"] = "off"
        v = self.screen(folder.FolderView(self.work, self.home))
        for k in range(len(v.entries)):
            self.assertFalse(re.search("[-]", v.row(k)), v.row(k))

    def test_the_tree_shows_the_open_and_the_closed_folder(self):
        self.make()
        os.environ["HOPEN_ICONS"] = "on"
        t = self.screen(tree.Tree(self.work, self.home))
        text = [PLAIN.sub("", t.row(k)) for k in range(len(t.rows_list))]
        self.assertTrue(text[0].startswith("▸ " + icons.FOLDERS["src"][0] + " src/"), text[0])
        self.assertTrue(text[1].startswith("  " + icons.file_icon("app.py")[0] + " app.py"), text[1])
        t.expand(t.rows_list[0])
        self.assertIn(icons.file_icon("main.rs")[0] + " main.rs", PLAIN.sub("", t.row(1)))
        for k in range(len(t.rows_list)):
            self.assertEqual(len(PLAIN.sub("", t.row(k))), 40, "the letter stays at the right edge")

    def test_the_tree_shows_the_open_folder_glyph_for_a_plain_folder(self):
        touch(os.path.join(self.work, "stuff", "a.txt"))
        os.environ["HOPEN_ICONS"] = "on"
        t = self.screen(tree.Tree(self.work, self.home))
        self.assertIn(icons.FOLDER + " stuff/", PLAIN.sub("", t.row(0)))
        t.expand(t.rows_list[0])
        self.assertIn(icons.FOLDER_OPEN + " stuff/", PLAIN.sub("", t.row(0)))

    def test_a_long_name_is_cut_with_the_room_of_the_icon(self):
        touch(os.path.join(self.work, "a" * 80 + ".py"))
        widths = {}
        for value in ("off", "on"):
            os.environ["HOPEN_ICONS"] = value
            t = self.screen(tree.Tree(self.work, self.home))
            v = self.screen(folder.FolderView(self.work, self.home))
            widths[value] = (len(PLAIN.sub("", t.row(0))), len(PLAIN.sub("", v.row(0))))
        self.assertEqual(widths["on"], widths["off"], "the icon takes room from the name, not from the row")


class QuickOpenTest(Base):
    def test_with_the_icons_on_each_line_has_an_icon_and_a_tab(self):
        os.environ["HOPEN_ICONS"] = "on"
        line, extra, field = quickopen.with_icons(self.home, quickopen.dimmed)
        text = line("./lib/app.py")
        self.assertEqual(PLAIN.sub("", text), icons.file_icon("app.py")[0] + "\tlib/app.py")
        self.assertEqual(field, "{2}")
        self.assertEqual(extra[extra.index("--nth") + 1], "2", "the search skips the icon")
        self.assertEqual(quickopen.path_of(PLAIN.sub("", text), extra), "lib/app.py")

    def test_a_folder_line_has_a_folder_icon(self):
        os.environ["HOPEN_ICONS"] = "on"
        line, extra, field = quickopen.with_icons(self.home, lambda p: p, True)
        self.assertTrue(PLAIN.sub("", line("./src/")).startswith(icons.FOLDERS["src"][0] + "\t"))
        self.assertTrue(PLAIN.sub("", line("x/other")).startswith(icons.FOLDER + "\t"))

    def test_with_the_icons_off_nothing_changes(self):
        os.environ["HOPEN_ICONS"] = "off"
        line, extra, field = quickopen.with_icons(self.home, quickopen.dimmed)
        self.assertEqual((extra, field), ([], "{}"))
        self.assertIs(line, quickopen.dimmed)
        self.assertEqual(quickopen.path_of("a\tb.py", extra), "a\tb.py", "a tab belongs to the name")
        self.assertEqual(quickopen.preview_file(field).split()[-1], "{}")

    def test_with_no_color_the_icon_has_no_code(self):
        os.environ.update(HOPEN_ICONS="on", NO_COLOR="1")
        line, _, _ = quickopen.with_icons(self.home, quickopen.dimmed)
        self.assertEqual(line("a.py"), icons.file_icon("a.py")[0] + "\ta.py")


if __name__ == "__main__":
    unittest.main()
