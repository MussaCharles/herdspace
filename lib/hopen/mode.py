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

On top of the three modes, each built-in theme of Herdr has its own palette
(themes.py). The "look" of a screen is a mode (dark, light, auto) or the name
of a theme. look() chooses it: the theme of hopen (hopen --theme), or else the
theme of Herdr, and with auto_switch the theme of the dark or the light mode,
as the terminal says (Watch asks it). Dracula, Catppuccin Latte, and the
terminal theme use the dark, light, and auto palettes below, which have the
colors of the earlier releases.
"""
import os
import re

from . import prefix, syntaxstyle, themes, ui

# The built-in light themes of Herdr 0.9.5, as LIGHT_THEMES in
# lib/herdspace/herdrconf.sh.
LIGHT_THEMES = themes.LIGHT_THEMES
# The themes whose palette is one of the modes.
ALIASES = {"dracula": "dark", "catppuccin-latte": "light", "terminal": "auto"}

# Each palette: the menus (bg, row, fg, dim, accent, pointer, match, mark), the
# views of the palette (green, yellow, red, cyan, orange), the reader (pink,
# code), and a color for each group of the palette. An empty color is the
# color of the terminal.
PALETTES = {
    "dark": {
        "bg": "#282a36", "row": "#45475a", "fg": "#f8f8f2", "dim": "#6272a4", "accent": "#bd93f9",
        "pointer": "#ff79c6", "match": "#ffffff", "mark": "#50fa7b",
        "green": "#50fa7b", "yellow": "#f1fa8c", "red": "#ff5555", "cyan": "#8be9fd", "orange": "#ffb86c",
        "blue": "#4e82ef", "purple": "#bd93f9", "pink": "#ff79c6", "code": "#343746",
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
        "blue": "#0b56ec", "purple": "#8230ee", "pink": "#b81c8e", "code": "#dce0e8",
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
        "blue": "#457bee", "purple": "#9d5ef6", "pink": "#f8008f", "code": "",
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


# The syntax style and the painted background (syntaxstyle.py), read by look()
# and by configure(). The default is the herdspace style on the terminal.
STYLE = "herdspace"
PAINT = False


def configure(home, env=None):
    """Read the syntax style and the background settings. Returns True when
    one of them changed."""
    global STYLE, PAINT
    style = syntaxstyle.setting(home, "style", env)
    paint = syntaxstyle.painted(style, syntaxstyle.setting(home, "background", env))
    changed = (style, paint) != (STYLE, PAINT)
    STYLE, PAINT = style, paint
    return changed


_CANVAS = {}


def canvas(look):
    """(background code, text color code) that a screen paints over every
    cell, or ("", "") when the background is the one of the terminal."""
    if not PAINT:
        return "", ""
    key = (look, STYLE)
    found = _CANVAS.get(key)
    if found is None:
        from . import cells
        p = palette(look)
        found = _CANVAS[key] = (cells.bg(p.get("bg", "")), ui.sgr(p.get("fg", "")) if p.get("bg") else "")
    return found


def palette(look):
    """The palette of LOOK: a mode, or the name of a theme of Herdr. An unknown
    name gets the palette of its kind, light for a light theme, else dark. In
    the Neovim style, the palette of the color scheme of the look."""
    if STYLE == "neovim":
        from . import neovim
        return neovim.palette(look)
    look = ALIASES.get(look, look)
    found = PALETTES.get(look) or themes.build(look)
    return found or PALETTES["light" if look in LIGHT_THEMES else "dark"]


def kind(look):
    """dark, light, or auto, for the mode or the theme LOOK."""
    look = ALIASES.get(look, look)
    if look in PALETTES:
        return look
    return "light" if look in LIGHT_THEMES else "dark"


def syntax_colors(look):
    """The color of each style of SYNTAX in LOOK. A theme chooses the color of
    some styles itself."""
    p = palette(look)
    styles = {**SYNTAX, **p.get("syntax", {})}
    return {style: p[key] for style, key in styles.items()}


def style_codes(look):
    """The terminal code of each syntax style in LOOK (the colors of
    tree_colors). In the Neovim style, the markers of a comment (TODO, FIXME,
    NOTE, HACK) are badges: bold, on a background of their color."""
    from . import syntax
    codes = {style: ui.sgr(color) for style, color in tree_colors(look).items()}
    scheme = palette(look).get("ui")
    if scheme:
        from . import cells
        ink = ui.sgr(scheme["bg"])
        for style in syntax.BADGES:
            codes[style] = cells.BOLD + cells.bg(scheme[style]) + ink
    return codes


# The palette color of each git status in the project tree (hopen
# --tree-here), on top of the styles of the code viewer.
TREE = {"t_add": "green", "t_mod": "yellow", "t_new": "cyan", "t_del": "red", "t_conflict": "pink",
        "t_ignored": "dim"}


def tree_colors(look):
    """The color of each style of the project tree in LOOK."""
    p = palette(look)
    return {**syntax_colors(look), **{style: p[key] for style, key in TREE.items()}}


# The palette color of each color family of the file and folder icons
# (icons.py). This table and the palettes are the one place that gives the
# icons their colors: a theme that replaces the palette replaces them too.
ICONS = {"blue": "blue", "cyan": "cyan", "green": "green", "yellow": "yellow", "orange": "orange", "red": "red",
         "purple": "purple", "pink": "pink", "gray": "dim", "folder": "accent"}


def icon_colors(look):
    """The color of each color family of the icons in LOOK."""
    p = palette(look)
    return {family: p[key] for family, key in ICONS.items()}


def herdr_theme(home):
    """(name, auto_switch, dark_name, light_name) of the [theme] table of the
    Herdr configuration. The names are "" when the file has none."""
    try:
        with open(prefix.config_path(home), encoding="utf-8", errors="replace") as handle:
            text = handle.read()
    except OSError:
        return "", False, "", ""
    theme = re.search(r"^\[theme\]\s*$(.*?)(?=^\[|\Z)", text, re.M | re.S)
    body = theme.group(1) if theme else ""

    def value(key):
        found = re.search(rf'^{key}\s*=\s*"([^"]*)"', body, re.M)
        return found.group(1) if found else ""

    return value("name"), bool(re.search(r"^auto_switch\s*=\s*true\b", body, re.M)), value("dark_name"), \
        value("light_name")


def current(home):
    """The mode of the Herdr configuration: auto with auto_switch, light with a
    light theme, else dark."""
    name, auto, _, _ = herdr_theme(home)
    if auto:
        return "auto"
    return "light" if name in LIGHT_THEMES else "dark"


# The theme of hopen ----------------------------------------------------------

FOLLOW = "herdr"  # The setting that follows the theme of Herdr.
CHOICES = (FOLLOW,) + themes.NAMES
FILE = "theme"  # In the hopen configuration folder.


def config_file(home, name):
    """The file NAME of the hopen configuration folder."""
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
    return os.path.join(base, "hopen", name)


def saved(home):
    """The saved theme of hopen: a name of CHOICES. herdr when none is saved."""
    try:
        with open(config_file(home, FILE), encoding="utf-8", errors="replace") as handle:
            value = handle.read().strip().lower()
    except OSError:
        return FOLLOW
    return value if value in CHOICES else FOLLOW


def setting(home, env=None):
    """The theme setting that counts: HOPEN_THEME, or the saved one."""
    env = os.environ if env is None else env
    value = env.get("HOPEN_THEME", "").strip().lower()
    return value if value in CHOICES else saved(home)


def save(home, value):
    """Save the theme setting VALUE, a name of CHOICES."""
    path = config_file(home, FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(value + "\n")


def look(home, appearance="", env=None):
    """The look of the screens: the theme of hopen if the setting names one,
    else the theme of Herdr. With auto_switch, Herdr shows its dark_name theme
    on a dark terminal and its light_name theme on a light one, and
    APPEARANCE ("dark" or "light") says which. With no APPEARANCE yet, the
    look is "auto", the palette that reads well on both."""
    configure(home, env)
    chosen = setting(home, env)
    if chosen != FOLLOW:
        return chosen
    name, auto, dark_name, light_name = herdr_theme(home)
    if auto:
        name = {"dark": dark_name, "light": light_name}.get(appearance) or ""
        if not name:
            return "auto"
    return name or themes.DEFAULT


def appearance_of(color):
    """dark or light, for a background COLOR like #1e1e2e."""
    h = color.lstrip("#")
    channels = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return "light" if 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2] > 0.2 else "dark"


