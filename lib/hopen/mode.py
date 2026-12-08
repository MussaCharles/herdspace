"""The light or dark mode of hopen: the colors of the menus, the views of the
palette, and the reader.

"herdspace mode" writes the mode into the Herdr configuration, and hopen reads
it from there:

- dark: the Dracula colors, as before. Each color has a contrast of at least
  3:1 on the Dracula background.
- light: darker colors for the light themes of Herdr. Each color has a
  contrast of at least 4.5:1 (the dim color 3.5:1) on the darkest light
  background of those themes.
- auto: Herdr changes its theme when the computer changes its mode, and a
  program in a pane cannot ask which mode is on. So the text keeps the color
  of the terminal, the menus keep the background of the pane, and each other
  color has a contrast of at least 3:1 on both a dark and a light background.

tests/python/test_mode.py checks these contrasts.
"""
import re

from . import prefix, ui

# The built-in light themes of Herdr 0.9.5, as LIGHT_THEMES in
# lib/herdspace/herdrconf.sh.
LIGHT_THEMES = ("catppuccin-latte", "tokyo-night-day", "gruvbox-light", "one-light", "solarized-light",
                "kanagawa-lotus", "rose-pine-dawn")

# Each palette: the menus (bg, row, fg, dim, accent, pointer, match, mark), the
# views of the palette (green, yellow, red, cyan, orange), the reader (pink,
# code), and a color for each group of the palette. An empty color is the
# color of the terminal.
PALETTES = {
    "dark": {
        "bg": "#282a36", "row": "#45475a", "fg": "#f8f8f2", "dim": "#6272a4", "accent": "#bd93f9",
        "pointer": "#ff79c6", "match": "#ffffff", "mark": "#50fa7b",
        "green": "#50fa7b", "yellow": "#f1fa8c", "red": "#ff5555", "cyan": "#8be9fd", "orange": "#ffb86c",
        "blue": "#4e82ef", "pink": "#ff79c6", "code": "#343746",
        "groups": {
            "Projects": "#50fa7b", "Workspace and tabs": "#8be9fd", "Layout": "#f1fa8c", "Agents": "#ff79c6",
            "Files": "#ffb86c", "Git": "#ff5555", "Sessions": "#bd93f9", "Herdr": "#4e82ef",
            "herdspace": "#a78bfa", "Network": "#a4ffff", "Docker": "#38bdf8", "System": "#94e2a8",
        },
    },
    "light": {
        "bg": "#eff1f5", "row": "#ccd0da", "fg": "#4c4f69", "dim": "#6c6f85", "accent": "#8230ee",
        "pointer": "#b81c8e", "match": "#000000", "mark": "#2e721f",
        "green": "#2e721f", "yellow": "#8c5912", "red": "#c80e36", "cyan": "#036b95", "orange": "#af4101",
        "blue": "#0b56ec", "pink": "#b81c8e", "code": "#dce0e8",
        "groups": {
            "Projects": "#2e721f", "Workspace and tabs": "#036b95", "Layout": "#8c5912", "Agents": "#b81c8e",
            "Files": "#af4101", "Git": "#c80e36", "Sessions": "#8230ee", "Herdr": "#0b56ec",
            "herdspace": "#2e4dfc", "Network": "#127076", "Docker": "#166e7d", "System": "#3b6b4f",
        },
    },
    "auto": {
        "bg": "", "row": "", "fg": "", "dim": "#6c7baa", "accent": "#9d5ef6",
        "pointer": "#f8008f", "match": "", "mark": "#049629",
        "green": "#049629", "yellow": "#7c8606", "red": "#ff1818", "cyan": "#038daa", "orange": "#c86700",
        "blue": "#457bee", "pink": "#f8008f", "code": "",
        "groups": {
            "Projects": "#049629", "Workspace and tabs": "#038daa", "Layout": "#7c8606", "Agents": "#f8008f",
            "Files": "#c86700", "Git": "#ff1818", "Sessions": "#9d5ef6", "Herdr": "#457bee",
            "herdspace": "#8b66f8", "Network": "#009090", "Docker": "#0789c3", "System": "#289444",
        },
    },
}


