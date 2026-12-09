"""The path at the top of the code viewer, the folder view, and the Markdown
reader, as the breadcrumbs of VS Code: the folders dim, a separator, and the
file bright with its icon, for example "src › app › models › user.py".

The path starts at the root of the git repository of the file, or at the
folder of the pane when there is no repository. The root comes from a walk up
the folders that looks for ".git" (a few stat calls). No git command runs, so
the header never slows the first frame. When the path does not fit, the
folders in the middle shrink to "…" first, and the file name always shows.

The setting: HOPEN_BREADCRUMBS=on|off in the environment wins. Else the file
breadcrumbs of the hopen configuration folder holds on or off, which "hopen
--breadcrumbs" writes. The default is on.

This module imports only cells (and ui when it draws), so that the viewer
starts fast.
"""
import os

from . import cells

CHOICES = ("on", "off")
FILE = "breadcrumbs"  # In the hopen configuration folder.
SEP = "›"
DOTS = "…"
MIN_ROWS = 6  # A terminal with fewer rows has no header.


# The setting ----------------------------------------------------------------

def config_file(home):
    """The file that holds the setting."""
    from . import mode
    return mode.config_file(home, FILE)


def saved(home):
    """The saved choice: on or off."""
    try:
        with open(config_file(home), encoding="utf-8", errors="replace") as handle:
            value = handle.read().strip().lower()
    except OSError:
        return "on"
    return value if value in CHOICES else "on"


def setting(home, env=None):
    """The choice that counts: HOPEN_BREADCRUMBS, or the saved choice."""
    env = os.environ if env is None else env
    value = env.get("HOPEN_BREADCRUMBS", "").strip().lower()
    return value if value in CHOICES else saved(home)


def enabled(home, env=None):
    """True when the header shows."""
    return setting(home, env) == "on"


def save(home, value):
    """Save the choice VALUE (on or off)."""
    path = config_file(home)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(value + "\n")


def show(home, value=""):
    """hopen --breadcrumbs [on|off]: show the setting, or save a new one.
    Returns the text to print and the exit code."""
    if value:
        value = value.lower()
        if value not in CHOICES:
            return "Usage: hopen --breadcrumbs [on|off]", 2
        save(home, value)
    text = f"  Breadcrumbs: {setting(home)}."
    if os.environ.get("HOPEN_BREADCRUMBS", "").strip().lower() in CHOICES:
        text += "\n  HOPEN_BREADCRUMBS is set in the environment, and it wins over the saved choice."
    return text, 0


# The path -------------------------------------------------------------------

def root_of(folder):
    """The folder with a .git above FOLDER (or FOLDER itself), or "". A .git
    is a folder, or a file in a worktree or a submodule."""
    here = folder
    while True:
        if os.path.exists(os.path.join(here, ".git")):
            return here
        parent = os.path.dirname(here)
        if parent == here:
            return ""
        here = parent


def trail(path, cwd, home=""):
    """(folders, name) of the file or folder PATH. FOLDERS is a list of
    (name, absolute path), from the root of the git repository, or from CWD
    (the folder of the pane) with no repository. A path outside both starts
    at the home folder as "~", or at the root as "/". NAME is the last part,
    the file or the folder itself. The root of the repository, shown alone,
    has its own name."""
    real = os.path.realpath(path)
    start = real if os.path.isdir(real) else os.path.dirname(real)
    base = root_of(start) or (os.path.realpath(cwd) if cwd else "")
    if base and (real == base or real.startswith(base.rstrip(os.sep) + os.sep)):
        if real == base:
            origin, names, folders = os.path.dirname(base), [os.path.basename(base) or base], []
        else:
            origin, names, folders = base, [p for p in real[len(base):].split(os.sep) if p], []
    else:
        top = os.path.realpath(home) if home else ""
        if top and top != os.sep and real.startswith(top + os.sep):
            origin, folders = top, [("~", top)]
        else:
            origin, folders = os.sep, [("/", os.sep)]
        names = [p for p in real[len(origin):].split(os.sep) if p]
    if not names:
        return [], real
    here = origin
    for part in names[:-1]:
        here = os.path.join(here, part)
        folders.append((part, here))
    return folders, names[-1]