def show(home, value=""):
    """hopen --theme [NAME]: show the theme setting, or save a new one.
    Returns the text to print and the exit code."""
    if value:
        value = value.lower()
        if value not in CHOICES:
            return "Usage: hopen --theme [herdr|NAME]  (names: " + " ".join(CHOICES[1:]) + ")", 2
        save(home, value)
    now = look(home)
    lines = [f"  Theme of hopen: {setting(home)} (the colors now: {now})."]
    if os.environ.get("HOPEN_THEME", "").strip().lower() in CHOICES:
        lines.append("  HOPEN_THEME is set in the environment, and it wins over the saved choice.")
    if not value:
        lines.append("  herdr follows the theme of Herdr. The themes: " + " ".join(CHOICES[1:]) + ".")
    return "\n".join(lines), 0


# A change of the theme ---------------------------------------------------------

ASK_BACKGROUND = "\033]11;?\033\\"  # The terminal answers with its background color.
ASK_EVERY = 1.0  # With auto_switch, a screen asks this often while it is idle.


class Watch:
    """Tells a screen when its look changed: the theme setting, the Herdr
    configuration, or, with auto_switch, the light or dark mode of the
    terminal. The screen calls poll() when it is idle and reply() when the
    terminal answers the question about its background. It reads two file
    times, and writes a question about once a second, only with auto_switch.
    A terminal that does not answer changes nothing."""

    def __init__(self, home, now):
        self.home, self.now = home, now
        self.stamp = self.stamps()
        self.auto = herdr_theme(home)[1]
        self.appearance = ""
        self.asked = 0.0

    def stamps(self):
        out = []
        for path in (prefix.config_path(self.home), config_file(self.home, FILE),
                     config_file(self.home, syntaxstyle.FILES["style"]),
                     config_file(self.home, syntaxstyle.FILES["background"])):
            try:
                out.append(os.stat(path).st_mtime_ns)
            except OSError:
                out.append(0)
        return tuple(out)

    def start(self, write, at):
        """Ask for the background of the terminal, with auto_switch."""
        if self.auto and setting(self.home) == FOLLOW:
            self.asked = at
            write(ASK_BACKGROUND)

    def changed(self):
        """The new look, or None when it did not change. A new syntax style or
        background also counts: the look is the same name, drawn anew."""
        before = (STYLE, PAINT)
        found = look(self.home, self.appearance)
        if found != self.now or (STYLE, PAINT) != before:
            self.now = found
            return found
        return None

    def poll(self, write, at):
        """Look for a change. Returns the new look, or None."""
        stamp = self.stamps()
        found = None
        if stamp != self.stamp:
            self.stamp = stamp
            self.auto = herdr_theme(self.home)[1]
            found = self.changed()
        if self.auto and setting(self.home) == FOLLOW and at - self.asked >= ASK_EVERY:
            self.asked = at
            write(ASK_BACKGROUND)
        return found

    def reply(self, color):
        """The terminal told its background COLOR. Returns the new look, or None."""
        appearance = appearance_of(color)
        if appearance == self.appearance:
            return None
        self.appearance = appearance
        return self.changed()