# The palette color of each style of the code viewer (hopen --view): the
# syntax colors of syntax.py, the line numbers, and the marks of the git
# changes. They are colors of the palettes, so the contrast tests of the
# palettes cover them.
SYNTAX = {
    "kw": "pink", "str": "yellow", "num": "accent", "com": "dim", "fn": "green", "type": "cyan", "var": "orange",
    "head": "accent", "add": "green", "del": "red", "number": "dim",
    "mark_add": "green", "mark_change": "cyan", "mark_delete": "red",
}


def syntax_colors(mode):
    """The color of each style of SYNTAX in MODE."""
    p = PALETTES.get(mode, PALETTES["dark"])
    return {style: p[key] for style, key in SYNTAX.items()}


# The palette color of each git status in the project tree (hopen
# --tree-here), on top of the styles of the code viewer.
TREE = {"t_add": "green", "t_mod": "yellow", "t_new": "cyan", "t_del": "red", "t_conflict": "pink",
        "t_ignored": "dim"}


def tree_colors(mode):
    """The color of each style of the project tree in MODE."""
    p = PALETTES.get(mode, PALETTES["dark"])
    return {**syntax_colors(mode), **{style: p[key] for style, key in TREE.items()}}


# The palette color of each color family of the file and folder icons
# (icons.py). This table and the palettes are the one place that gives the
# icons their colors: a theme that replaces the palette replaces them too.
ICONS = {"blue": "blue", "cyan": "cyan", "green": "green", "yellow": "yellow", "orange": "orange", "red": "red",
         "purple": "accent", "pink": "pink", "gray": "dim", "folder": "accent"}


def icon_colors(mode):
    """The color of each color family of the icons in MODE."""
    p = PALETTES.get(mode, PALETTES["dark"])
    return {family: p[key] for family, key in ICONS.items()}


def current(home):
    """The mode of the Herdr configuration: auto with auto_switch, light with a
    light theme, else dark."""
    try:
        with open(prefix.config_path(home), encoding="utf-8", errors="replace") as handle:
            text = handle.read()
    except OSError:
        return "dark"
    theme = re.search(r"^\[theme\]\s*$(.*?)(?=^\[|\Z)", text, re.M | re.S)
    body = theme.group(1) if theme else ""
    if re.search(r"^auto_switch\s*=\s*true\b", body, re.M):
        return "auto"
    name = re.search(r'^name\s*=\s*"([^"]*)"', body, re.M)
    return "light" if name and name.group(1) in LIGHT_THEMES else "dark"


def apply_ui(mode):
    """Use the colors of MODE in the menus and the status lines."""
    p = PALETTES.get(mode, PALETTES["dark"])
    ui.UI_BG, ui.UI_ROW, ui.UI_FG, ui.UI_DIM = p["bg"], p["row"], p["fg"], p["dim"]
    ui.UI_ACCENT, ui.UI_POINTER, ui.UI_MATCH, ui.UI_MARK = p["accent"], p["pointer"], p["match"], p["mark"]
    ui.GROUP_COLORS = dict(p["groups"])


def apply(mode):
    """Use the colors of MODE in the menus, the views, and the reader."""
    # Imported here, so that the code viewer, which needs only apply_ui, does
    # not load the Markdown renderer.
    from . import markdown, paint
    apply_ui(mode)
    p = PALETTES.get(mode, PALETTES["dark"])
    paint.GREEN, paint.YELLOW, paint.RED, paint.CYAN, paint.ORANGE = (
        p["green"], p["yellow"], p["red"], p["cyan"], p["orange"])
    markdown.PURPLE, markdown.PINK, markdown.CYAN, markdown.GREEN = p["accent"], p["pink"], p["cyan"], p["green"]
    markdown.YELLOW, markdown.ORANGE, markdown.FG, markdown.DIM = p["yellow"], p["orange"], p["fg"], p["dim"]
    markdown.CODE_BG = p["code"]
    markdown.HEADING_COLORS = [markdown.PURPLE, markdown.PINK, markdown.CYAN, markdown.GREEN, markdown.YELLOW,
                               markdown.ORANGE]
