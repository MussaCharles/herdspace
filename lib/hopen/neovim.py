"""The Neovim style of the code viewer: the look of LazyVim with a color scheme
of Neovim, for people who are used to it (hopen --syntax-style neovim).

A color scheme here is a table of colors by role: the token kinds of the
tokenizer (syntax.py, the "rich" kinds) and the highlight groups of Neovim
that the screens use (Normal, LineNr, CursorLine, CursorLineNr, StatusLine,
Visual, Search, IncSearch, Folded, DiffAdd, DiffChange, DiffDelete, DiffText).
The values are the public palettes of the schemes: Tokyo Night (night and day),
Catppuccin (mocha and latte), Gruvbox (dark and light), Dracula, Solarized
(dark and light), and One (dark and light). Where a scheme gives a group no
color, the color is mixed from its palette, as the scheme does for its own
diff groups.

A theme of Herdr (or of hopen) that has a Neovim scheme gets that scheme, and
any other theme gets Tokyo Night in its dark or its light form, so that the
style looks the same with every theme. palette(look) turns a scheme into a
palette of mode.py, so the viewer, the folder view, the project tree, and the
reader take their colors from it with no change of their own.
"""
from . import mode, ui

# The scheme of each theme.
SCHEME_OF = {
    "tokyo-night": "tokyonight", "tokyo-night-day": "tokyonight-day", "catppuccin": "catppuccin",
    "catppuccin-latte": "catppuccin-latte", "gruvbox": "gruvbox", "gruvbox-light": "gruvbox-light",
    "dracula": "dracula", "solarized": "solarized", "solarized-light": "solarized-light", "one-dark": "one",
    "one-light": "one-light",
}
NAMES = ("tokyonight", "tokyonight-day", "catppuccin", "catppuccin-latte", "gruvbox", "gruvbox-light", "dracula",
         "solarized", "solarized-light", "one", "one-light")
# The syntax styles that the Neovim style colors, besides those of mode.SYNTAX.
STYLES = ("kw", "ctl", "stor", "kwf", "imp", "pre", "ktype", "btype", "type", "fn", "fdef", "ctor", "prop", "param",
          "selfv", "const", "bool", "cb", "num", "str", "esc", "com", "todo", "fixme", "hack", "note", "op", "pun",
          "br", "var", "head", "tag", "add", "del")


# The styles of mode.SYNTAX that this style colors from a group of Neovim:
# (style, role).
EXTRA = [("add", "added"), ("del", "removed"), ("number", "linenr"), ("curnr", "cursor_nr"),
         ("mark_add", "git_add"), ("mark_change", "git_change"), ("mark_delete", "git_delete")]


def mix(front, back, share):
    """The color FRONT over BACK, by SHARE (0 to 1) of FRONT, as #rrggbb."""
    a, b = front.lstrip("#"), back.lstrip("#")
    out = "#"
    for i in (0, 2, 4):
        out += "%02x" % int(round(int(a[i:i + 2], 16) * share + int(b[i:i + 2], 16) * (1 - share)))
    return out


