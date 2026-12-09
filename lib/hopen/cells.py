"""Terminal text: the color codes, the control characters of a file, and the
width of text in terminal cells.

The Markdown renderer, the pager, and the code viewer share these helpers.
This module imports nothing of hopen, so that the code viewer starts fast.
"""
import re
import unicodedata

RESET = "\033[0m"
BOLD = "\033[1m"
CODES = re.compile(r"\033\[[0-9;:]*m|\033\]8;[^\033\x07]*(?:\033\\|\x07)")
# The control characters of a file, also as an entity such as &#27;. The
# renderer removes them, so that a file cannot send its own terminal codes.
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def paint(text, code, fore=""):
    """TEXT with the background CODE (from bg) after each reset, in place of
    each "default background", and before each erase of a line or the screen:
    the cells that an erase clears and the cells after a reset keep the
    background of the screen. FORE (from ui.sgr) is the text color of the
    screen: it also comes after a reset, and in place of each "default text
    color", so that plain text does not take the color of the terminal."""
    both = code + fore
    return (both + text.replace("\033[22;39;49m", "\033[22m" + both).replace("\033[0m", "\033[0m" + both)
            .replace("\033[49m", code).replace("\033[39m", fore or "\033[39m")
            .replace("\033[2K", code + "\033[2K").replace("\033[2J", code + "\033[2J"))


def bg(color):
    """The terminal code for the background color COLOR. An empty COLOR adds
    no background: the auto mode keeps the background of the pane."""
    if not color:
        return ""
    h = color.lstrip("#")
    return "\033[48;2;%d;%d;%dm" % (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def char_width(char):
    """The number of terminal cells of one character: 0, 1, or 2."""
    if unicodedata.combining(char) or char in "\u200b\u200d\ufe0f":
        return 0
    return 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1


def width_of(text):
    """The number of terminal cells that TEXT takes, with no color codes."""
    text = CODES.sub("", text)
    if text.isascii():
        return len(text)
    return sum(char_width(char) for char in text)


def cut(text, cells):
    """The start of plain TEXT that fits in CELLS cells."""
    if text.isascii():
        return text[:max(0, cells)]
    out, used = [], 0
    for char in text:
        size = char_width(char)
        if used + size > cells:
            break
        out.append(char)
        used += size
    return "".join(out)