def mix(top, base, share):
    """The color that is SHARE (0 to 1) of TOP over BASE, as #rrggbb."""
    a, b = top.lstrip("#"), base.lstrip("#")
    return "#" + "".join("%02x" % round(int(a[i:i + 2], 16) * share + int(b[i:i + 2], 16) * (1 - share))
                         for i in (0, 2, 4))


def lazygit_row(p):
    """The background of the chosen row in the lazygit look: the blue of the
    theme over its background, as the blue line of lazygit. The share of the
    blue is the largest (up to one half) that keeps the text of the theme at
    a contrast of 4.5, and its green and red at 3, so that the git codes can be
    read on the row. A theme with no background (auto) gets a middle blue."""
    base = p.get("bg")
    if not base:
        return "#2f5ea8"
    from . import diffview
    share = 0.5
    while share > 0.10:
        row = mix(p["blue"], base, share)
        if (diffview.contrast(p["fg"], row) >= 4.5
                and min(diffview.contrast(p["green"], row), diffview.contrast(p["red"], row)) >= 3.0):
            break
        share -= 0.02
    return mix(p["blue"], base, share)


def lazy_colors(look):
    """The colors of the git codes in the lazygit look: green for a change in
    the index (staged), red for a change that is not staged, and dim for an
    ignored entry."""
    p = palette(look)
    return {"staged": ui.sgr(p["green"]), "unstaged": ui.sgr(p["red"]), "ignored": ui.sgr(p["dim"])}