def tokyonight(c, day):
    """Tokyo Night: folke/tokyonight.nvim, the groups of lua/tokyonight."""
    bg = c["bg"]
    return {
        "bg": bg, "fg": c["fg"], "side": c["bg_dark"], "status": c["bg_dark"], "status_fg": c["fg_dark"],
        "cursorline": c["bg_highlight"], "linenr": c["fg_gutter"], "cursor_nr": c["orange"],
        "visual": c["bg_visual"], "search": c["blue0"], "search_fg": c["fg"],
        "incsearch": c["orange"], "incsearch_fg": c["black"], "folded": c["fg_gutter"], "folded_fg": c["blue"],
        "add": c["diff_add"], "change": c["diff_change"], "delete": c["diff_delete"], "text": c["diff_text"],
        "git_add": c["git_add"], "git_change": c["git_change"], "git_delete": c["git_delete"],
        "kw": c["purple"], "ctl": c["magenta"], "stor": c["blue1"], "kwf": c["magenta"], "imp": c["cyan"],
        "pre": c["cyan"], "ktype": mix(c["blue1"], bg, 0.8), "btype": mix(c["blue1"], bg, 0.8), "type": c["blue1"],
        "fn": c["blue"], "fdef": c["blue"], "ctor": c["magenta"], "prop": c["green1"], "param": c["yellow"],
        "selfv": c["red"], "const": c["orange"], "bool": c["orange"], "cb": c["blue1"], "num": c["orange"],
        "str": c["green"], "esc": c["magenta"], "com": c["comment"], "todo": c["blue"], "fixme": c["red1"],
        "hack": c["yellow"], "note": c["teal"], "op": c["blue5"], "pun": c["blue5"], "br": c["fg_dark"],
        "var": c["fg"], "head": c["blue"], "tag": c["magenta"], "added": c["green"], "removed": c["red"],
        "red": c["red"], "green": c["green"], "yellow": c["yellow"], "blue": c["blue"], "cyan": c["cyan"],
        "orange": c["orange"], "purple": c["purple"], "pink": c["magenta"], "code": c["bg_dark"],
        "dim": c["comment"], "accent": c["blue"], "pointer": c["magenta"], "match": c["fg"],
    }


NIGHT = dict(bg="#1a1b26", bg_dark="#16161e", bg_highlight="#292e42", blue="#7aa2f7", blue0="#3d59a1",
             blue1="#2ac3de", blue5="#89ddff", comment="#565f89", cyan="#7dcfff", fg="#c0caf5", fg_dark="#a9b1d6",
             fg_gutter="#3b4261", green="#9ece6a", green1="#73daca", magenta="#bb9af7", orange="#ff9e64",
             purple="#9d7cd8", red="#f7768e", red1="#db4b4b", teal="#1abc9c", yellow="#e0af68", black="#15161e",
             bg_visual="#283457", diff_add="#243e4a", diff_change="#1f2231", diff_delete="#4a272f",
             diff_text="#394b70", git_add="#449dab", git_change="#6183bb", git_delete="#914c54")
DAY = dict(bg="#e1e2e7", bg_dark="#d0d5e3", bg_highlight="#c4c8da", blue="#2e7de9", blue0="#7890dd",
           blue1="#188092", blue5="#006a83", comment="#848cb5", cyan="#007197", fg="#3760bf", fg_dark="#6172b0",
           fg_gutter="#a8aecb", green="#587539", green1="#387068", magenta="#9854f1", orange="#b15c00",
           purple="#7847bd", red="#f52a65", red1="#c64343", teal="#118c74", yellow="#8c6c3e", black="#b4b5b9",
           bg_visual="#b7c1e3", diff_add="#b7ced5", diff_change="#d5d9e4", diff_delete="#dababe",
           diff_text="#92a6d5", git_add="#4197a4", git_change="#506d9c", git_delete="#c47981")


def catppuccin(p):
    """Catppuccin: catppuccin/nvim, its default integrations."""
    base = p["base"]
    return {
        "bg": base, "fg": p["text"], "side": p["mantle"], "status": p["mantle"], "status_fg": p["text"],
        "cursorline": p["surface0"], "linenr": p["surface1"], "cursor_nr": p["lavender"],
        "visual": p["surface1"], "search": mix(p["sky"], base, 0.3), "search_fg": p["text"],
        "incsearch": p["sky"], "incsearch_fg": p["mantle"], "folded": p["surface0"], "folded_fg": p["blue"],
        "add": mix(p["green"], base, 0.18), "change": mix(p["blue"], base, 0.07), "delete": mix(p["red"], base, 0.18),
        "text": mix(p["blue"], base, 0.3), "git_add": p["green"], "git_change": p["blue"], "git_delete": p["red"],
        "kw": p["mauve"], "ctl": p["mauve"], "stor": p["yellow"], "kwf": p["mauve"], "imp": p["mauve"],
        "pre": p["pink"], "ktype": p["yellow"], "btype": p["yellow"], "type": p["yellow"], "fn": p["blue"],
        "fdef": p["blue"], "ctor": p["sapphire"], "prop": p["teal"], "param": p["maroon"], "selfv": p["red"],
        "const": p["peach"], "bool": p["peach"], "cb": p["peach"], "num": p["peach"], "str": p["green"],
        "esc": p["pink"], "com": p["overlay0"], "todo": p["blue"], "fixme": p["red"], "hack": p["yellow"],
        "note": p["teal"], "op": p["sky"], "pun": p["overlay2"], "br": p["overlay2"], "var": p["text"],
        "head": p["blue"], "tag": p["blue"], "added": p["green"], "removed": p["red"], "red": p["red"],
        "green": p["green"], "yellow": p["yellow"], "blue": p["blue"], "cyan": p["teal"], "orange": p["peach"],
        "purple": p["mauve"], "pink": p["pink"], "code": p["mantle"], "dim": p["overlay0"], "accent": p["mauve"],
        "pointer": p["pink"], "match": p["text"],
    }


