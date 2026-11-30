"""The colors of the views of the palette: the disks, the memory, Docker, the
ports, and the other results. Each color has a meaning, so that a person sees
the state at once:

- the title of a view: the accent of the theme, bold
- the header of a table: bold and dim
- a name, such as a container, a mount, or a program: cyan
- good, warning, and bad: green, yellow, and red
- secondary text, such as a folder or a time: dim

The colors come from the Dracula theme of the setup, as the menus do. With
NO_COLOR, or when the output is not a terminal, each function returns the
text with no change. Callers pad a column first and color it after, so the
codes do not change the widths of a table.
"""
import re
import sys

from . import ui

GREEN = "#50fa7b"
YELLOW = "#f1fa8c"
RED = "#ff5555"
CYAN = "#8be9fd"
ORANGE = "#ffb86c"
BOLD = "\033[1m"


def on():
    """True when the views can use color: a terminal, and no NO_COLOR."""
    try:
        return ui.ui_color() and sys.stdout.isatty()
    except (AttributeError, ValueError):
        return False


def color(text, hex_color, bold=False):
    if not text or not on():
        return text
    return (BOLD if bold else "") + ui.sgr(hex_color) + text + ui.RESET


def title(text):
    return color(text, ui.UI_ACCENT, bold=True)


def head(text):
    return color(text, ui.UI_DIM, bold=True)


def name(text):
    return color(text, CYAN)


def dim(text):
    return color(text, ui.UI_DIM)


def good(text):
    return color(text, GREEN)


def warn(text):
    return color(text, YELLOW)


def bad(text):
    return color(text, RED)


def strong(text):
    return color(text, ui.UI_FG, bold=True)


def level(text, value, warn_at, bad_at, calm=False):
    """TEXT in green below WARN_AT, in yellow below BAD_AT, else in red. With
    CALM, a value below WARN_AT keeps the plain color, as in a long list of
    processes, so that only the high values stand out."""
    if value >= bad_at:
        return bad(text)
    if value >= warn_at:
        return warn(text)
    return text if calm else good(text)


def free_level(text, percent):
    """TEXT for a free share, such as the available memory: low is bad."""
    if percent < 10:
        return bad(text)
    return warn(text) if percent < 25 else good(text)


def number(text):
    """The number at the start of TEXT, such as 12.5 in "12.5%", or 0."""
    found = re.match(r"\s*(\d+(?:\.\d+)?)", text)
    return float(found.group(1)) if found else 0.0


def path(text):
    """A path with its folder dim and its last part bright, as VS Code shows it."""
    if not on() or "/" not in text.rstrip("/"):
        return text
    folder, _, last = text.rstrip("/").rpartition("/")
    return dim(folder + "/") + last + ("/" if text.endswith("/") else "")


def none(clear=False):
    """The text for an empty view. CLEAR means that empty is good, as with no
    failed service."""
    return "  " + (good("None.") if clear else dim("None."))


def columns(header):
    """The (name, start, end) of each column of a table HEADER whose columns
    have two or more spaces between them, as docker prints them. The end of
    the last column is None."""
    found = [(m.group(0), m.start()) for m in re.finditer(r"\S+(?: \S+)*", header)]
    return [(text, start, found[i + 1][1] if i + 1 < len(found) else None) for i, (text, start) in enumerate(found)]


def table(lines, looks):
    """Color a table of left-aligned columns. LINES[0] is the header, and LOOKS
    maps the name of a column to a function that colors one value. The header
    becomes bold and dim. The widths do not change."""
    if not lines or not on():
        return list(lines)
    spans = columns(lines[0])
    result = [head(lines[0])]
    for line in lines[1:]:
        parts, cut = [], 0
        for column, start, end in spans:
            if start > len(line):
                break
            if start > cut:
                parts.append(line[cut:start])
            cell = line[start:end] if end is not None else line[start:]
            value = cell.rstrip()
            look = looks.get(column)
            parts.append((look(value) if look and value else value) + cell[len(value):])
            cut = end if end is not None else len(line)
        if cut < len(line):
            parts.append(line[cut:])
        result.append("".join(parts))
    return result