def lazy_code(code, colors):
    """The two-letter code of git (for example " M", "A ", "??", "UU") in the
    colors of lazygit: the first letter is the index, the second the work tree.
    An untracked file and a conflict are red in both places, as lazygit draws
    them, and an ignored entry is dim."""
    reset = "\033[0m"
    if code == "!!":
        return colors["ignored"] + code + reset
    if code == "??" or code in ("DD", "AU", "UD", "UA", "DU", "AA", "UU"):
        return colors["unstaged"] + code + reset
    first = (colors["staged"] + code[0] + reset) if code[0] != " " else " "
    second = (colors["unstaged"] + code[1] + reset) if code[1] != " " else " "
    return first + second


def apply_ui(look):
    """Use the colors of LOOK in the menus and the status lines."""
    ui.FRAME = STYLE == "lazygit"
    if STYLE == "neovim":
        from . import neovim
        neovim.apply_ui(look)
        return
    ui.UI_STATUS = None
    p = palette(look)
    ui.UI_BG, ui.UI_ROW, ui.UI_FG, ui.UI_DIM = p["bg"], p["row"], p["fg"], p["dim"]
    ui.UI_FOCUS = p["green"]
    if STYLE == "lazygit":
        ui.UI_STATUS = p["row"]  # The status line keeps the row color; the chosen row is blue.
        ui.UI_ROW = lazygit_row(p)
    ui.UI_ACCENT, ui.UI_POINTER, ui.UI_MATCH, ui.UI_MARK = p["accent"], p["pointer"], p["match"], p["mark"]
    ui.GROUP_COLORS = dict(p["groups"])


def apply(look):
    """Use the colors of LOOK in the menus, the views, and the reader."""
    # Imported here, so that the code viewer, which needs only apply_ui, does
    # not load the Markdown renderer.
    from . import markdown, paint
    apply_ui(look)
    p = palette(look)
    paint.GREEN, paint.YELLOW, paint.RED, paint.CYAN, paint.ORANGE = (
        p["green"], p["yellow"], p["red"], p["cyan"], p["orange"])
    markdown.PURPLE, markdown.PINK, markdown.CYAN, markdown.GREEN = p["accent"], p["pink"], p["cyan"], p["green"]
    markdown.YELLOW, markdown.ORANGE, markdown.FG, markdown.DIM = p["yellow"], p["orange"], p["fg"], p["dim"]
    markdown.CODE_BG = p["code"]
    markdown.HEADING_COLORS = [markdown.PURPLE, markdown.PINK, markdown.CYAN, markdown.GREEN, markdown.YELLOW,
                               markdown.ORANGE]
