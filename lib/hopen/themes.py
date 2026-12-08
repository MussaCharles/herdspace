"""The color themes of hopen: one palette for each built-in theme of Herdr.

The viewer (hopen --view), the folder list, the project tree, the Markdown
reader, and the menus use these palettes, so that they look like part of the
same window as Herdr. mode.py turns the name of a theme into a palette.

Each theme has its background, text, selection, dim text (comments), the
colors of its accents, and the syntax colors that its public palette gives to
the keyword, the string, the number, the comment, the function, the type, and
the constant (the style "var"). The git colors (added, changed, new, deleted,
conflict, ignored) and the colors of the file icons come from the accents:
mode.py has the tables. Where a theme has no color of a hue (Nord has no
pink), the nearest accent stands in.

Two themes are not here. Dracula is the "dark" palette and Catppuccin Latte is
the "light" palette of mode.py, which have the colors of the earlier releases.
"terminal" has no colors of its own: it is the "auto" palette, with the colors
of the terminal.

The values are final: a color of the public palette that is not readable
enough (a contrast below 3:1 on the background or on the selection) is moved
toward the text color, and the text is moved toward black or white until it
has 4.5:1 on both. tests/python/test_themes.py checks each pair for each
theme, so a new theme must pass it.
"""

# The light themes of Herdr 0.9.5, as LIGHT_THEMES in lib/herdspace/herdrconf.sh.
LIGHT_THEMES = ("catppuccin-latte", "tokyo-night-day", "gruvbox-light", "one-light", "solarized-light",
                "kanagawa-lotus", "rose-pine-dawn")
# Herdr uses this theme when the configuration names none, as look.HERDR_THEME.
DEFAULT = "catppuccin"

# The order of the colors of a theme, and of its syntax styles.
COLOR_KEYS = ("bg", "fg", "row", "dim", "red", "orange", "yellow", "green", "cyan", "blue", "purple", "pink",
              "accent", "code")
SYNTAX_KEYS = ("kw", "str", "num", "com", "fn", "type", "var", "head")