MOCHA = dict(rosewater="#f5e0dc", flamingo="#f2cdcd", pink="#f5c2e7", mauve="#cba6f7", red="#f38ba8",
             maroon="#eba0ac", peach="#fab387", yellow="#f9e2af", green="#a6e3a1", teal="#94e2d5", sky="#89dceb",
             sapphire="#74c7ec", blue="#89b4fa", lavender="#b4befe", text="#cdd6f4", subtext1="#bac2de",
             overlay2="#9399b2", overlay1="#7f849c", overlay0="#6c7086", surface2="#585b70", surface1="#45475a",
             surface0="#313244", base="#1e1e2e", mantle="#181825", crust="#11111b")
LATTE = dict(rosewater="#dc8a78", flamingo="#dd7878", pink="#ea76cb", mauve="#8839ef", red="#d20f39",
             maroon="#e64553", peach="#fe640b", yellow="#df8e1d", green="#40a02b", teal="#179299", sky="#04a5e5",
             sapphire="#209fb5", blue="#1e66f5", lavender="#7287fd", text="#4c4f69", subtext1="#5c5f77",
             overlay2="#7c7f93", overlay1="#8c8fa1", overlay0="#9ca0b0", surface2="#acb0be", surface1="#bcc0cc",
             surface0="#ccd0da", base="#eff1f5", mantle="#e6e9ef", crust="#dce0e8")


def gruvbox(p, dark):
    """Gruvbox: ellisonleao/gruvbox.nvim."""
    if dark:
        bg, bg1, bg2, fg, fg4, gray = p["dark0"], p["dark1"], p["dark2"], p["light1"], p["light4"], p["gray"]
        red, green, yellow, blue, purple, aqua, orange = (p["bright_red"], p["bright_green"], p["bright_yellow"],
                                                          p["bright_blue"], p["bright_purple"], p["bright_aqua"],
                                                          p["bright_orange"])
        lines, visual = p["dark4"], p["dark3"]
    else:
        bg, bg1, bg2, fg, fg4, gray = p["light0"], p["light1"], p["light2"], p["dark1"], p["dark4"], p["gray"]
        red, green, yellow, blue, purple, aqua, orange = (p["faded_red"], p["faded_green"], p["faded_yellow"],
                                                          p["faded_blue"], p["faded_purple"], p["faded_aqua"],
                                                          p["faded_orange"])
        lines, visual = p["light4"], p["light2"]
    return {
        "bg": bg, "fg": fg, "side": bg1, "status": bg1, "status_fg": fg, "cursorline": bg1, "linenr": lines,
        "cursor_nr": yellow, "visual": visual, "search": yellow, "search_fg": bg, "incsearch": orange,
        "incsearch_fg": bg, "folded": bg1, "folded_fg": gray, "add": mix(green, bg, 0.2),
        "change": mix(aqua, bg, 0.18), "delete": mix(red, bg, 0.2), "text": mix(yellow, bg, 0.35),
        "git_add": green, "git_change": aqua, "git_delete": red,
        "kw": red, "ctl": red, "stor": orange, "kwf": red, "imp": aqua, "pre": aqua, "ktype": yellow, "btype": yellow,
        "type": yellow, "fn": green, "fdef": green, "ctor": yellow, "prop": blue, "param": blue, "selfv": orange,
        "const": purple, "bool": purple, "cb": purple, "num": purple, "str": green, "esc": red, "com": gray,
        "todo": blue, "fixme": red, "hack": yellow, "note": aqua, "op": fg, "pun": fg4, "br": fg4, "var": fg,
        "head": green, "tag": aqua, "added": green, "removed": red, "red": red, "green": green, "yellow": yellow,
        "blue": blue, "cyan": aqua, "orange": orange, "purple": purple, "pink": purple, "code": bg2, "dim": gray,
        "accent": yellow, "pointer": orange, "match": fg,
    }