def shrink(folders, name, room, icon_width=0):
    """The parts that show in ROOM cells, as a list of (text, path). A part
    that is no folder has the path None. The folders in the middle become one
    "…" first, one at a time, then it goes too. The name always shows, cut at
    its start when it alone is wider than ROOM. ICON_WIDTH is the width of the
    icon in front of the name."""
    shown = [(text, path) for text, path in folders]
    width = cells.width_of

    def total():
        parts = [text for text, _ in shown] + [name]
        return sum(width(p) for p in parts) + (len(parts) - 1) * 3 + icon_width

    while shown and total() > room:
        real = [i for i, (_, path) in enumerate(shown) if path is not None]
        if not real:
            shown = []
            break
        i = real[len(real) // 2]
        left = shown[i - 1][1] is None if i else False
        right = i + 1 < len(shown) and shown[i + 1][1] is None
        del shown[i]
        if not (left or right):
            shown.insert(i, (DOTS, None))
    last = name
    if width(name) + icon_width > room:
        last = DOTS + name[-max(1, room - icon_width - 1):]
    shown.append((last, None))
    return shown


class Crumbs:
    """The header of one file or folder. build() draws the line and keeps it
    until forget(): the header is the same for each frame of a scroll."""

    def __init__(self, path, cwd, home=""):
        self.folders, self.name = trail(path, cwd, home)
        self.hits = []  # (first column, last column, folder path) of the last line, from 1.
        self.cache = None

    def forget(self):
        """Draw again with the new colors."""
        self.cache = None

    def build(self, cols, icon=None, state=()):
        """The text of the header row for COLS columns, and the folder parts
        that a click can reach (self.hits). ICON is (glyph, color code) or
        None. STATE is a tuple of (text, color code), shown at the right end
        when there is room."""
        key = (cols, icon, state)
        if self.cache and self.cache[0] == key:
            self.hits = self.cache[2]
            return self.cache[1]
        from . import ui
        dim, bright = ui.sgr(ui.UI_DIM), ui.sgr(ui.UI_FG) + cells.BOLD
        right, right_width = "", 0
        if state:
            right = " ".join(code + text + cells.RESET for text, code in state)
            right_width = sum(cells.width_of(text) for text, _ in state) + len(state) - 1
        icon_width = 2 if icon else 0
        room = cols - 2 - (right_width + 2 if right_width else 0)
        parts = shrink(self.folders, self.name, max(1, room), icon_width)
        if right and parts[-1][0] != self.name:
            # The name does not fit beside the state: the name wins.
            right, right_width = "", 0
            parts = shrink(self.folders, self.name, max(1, cols - 2), icon_width)
        out, col, hits = [" "], 2, []
        for n, (text, path) in enumerate(parts):
            last = n == len(parts) - 1
            if last:
                if icon:
                    out.append(icon[1] + icon[0] + cells.RESET + " ")
                    col += 2
                out.append(bright + text + cells.RESET)
            else:
                out.append(dim + text + cells.RESET)
                if path is not None:
                    hits.append((col, col + cells.width_of(text) - 1, path))
                out.append(" " + dim + SEP + cells.RESET + " ")
                col += cells.width_of(text) + 3
                continue
            col += cells.width_of(text)
        line = "".join(out)
        if right:
            line += " " * max(1, cols - col - right_width) + right + " "
        self.hits = hits
        self.cache = (key, line, hits)
        return line

    def folder_at(self, col):
        """The folder path of the part at column COL of the header, or ""."""
        for first, last, path in self.hits:
            if first <= col <= last:
                return path
        return ""


def for_path(path, home, cwd=None, on=None):
    """The header of PATH, or None when the setting is off or the path cannot
    be read. ON is the answer of enabled(home), when the caller has it."""
    if not (enabled(home) if on is None else on):
        return None
    try:
        return Crumbs(path, os.getcwd() if cwd is None else cwd, home)
    except (OSError, ValueError):
        return None
