"""The git changes of the code viewer as background colors, as the diff view of
VS Code shows them: a green background for an added line, a soft green for a
changed line with a stronger green on the changed characters, and the deleted
lines as lines of their own with a red background.

Three modes, in the setting: "full" (the backgrounds and the deleted lines, the
default), "colors" (the backgrounds, no deleted lines), and "strip" (only the
colored strip in the gutter). HOPEN_DIFF in the environment wins. Else the file
diff of the hopen configuration folder holds the mode, which "hopen --diff"
and the key D write.

This module has the parts that do not draw: the setting, the hunks of the
output of "git diff -U0", the changed characters of a pair of lines, and the
colors of a theme. The viewer imports it at start, so it imports only os and
re, and mode when it reads a file.
"""
import os
import re

CHOICES = ("full", "colors", "strip")
DEFAULT = "full"
FILE = "diff"  # In the hopen configuration folder.
LABELS = {"full": "the changes with the deleted lines", "colors": "the changes as colors, with no deleted lines",
          "strip": "the strip of the changes only"}
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


# The setting ----------------------------------------------------------------

def config_file(home):
    """The file that holds the setting."""
    from . import mode
    return mode.config_file(home, FILE)


def saved(home):
    """The saved mode, or the default."""
    try:
        with open(config_file(home), encoding="utf-8", errors="replace") as handle:
            value = handle.read().strip().lower()
    except OSError:
        return DEFAULT
    return value if value in CHOICES else DEFAULT


def setting(home, env=None):
    """The mode that counts: HOPEN_DIFF, or the saved mode."""
    env = os.environ if env is None else env
    value = env.get("HOPEN_DIFF", "").strip().lower()
    return value if value in CHOICES else saved(home)


def save(home, value):
    """Save the mode VALUE."""
    path = config_file(home)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(value + "\n")


def after(value):
    """The mode that the key D chooses after VALUE."""
    return CHOICES[(CHOICES.index(value) + 1) % len(CHOICES)] if value in CHOICES else DEFAULT


def show(home, value=""):
    """hopen --diff [full|colors|strip]: show the setting, or save a new one.
    Returns the text to print and the exit code."""
    if value:
        value = value.lower()
        if value not in CHOICES:
            return "Usage: hopen --diff [full|colors|strip]", 2
        save(home, value)
    text = f"  Git changes in the viewer: {setting(home)} ({LABELS[setting(home)]})."
    if os.environ.get("HOPEN_DIFF", "").strip().lower() in CHOICES:
        text += "\n  HOPEN_DIFF is set in the environment, and it wins over the saved mode."
    return text, 0


# The hunks ------------------------------------------------------------------

class Marks(dict):
    """The marks {line: "add" | "chg" | "del"} of viewer.parse_diff, with the
    hunks of the same output: a list of (old lines, first new line, new lines,
    the old text of the removed lines)."""
    hunks = ()


def parse_hunks(out):
    """The hunks of the output OUT of git diff -U0. The old text of a hunk is
    the list of its removed lines, with no sign."""
    hunks, cur = [], None
    for line in out.split("\n"):
        if line.startswith("@@"):
            m = HUNK.match(line)
            cur = None
            if m:
                cur = (int(m.group(2)) if m.group(2) is not None else 1, int(m.group(3)),
                       int(m.group(4)) if m.group(4) is not None else 1, [])
                hunks.append(cur)
        elif cur is not None and line.startswith("-"):
            cur[3].append(line[1:])
    return hunks


def change_range(old, new):
    """((start, end) in OLD, (start, end) in NEW): the characters between the
    text that the two lines share at the start and at the end. An empty range
    has start == end."""
    n = min(len(old), len(new))
    head = 0
    while head < n and old[head] == new[head]:
        head += 1
    tail = 0
    while tail < n - head and old[-1 - tail] == new[-1 - tail]:
        tail += 1
    return (head, len(old) - tail), (head, len(new) - tail)


# The colors -----------------------------------------------------------------

def _rgb(color):
    h = color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def blend(front, back, share):
    """The color that is SHARE (0 to 1) of FRONT over BACK, as "#rrggbb"."""
    a, b = _rgb(front), _rgb(back)
    return "#%02x%02x%02x" % tuple(round(x * share + y * (1 - share)) for x, y in zip(a, b))


def luminance(color):
    """The relative luminance of a "#rrggbb" color, as WCAG says."""
    def part(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (part(v) for v in _rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    """The contrast ratio of two colors, from 1 to 21."""
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# The backgrounds of an auto theme, which has no known background: a middle tone that
# keeps the text of a dark or of a light terminal readable.
AUTO = {"add": "#357a45", "add_strong": "#47965a", "del": "#a8444d", "del_strong": "#c4505a"}
# The diff colors of the lazygit look: the colors that delta, the pager of
# lazygit, uses for an added and a removed line, and for the changed characters
# (plus-style, minus-style, and their emph styles), for a dark and a light terminal.
LAZYGIT = {"dark": {"add": "#012800", "add_strong": "#006000", "del": "#340001", "del_strong": "#901011"},
           "light": {"add": "#d0ffd0", "add_strong": "#a0efa0", "del": "#ffe0e0", "del_strong": "#ffc0c0"}}
LINE, STRONG, LEAST, LEAST_DIM = 0.20, 0.38, 3.0, 2.2
DIM_STYLES = ("com", "number")  # The quiet colors: comments and line numbers.


def text_colors(palette, syntax):
    """[(color, least contrast)] for the text on the backgrounds: the text
    color of the palette and the syntax colors SYNTAX ({style: color}). A
    comment is quiet on purpose, so it needs less."""
    found = [(palette.get("fg"), LEAST)]
    found += [(color, LEAST_DIM if style in DIM_STYLES else LEAST) for style, color in syntax.items()]
    return [(color, least) for color, least in found if color]


def colors(palette, texts):
    """{name: "#rrggbb"} with the backgrounds "add", "add_strong", "del",
    "del_strong" of a palette. They are the green and the red of the palette
    over its background. TEXTS is text_colors: each background keeps at least
    the contrast of each text color, so a share that is too strong gets
    weaker until the contrast is enough. An auto palette has no background,
    so it gets the middle tones of AUTO."""
    base = palette.get("bg")
    if not base:
        return dict(AUTO)
    out = {}
    for name, key in (("add", "green"), ("del", "red")):
        share = STRONG
        while share > 0.05:
            if all(contrast(blend(palette[key], base, share), text) >= least for text, least in texts):
                break
            share -= 0.01
        # The line is clearly weaker than the changed characters.
        out[name + "_strong"] = blend(palette[key], base, share)
        out[name] = blend(palette[key], base, min(LINE, share * 0.55))
    return out