GRUVBOX = dict(dark0="#282828", dark1="#3c3836", dark2="#504945", dark3="#665c54", dark4="#7c6f64", light0="#fbf1c7",
               light1="#ebdbb2", light2="#d5c4a1", light3="#bdae93", light4="#a89984", bright_red="#fb4934",
               bright_green="#b8bb26", bright_yellow="#fabd2f", bright_blue="#83a598", bright_purple="#d3869b",
               bright_aqua="#8ec07c", bright_orange="#fe8019", faded_red="#9d0006", faded_green="#79740e",
               faded_yellow="#b57614", faded_blue="#076678", faded_purple="#8f3f71", faded_aqua="#427b58",
               faded_orange="#af3a03", gray="#928374")


def dracula():
    """Dracula: Mofiqul/dracula.nvim."""
    bg, fg, sel = "#282a36", "#f8f8f2", "#44475a"
    cyan, green, orange, pink, purple, red, yellow, comment = ("#8be9fd", "#50fa7b", "#ffb86c", "#ff79c6", "#bd93f9",
                                                                "#ff5555", "#f1fa8c", "#6272a4")
    return {
        "bg": bg, "fg": fg, "side": "#21222c", "status": "#21222c", "status_fg": fg, "cursorline": "#3e4452",
        "linenr": "#4b5263", "cursor_nr": fg, "visual": sel, "search": "#3e4452", "search_fg": fg,
        "incsearch": orange, "incsearch_fg": "#191a21", "folded": "#3e4452", "folded_fg": comment,
        "add": mix(green, bg, 0.2), "change": mix("#ffb86c", bg, 0.12), "delete": mix(red, bg, 0.22),
        "text": mix(purple, bg, 0.3), "git_add": green, "git_change": cyan, "git_delete": red,
        "kw": pink, "ctl": pink, "stor": pink, "kwf": pink, "imp": pink, "pre": pink, "ktype": cyan, "btype": cyan,
        "type": cyan, "fn": green, "fdef": green, "ctor": cyan, "prop": fg, "param": orange, "selfv": purple,
        "const": purple, "bool": purple, "cb": purple, "num": purple, "str": yellow, "esc": cyan, "com": comment,
        "todo": cyan, "fixme": red, "hack": orange, "note": green, "op": pink, "pun": fg, "br": fg, "var": fg,
        "head": purple, "tag": pink, "added": green, "removed": red, "red": red, "green": green, "yellow": yellow,
        "blue": "#6272a4", "cyan": cyan, "orange": orange, "purple": purple, "pink": pink, "code": "#21222c",
        "dim": comment, "accent": purple, "pointer": pink, "match": "#ffffff",
    }


