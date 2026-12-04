"""The menu "Where?": where a live program or a folder opens. The palette
asks it for btop and the other live programs, and quick open for folders asks
it for a folder. The last place of each name comes first, so that Enter keeps
it. The file ~/.cache/herdspace/palette-places keeps the last places.
"""
import os

from . import ui

# A new pane on each side, or a new tab.
PANES = [
    ("right", "In a new pane on the right"),
    ("left", "In a new pane on the left"),
    ("down", "In a new pane below"),
    ("up", "In a new pane above"),
    ("tab", "In a new tab"),
]
# The places of a live program, for the menu "Where?" of the palette.
PLACES = [("popup", "Here, in this popup")] + PANES

# The places of a folder of quick open for folders: the folder list of the
# viewer (hopen --view FOLDER) first, then a shell. "view-here" and "here" are
# there only when the current pane shows a shell at its prompt.
FOLDERS = [
    ("view-here", "View it in the current pane"),
    ("view-right", "View it in a new pane on the right"),
    ("view-left", "View it in a new pane on the left"),
    ("view-down", "View it in a new pane below"),
    ("view-up", "View it in a new pane above"),
    ("view-tab", "View it in a new tab"),
    ("here", "Go there in the current pane"),
    ("right", "Open a shell there, in a new pane on the right"),
    ("left", "Open a shell there, in a new pane on the left"),
    ("down", "Open a shell there, in a new pane below"),
    ("up", "Open a shell there, in a new pane above"),
    ("tab", "Open a shell there, in a new tab"),
]
ALL = PLACES + FOLDERS


def places_file(home):
    cache = os.environ.get("XDG_CACHE_HOME") or os.path.join(home or "", ".cache")
    return os.path.join(cache, "herdspace", "palette-places")


def last_places(path, rows=None):
    """The last place of each name: {name: place}. A place that is not in
    ROWS (PLACES by default) is skipped."""
    known = {row[0] for row in (rows or PLACES)}
    found = {}
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for line in handle.read().split("\n"):
                name, _, where = line.partition("\t")
                if name and where in known:
                    found[name] = where
    except OSError:
        pass
    return found


def save_place(path, name, where):
    found = last_places(path, ALL)
    found[name] = where
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".new", "w", encoding="utf-8") as handle:
            handle.write("".join(f"{k}\t{v}\n" for k, v in sorted(found.items())))
        os.replace(path + ".new", path)
    except OSError:
        pass


def first(rows, key):
    """ROWS with the row KEY first, so that it is the default the first time."""
    return sorted(rows, key=lambda row: row[0] != key)


def choose(home, name, rows):
    """Ask where NAME opens, from ROWS of (place, text), and return the place,
    or "" when the person presses Esc. The place of the last time comes
    first, so that Enter keeps it. The first time, the first row comes first."""
    path = places_file(home)
    last = last_places(path, rows).get(name, rows[0][0])
    rows = sorted(rows, key=lambda row: row[0] != last)
    try:
        where = ui.choose("Where", "\n".join(f"{key}\t{text}" for key, text in rows))
    except ui.NoItem:
        return ""
    if where:
        save_place(path, name, where)
    return where
