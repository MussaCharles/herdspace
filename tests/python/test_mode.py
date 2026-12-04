import os
import shutil
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib/ on sys.path)
from hopen import look, markdown, mode, paint, ui

# The backgrounds of the built-in themes of Herdr 0.9.5.
DARK_BACKGROUNDS = ["#1e1e2e", "#1a1b26", "#282a36", "#2e3440", "#282828", "#282c34", "#002b36", "#1f1f28",
                    "#191724", "#101010"]
LIGHT_BACKGROUNDS = ["#eff1f5", "#e1e2e7", "#fbf1c7", "#fafafa", "#fdf6e3", "#f2ecbc", "#faf4ed"]


def luminance(color):
    channels = [int(color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def text_colors(palette):
    """Each color that the text uses, with its name, but not the backgrounds."""
    found = {k: v for k, v in palette.items() if k not in ("bg", "row", "code", "groups") and v}
    found.update({"group " + k: v for k, v in palette["groups"].items()})
    return found


class ModeTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, True)
        self.addCleanup(mode.apply, "dark")

    def config(self, text):
        folder = os.path.join(self.home, ".config", "herdr")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "config.toml"), "w") as f:
            f.write(text)

    def test_the_dark_colors_can_be_read_on_their_background(self):
        p = mode.PALETTES["dark"]
        for name, color in text_colors(p).items():
            self.assertGreaterEqual(contrast(color, p["bg"]), 3.0, name)

    def test_the_light_colors_can_be_read_on_each_light_theme(self):
        p = mode.PALETTES["light"]
        for name, color in text_colors(p).items():
            for background in LIGHT_BACKGROUNDS + [p["bg"]]:
                self.assertGreaterEqual(contrast(color, background), 3.5 if name == "dim" else 4.5,
                                        f"{name} {color} on {background}")
        self.assertGreaterEqual(contrast(p["orange"], p["code"]), 3.0, "the code in the reader")

    def test_the_auto_colors_can_be_read_on_both_kinds_of_theme(self):
        p = mode.PALETTES["auto"]
        self.assertEqual((p["bg"], p["row"], p["fg"], p["code"]), ("", "", "", ""),
                         "the auto mode keeps the text and background colors of the pane")
        for name, color in text_colors(p).items():
            for background in DARK_BACKGROUNDS + LIGHT_BACKGROUNDS:
                self.assertGreaterEqual(contrast(color, background), 3.0, f"{name} {color} on {background}")

    def test_each_palette_has_the_same_groups(self):
        groups = set(mode.PALETTES["dark"]["groups"])
        for name, p in mode.PALETTES.items():
            self.assertEqual(set(p["groups"]), groups, name)
            self.assertEqual(set(p) - {"groups"}, set(mode.PALETTES["dark"]) - {"groups"}, name)

    def test_the_syntax_colors_of_the_viewer_can_be_read(self):
        """The viewer colors code with colors of the palettes: each one passes
        the contrast of its mode, as the tests above check, and no style
        except plain text has the color of the text."""
        for name, p in mode.PALETTES.items():
            colors = mode.syntax_colors(name)
            self.assertEqual(set(colors), set(mode.SYNTAX), name)
            for style, key in mode.SYNTAX.items():
                self.assertIn(key, text_colors(p), f"{name} {style}: {key} is a text color of the palette")
                self.assertTrue(colors[style], f"{name} {style} has a color")
                self.assertNotEqual(colors[style], p["fg"], f"{name} {style} differs from the text")
            for background in {"dark": DARK_BACKGROUNDS[2:3], "light": LIGHT_BACKGROUNDS,
                               "auto": DARK_BACKGROUNDS + LIGHT_BACKGROUNDS}[name]:
                for style, color in colors.items():
                    least = 3.5 if mode.SYNTAX[style] == "dim" and name == "light" else 3.0
                    self.assertGreaterEqual(contrast(color, background), least, f"{name} {style} on {background}")
            self.assertEqual(len({colors["kw"], colors["str"], colors["com"], colors["fn"], colors["type"]}), 5,
                             f"{name}: the main styles differ from each other")

    def test_the_mode_comes_from_the_herdr_configuration(self):
        self.assertEqual(mode.current(self.home), "dark", "no configuration")
        self.config('[theme]\nname = "dracula"\nauto_switch = false\n')
        self.assertEqual(mode.current(self.home), "dark")
        self.config('[theme]\nname = "one-light"\n\n[theme.custom]\nauto_switch = true\n')
        self.assertEqual(mode.current(self.home), "light", "auto_switch of another table does not count")
        self.config('[theme]\nname = "dracula"\nauto_switch = true\ndark_name = "dracula"\n')
        self.assertEqual(mode.current(self.home), "auto")

    def test_the_light_themes_are_the_same_in_bash_and_python(self):
        root = os.path.join(os.path.dirname(__file__), "..", "..")
        with open(os.path.join(root, "lib", "herdspace", "herdrconf.sh")) as f:
            text = f.read()
        line = next(l for l in text.splitlines() if l.startswith("LIGHT_THEMES="))
        self.assertEqual(tuple(line.split("=", 1)[1].strip('"').split()), mode.LIGHT_THEMES)
        themes = {name for name, _, _ in look.THEMES}
        self.assertLessEqual(set(mode.LIGHT_THEMES), themes)

    def test_apply_changes_the_menus_the_views_and_the_reader(self):
        mode.apply("light")
        self.assertEqual(ui.UI_FG, "#4c4f69")
        self.assertEqual(paint.GREEN, mode.PALETTES["light"]["green"])
        self.assertEqual(markdown.HEADING_COLORS[0], mode.PALETTES["light"]["accent"])
        self.assertEqual(ui.group_color("Git"), mode.PALETTES["light"]["groups"]["Git"])
        mode.apply("auto")
        self.assertEqual(ui.sgr(ui.UI_FG), "\033[39m", "the text keeps the color of the terminal")
        self.assertEqual(markdown.bg(markdown.CODE_BG), "")
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NO_COLOR", None)
            colors = ui.fzf_command("Test")[ui.fzf_command("Test").index("--color") + 1]
        self.assertIn("bg:-1", colors)
        self.assertIn("fg+:-1", colors)
        self.assertNotIn(":,", colors + ",")
        mode.apply("dark")
        self.assertEqual(ui.UI_BG, "#282a36")


if __name__ == "__main__":
    unittest.main()