ONE = {
    "dark": dict(bg0="#282c34", bg1="#31353f", bg2="#393f4a", bg3="#3b3f4c", bg_d="#21252b", fg="#abb2bf",
                 purple="#c678dd", green="#98c379", orange="#d19a66", blue="#61afef", yellow="#e5c07b",
                 cyan="#56b6c2", red="#e86671", grey="#5c6370", light_grey="#848b98", bg_yellow="#ebd09c",
                 diff_add="#31392b", diff_delete="#382b2c", diff_change="#1c3448", diff_text="#2c5372"),
    "light": dict(bg0="#fafafa", bg1="#f0f0f0", bg2="#e6e6e6", bg3="#dcdcdc", bg_d="#c9c9c9", fg="#383a42",
                  purple="#a626a4", green="#50a14f", orange="#c18401", blue="#4078f2", yellow="#986801",
                  cyan="#0184bc", red="#e45649", grey="#a0a1a7", light_grey="#818387", bg_yellow="#e2c792",
                  diff_add="#e2fbe4", diff_delete="#fce2e5", diff_change="#e2ecfb", diff_text="#cad3e0"),
}


def one(p):
    """One: navarasu/onedark.nvim (the styles dark and light)."""
    fg = p["fg"]
    return {
        "bg": p["bg0"], "fg": fg, "side": p["bg_d"], "status": p["bg_d"], "status_fg": fg, "cursorline": p["bg1"],
        "linenr": p["grey"], "cursor_nr": fg, "visual": p["bg3"], "search": p["bg2"], "search_fg": fg,
        "incsearch": p["bg_yellow"], "incsearch_fg": p["bg0"], "folded": p["bg1"], "folded_fg": p["light_grey"],
        "add": p["diff_add"], "change": p["diff_change"], "delete": p["diff_delete"], "text": p["diff_text"],
        "git_add": p["green"], "git_change": p["blue"], "git_delete": p["red"],
        "kw": p["purple"], "ctl": p["purple"], "stor": p["purple"], "kwf": p["purple"], "imp": p["purple"],
        "pre": p["purple"], "ktype": p["yellow"], "btype": p["yellow"], "type": p["yellow"], "fn": p["blue"],
        "fdef": p["blue"], "ctor": p["yellow"], "prop": p["red"], "param": p["red"], "selfv": p["red"],
        "const": p["cyan"], "bool": p["orange"], "cb": p["orange"], "num": p["orange"], "str": p["green"],
        "esc": p["cyan"], "com": p["grey"], "todo": p["blue"], "fixme": p["red"], "hack": p["yellow"],
        "note": p["cyan"], "op": fg, "pun": fg, "br": fg, "var": fg, "head": p["blue"], "tag": p["red"],
        "added": p["green"], "removed": p["red"], "red": p["red"], "green": p["green"], "yellow": p["yellow"],
        "blue": p["blue"], "cyan": p["cyan"], "orange": p["orange"], "purple": p["purple"], "pink": p["purple"],
        "code": p["bg_d"], "dim": p["grey"], "accent": p["blue"], "pointer": p["purple"], "match": fg,
    }


def solarized(dark):
    """Solarized: the palette of Ethan Schoonover, with the groups of its Neovim ports."""
    if dark:
        bg, bg2, fg, em, comment = "#002b36", "#073642", "#839496", "#93a1a1", "#586e75"
    else:
        bg, bg2, fg, em, comment = "#fdf6e3", "#eee8d5", "#657b83", "#586e75", "#93a1a1"
    yellow, orange, red, magenta, violet, blue, cyan, green = ("#b58900", "#cb4b16", "#dc322f", "#d33682", "#6c71c4",
                                                               "#268bd2", "#2aa198", "#859900")
    return {
        "bg": bg, "fg": fg, "side": bg2, "status": bg2, "status_fg": em, "cursorline": bg2, "linenr": comment,
        "cursor_nr": em, "visual": mix(blue, bg, 0.22), "search": yellow, "search_fg": bg, "incsearch": orange,
        "incsearch_fg": bg, "folded": bg2, "folded_fg": fg, "add": mix(green, bg, 0.2), "change": mix(blue, bg, 0.14),
        "delete": mix(red, bg, 0.2), "text": mix(blue, bg, 0.3), "git_add": green, "git_change": blue,
        "git_delete": red,
        "kw": green, "ctl": green, "stor": yellow, "kwf": green, "imp": orange, "pre": orange, "ktype": yellow,
        "btype": yellow, "type": yellow, "fn": blue, "fdef": blue, "ctor": yellow, "prop": fg, "param": fg,
        "selfv": red, "const": cyan, "bool": cyan, "cb": cyan, "num": cyan, "str": cyan, "esc": red, "com": comment,
        "todo": magenta, "fixme": red, "hack": yellow, "note": green, "op": green, "pun": fg, "br": fg, "var": fg,
        "head": orange, "tag": blue, "added": green, "removed": red, "red": red, "green": green, "yellow": yellow,
        "blue": blue, "cyan": cyan, "orange": orange, "purple": violet, "pink": magenta, "code": bg2,
        "dim": comment, "accent": blue, "pointer": magenta, "match": em,
    }


