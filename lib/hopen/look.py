"""The theme and the accent color of Herdr, for the palette.

"herdspace theme" and "herdspace color" change them, and
lib/herdspace/theme.sh has the same lists. The palette shows a sample of each
theme and color, so that a person can choose by the look.
"""
from . import prefix, ui

# The built-in themes of Herdr 0.9.5, each with its background and its accent,
# from the public palette of the theme. The terminal theme uses the colors of
# the terminal, so it has no sample.
THEMES = [
    ("catppuccin", "#1e1e2e", "#cba6f7"),
    ("catppuccin-latte", "#eff1f5", "#8839ef"),
    ("terminal", "", ""),
    ("tokyo-night", "#1a1b26", "#7aa2f7"),
    ("tokyo-night-day", "#e1e2e7", "#2e7de9"),
    ("dracula", "#282a36", "#bd93f9"),
    ("nord", "#2e3440", "#88c0d0"),
    ("gruvbox", "#282828", "#fabd2f"),
    ("gruvbox-light", "#fbf1c7", "#b57614"),
    ("one-dark", "#282c34", "#61afef"),
    ("one-light", "#fafafa", "#4078f2"),
    ("solarized", "#002b36", "#268bd2"),
    ("solarized-light", "#fdf6e3", "#268bd2"),
    ("kanagawa", "#1f1f28", "#7e9cd8"),
    ("kanagawa-lotus", "#f2ecbc", "#4d699b"),
    ("rose-pine", "#191724", "#ebbcba"),
    ("rose-pine-dawn", "#faf4ed", "#d7827e"),
    ("vesper", "#101010", "#ffc799"),
]
THEME_DEFAULT = "dracula"
# Herdr uses catppuccin when the configuration names no theme.
HERDR_THEME = "catppuccin"

# The accent colors, as COLORS in lib/herdspace/theme.sh.
COLORS = [
    ("red", "#ef4444"),
    ("orange", "#f97316"),
    ("yellow", "#eab308"),
    ("green", "#22c55e"),
    ("teal", "#14b8a6"),
    ("cyan", "#06b6d4"),
    ("blue", "#3b82f6"),
    ("purple", "#a855f7"),
    ("pink", "#ec4899"),
]


def theme(home):
    return prefix.value(home, "theme", "name") or HERDR_THEME


def accent(home):
    """The accent color, as #rrggbb, or "" for the color of the theme."""
    return prefix.value(home, "theme.custom", "accent")


def color_name(value):
    """The name of a color of the list, or the value. "" is the theme color."""
    if not value:
        return "theme color"
    return next((name for name, hex_value in COLORS if hex_value == value.lower()), value)


def _bg(color):
    h = color.lstrip("#")
    return "\033[48;2;%d;%d;%dm" % (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def sample(background, color, colors):
    """A small sample: the background with the color on it. With no color in
    the menu, or with no value, two spaces."""
    if not colors or not color:
        return "    "
    return (_bg(background) if background else "") + ui.sgr(color) + " ██ " + ui.RESET


def theme_rows(now, colors):
    rows = [f"random\t{sample('', '', colors)} Random     a theme that is not the current one"]
    for name, background, color in THEMES:
        mark = "  (now)" if name == now else ""
        rows.append(f"{name}\t{sample(background, color, colors)} {name}{mark}")
    return "\n".join(rows)


def view_rows(now, colors):
    """The rows of the menu for the theme of the viewer, the tree, and the
    reader: follow Herdr first, then each theme with a sample. NOW is the
    saved choice, herdr or a theme name."""
    rows = [f"herdr\t{sample('', '', colors)} herdr      follow the theme of Herdr" + ("  (now)" if now == "herdr" else "")]
    for name, background, color in THEMES:
        mark = "  (now)" if name == now else ""
        rows.append(f"{name}\t{sample(background, color, colors)} {name}{mark}")
    return "\n".join(rows)


def color_rows(now, colors):
    rows = [f"random\t{sample('', '', colors)} Random     a color that is not the current one",
            f"default\t{sample('', '', colors)} Default    the color of the theme" + ("  (now)" if not now else "")]
    for name, value in COLORS:
        mark = "  (now)" if value == now else ""
        rows.append(f"{name}\t{sample('', value, colors)} %-10s %s{mark}" % (name, value))
    return "\n".join(rows)


def menu_colors():
    """The samples need fzf with color. The numbered menu shows plain text."""
    return ui.has_fzf() and ui.ui_color()


SAMPLE = 'def load(self, path="a\\n", n=MAX):  # TODO: cache'


def style_sample(style, look):
    """A line of code in the syntax style STYLE (herdspace or neovim), in the
    colors of the look LOOK, on the background that the style paints."""
    from . import cells, mode, syntax
    if style == "lazygit":
        return lazy_sample(look)
    before = mode.STYLE
    mode.STYLE = style
    try:
        codes = mode.style_codes(look)
        background = mode.palette(look).get("bg", "") if style == "neovim" else ""
    finally:
        mode.STYLE = before
    spans = syntax.lexer("python").line(SAMPLE, None, style == "neovim")[0]
    out, pos = [], 0
    for start, end, kind in spans:
        out.append(SAMPLE[pos:start])
        out.append(codes.get(kind, "") + SAMPLE[start:end] + "\033[22;39m")
        pos = end
    out.append(SAMPLE[pos:])
    back = cells.bg(background)
    return back + " " + "".join(out).replace("\033[22;39m", "\033[22;39m" + back) + " " + cells.RESET


def lazy_sample(look):
    """A sample of the lazygit look in the colors of LOOK: a green frame with
    its title, a chosen row on blue with git codes, and the colors of an added
    and a removed line."""
    from . import cells, mode
    before = mode.STYLE
    mode.STYLE = "lazygit"  # The colors of the theme, not of the Neovim scheme.
    try:
        p = mode.palette(look)
        colors = mode.lazy_colors(look)
        row = cells.bg(mode.lazygit_row(p))
    finally:
        mode.STYLE = before
    reset = cells.RESET
    frame = ui.sgr(p["green"]) + cells.BOLD + "\u256d Files \u2500\u256e" + reset
    chosen = row + " " + mode.lazy_code("M ", colors) + row + " main.py " + reset
    other = " " + mode.lazy_code(" M", colors) + " util.py " + reset
    return (frame + " " + chosen + other + ui.sgr(p["green"]) + "+ added " + ui.sgr(p["red"]) + "- removed" + reset)


def style_rows(now, look, colors):
    """The rows of the menu for the syntax style: each style with a sample of
    its colors. NOW is the saved choice."""
    from . import syntaxstyle
    rows = []
    for name in syntaxstyle.STYLES:
        mark = "  (now)" if name == now else ""
        text = f"{name:<10} {syntaxstyle.LABELS[name]}{mark}"
        rows.append(f"{name}\t{text}")
        if colors:
            rows.append(f"{name}\t   {style_sample(name, look)}")
    return "\n".join(rows)