# name: (the colors, in the order of COLOR_KEYS; the color of each style of SYNTAX_KEYS, by name)
DATA = {
    "catppuccin": ("#1e1e2e #cdd6f4 #313244 #7f849c #f38ba8 #fab387 #f9e2af #a6e3a1 #94e2d5 #89b4fa #cba6f7 #f5c2e7 #cba6f7 #2a2b3c",
                  "purple green orange dim blue yellow red accent"),
    "tokyo-night": ("#1a1b26 #c0caf5 #292e42 #6d77a1 #f7768e #ff9e64 #e0af68 #9ece6a #7dcfff #7aa2f7 #bb9af7 #ff007c #7aa2f7 #262734",
                   "purple green orange dim blue cyan red accent"),
    "tokyo-night-day": ("#e1e2e7 #2d4f9d #c4c8da #576ca9 #c93271 #a95b09 #866a44 #587539 #007197 #2e6dcf #7e53dd #d20065 #2e6dcf #d4d8e2",
                       "purple green orange dim blue cyan red accent"),
    "nord": ("#2e3440 #d8dee9 #434c5e #8e99ad #c78993 #d08770 #ebcb8b #a3be8c #88c0d0 #81a1c1 #b48ead #d49aaa #88c0d0 #3a404c",
            "blue green purple dim cyan yellow orange accent"),
    "gruvbox": ("#282828 #ebdbb2 #3c3836 #928374 #fb4934 #fe8019 #fabd2f #b8bb26 #8ec07c #83a598 #d3869b #d3869b #fabd2f #363532",
               "red green purple dim yellow cyan orange accent"),
    "gruvbox-light": ("#fbf1c7 #3c3836 #ebdbb2 #7c6f64 #9d0006 #af3a03 #a97017 #79740e #427b58 #076678 #8f3f71 #8f3f71 #a97017 #eee4bd",
                     "red green purple dim yellow cyan orange accent"),
    "one-dark": ("#282c34 #abb2bf #3e4451 #888f9c #e06c75 #d19a66 #e5c07b #98c379 #56b6c2 #61afef #c678dd #e06c9f #61afef #31353e",
                "purple green orange dim blue yellow red accent"),
    "one-light": ("#fafafa #383a42 #e5e5e6 #818289 #dd5549 #986801 #ab780b #4c914d #0184bc #4078f2 #a626a4 #ca1243 #4078f2 #eceded",
                 "purple green orange dim blue yellow red accent"),
    "solarized": ("#002b36 #8e9e9f #073642 #697d82 #bd5d5c #bb613a #b58900 #859900 #2aa198 #268bd2 #6d73c3 #be558b #268bd2 #0a333d",
                 "green cyan pink dim blue yellow orange accent"),
    "solarized-light": ("#fdf6e3 #56696f #eee8d5 #78888b #dc322f #cb4b16 #a08218 #7a8d1b #35928d #268bd2 #6c71c4 #d33682 #268bd2 #f1ecdb",
                       "green cyan pink dim blue yellow orange accent"),
    "kanagawa": ("#1f1f28 #dcd7ba #2a2a37 #76756c #e46876 #ffa066 #e6c384 #98bb6c #7fb4ca #7e9cd8 #957fb8 #d27e99 #7e9cd8 #2c2c32",
                "purple green pink dim blue cyan orange accent"),
    "kanagawa-lotus": ("#f2ecbc #545464 #e5ddb0 #7d7c79 #c84053 #b96910 #77713f #6c8450 #607fa2 #4d699b #624c83 #b35b79 #4d699b #e7e1b6",
                      "purple green pink dim blue cyan orange accent"),
    "rose-pine": ("#191724 #e0def4 #26233a #706c88 #eb6f92 #ebbcba #f6c177 #3e8fb0 #9ccfd8 #387893 #c4a7e7 #ebbcba #ebbcba #272533",
                 "blue yellow orange dim purple cyan red accent"),
    "rose-pine-dawn": ("#faf4ed #575279 #f2e9e1 #88839a #b4637a #b3757d #a97c52 #286983 #568f9c #286983 #907aa9 #b3757d #b3757d #efe9e5",
                      "blue yellow orange dim purple cyan red accent"),
    "vesper": ("#101010 #ffffff #232323 #8b8b8b #ff8080 #ffc799 #e6d28a #99ffe4 #8fd6ff #a5c8ff #c9a6ff #ffa6d1 #ffc799 #212121",
              "orange green yellow dim blue cyan pink accent"),
}

# Every theme, in the order of look.THEMES (the order of the menu).
NAMES = ("catppuccin", "catppuccin-latte", "terminal", "tokyo-night", "tokyo-night-day", "dracula", "nord", "gruvbox",
         "gruvbox-light", "one-dark", "one-light", "solarized", "solarized-light", "kanagawa", "kanagawa-lotus",
         "rose-pine", "rose-pine-dawn", "vesper")

# The colors of the groups of the palette (the menus), by the color of the theme.
GROUPS = {
    "Projects": "green", "Workspace and tabs": "cyan", "Layout": "yellow", "Agents": "pink", "Files": "orange",
    "Git": "red", "Sessions": "purple", "Herdr": "blue", "herdspace": "accent", "Network": "cyan",
    "Docker": "blue", "System": "green",
}

_built = {}


def build(name):
    """The palette of the theme NAME, in the form of mode.PALETTES, with the
    extra key "syntax": the color name of each syntax style. None for a name
    that has no palette here."""
    found = _built.get(name)
    if found is not None:
        return found
    if name not in DATA:
        return None
    values, styles = DATA[name]
    c = dict(zip(COLOR_KEYS, values.split()))
    light = name in LIGHT_THEMES
    palette = {
        "bg": c["bg"], "row": c["row"], "fg": c["fg"], "dim": c["dim"], "accent": c["accent"],
        "pointer": c["pink"], "match": "#000000" if light else "#ffffff", "mark": c["green"],
        "green": c["green"], "yellow": c["yellow"], "red": c["red"], "cyan": c["cyan"], "orange": c["orange"],
        "blue": c["blue"], "purple": c["purple"], "pink": c["pink"], "code": c["code"],
        "groups": {group: c[key] for group, key in GROUPS.items()},
        "syntax": dict(zip(SYNTAX_KEYS, styles.split())),
    }
    _built[name] = palette
    return palette