def scheme(name):
    """The roles of the color scheme NAME (one of NAMES)."""
    if name == "tokyonight":
        return tokyonight(NIGHT, False)
    if name == "tokyonight-day":
        return tokyonight(DAY, True)
    if name == "catppuccin":
        return catppuccin(MOCHA)
    if name == "catppuccin-latte":
        return catppuccin(LATTE)
    if name == "gruvbox":
        return gruvbox(GRUVBOX, True)
    if name == "gruvbox-light":
        return gruvbox(GRUVBOX, False)
    if name == "dracula":
        return dracula()
    if name == "solarized":
        return solarized(True)
    if name == "solarized-light":
        return solarized(False)
    if name == "one":
        return one(ONE["dark"])
    if name == "one-light":
        return one(ONE["light"])
    raise KeyError(name)


def scheme_name(look):
    """The scheme that the look LOOK gets: its own, or Tokyo Night in the
    kind of the look (dark, or light for a light theme)."""
    if look in SCHEME_OF:
        return SCHEME_OF[look]
    if look in mode.ALIASES and mode.ALIASES[look] == "dark":
        return "dracula"
    if look == "catppuccin-latte":
        return "catppuccin-latte"
    return "tokyonight-day" if mode.kind(look) == "light" else "tokyonight"


_CACHE = {}


def palette(look):
    """The palette (as in mode.PALETTES) of the scheme of LOOK, with the
    colors of the new syntax styles under "syntax", and the groups of Neovim
    under "ui"."""
    name = scheme_name(look)
    found = _CACHE.get(name)
    if found is None:
        s = scheme(name)
        groups = dict(zip(mode.PALETTES["dark"]["groups"], (s["green"], s["cyan"], s["yellow"], s["pink"],
                                                             s["orange"], s["red"], s["purple"], s["blue"],
                                                             s["accent"], s["cyan"], s["blue"], s["green"])))
        found = {
            "bg": s["bg"], "row": s["cursorline"], "fg": s["fg"], "dim": s["dim"], "accent": s["accent"],
            "pointer": s["pointer"], "match": s["match"], "mark": s["green"], "green": s["green"],
            "yellow": s["yellow"], "red": s["red"], "cyan": s["cyan"], "orange": s["orange"], "blue": s["blue"],
            "purple": s["purple"], "pink": s["pink"], "code": s["code"], "groups": groups,
            "syntax": {}, "ui": s, "scheme": name,
        }
        for style, key in [(style, style) for style in STYLES if style not in ("add", "del")] + EXTRA:
            found["syntax"][style] = "s_" + style
            found["s_" + style] = s[key]
        _CACHE[name] = found
    return found


def apply_ui(look):
    """Use the colors of the scheme of LOOK in the menus and the status lines:
    the status line gets StatusLine, a menu the floating window."""
    p = palette(look)
    s = p["ui"]
    ui.UI_BG, ui.UI_ROW, ui.UI_FG, ui.UI_DIM = s["bg"], s["cursorline"], s["fg"], s["dim"]
    ui.UI_ACCENT, ui.UI_POINTER, ui.UI_MATCH, ui.UI_MARK = s["accent"], s["pointer"], s["match"], s["green"]
    ui.UI_STATUS = s["status"]
    ui.GROUP_COLORS = dict(p["groups"])
