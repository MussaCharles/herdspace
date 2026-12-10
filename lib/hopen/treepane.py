"""Show, focus, or close the project tree pane of the current tab (hopen --tree).

hopen --tree works on the current tab of Herdr:

- With no tree pane in the tab, it splits the current pane, puts the new pane
  on the left, in the folder of the current pane, and starts the tree there
  (hopen --tree-here, in tree.py). The new pane has the focus.
- When the tab has a tree pane that has no focus, it moves the focus there.
- When the tree pane has the focus, it closes that pane. The tree only shows
  files, so nothing is lost.

The state file keeps one line for each tab: the Herdr socket, the tab, and
the tree pane. Pane IDs repeat across Herdr sessions, so the socket is part of
the key. hopen checks that the pane still exists, and that it is in this tab,
before it uses it. A tree that the person closed with q leaves a line that
points to a pane that is gone, and the next run opens a new tree.
"""
import os
import shlex

from . import core, editor, panes, terminal

LABEL = "tree"
# The share of the width of the first of the two panes. Herdr keeps the share
# of the first place when the two panes swap, so the tree on the left takes a
# quarter of the width.
SHARE = "0.25"


def state_file(home):
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(home, ".local", "state")
    return os.path.join(base, "hopen", "trees.tsv")


def read_state(path):
    """The records of the state file: {(socket, tab): pane}."""
    records = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                fields = line.rstrip("\n").split("\t")
                if len(fields) == 3:
                    records[(fields[0], fields[1])] = fields[2]
    except OSError:
        pass
    return records


def write_state(path, records):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for (socket, tab), pane in sorted(records.items()):
            f.write(f"{socket}\t{tab}\t{pane}\n")
    os.replace(tmp, path)


def tree_command(folder):
    """The shell command that runs the tree in its pane. exec makes the pane
    close when the tree quits."""
    return "exec " + shlex.join([editor.hopen_path(), "--tree-here", folder])


def toggle(home, place, folder):
    """Open, focus, or close the tree pane of the current tab. Return 0, or 1
    when Herdr did not do it."""
    if not place.pane or not place.tab:
        raise core.Fail("hopen --tree runs in a Herdr pane, or from a key of Herdr.")
    socket = os.environ.get("HERDR_SOCKET_PATH", "")
    path = state_file(home)
    records = read_state(path)
    key = (socket, place.tab)
    pane = records.get(key, "")
    if pane and terminal.pane_tab(pane) == place.tab:
        if place.pane == pane:
            if len(terminal.layout_of(pane).get("panes", [])) < 2:
                terminal.notify("The tree is the only pane of the tab, so it stays.")
                return 1
            if terminal.call("pane", "close", pane) is None:
                terminal.notify("Herdr did not close the tree.")
                return 1
            records.pop(key, None)
            write_state(path, records)
            return 0
        if not panes.focus_pane(pane):
            terminal.notify("Herdr did not move the focus to the tree.")
            return 1
        return 0
    try:
        start(home, place, folder)
    except core.Fail as fail:
        terminal.notify(str(fail))
        return 1
    return 0


def start(home, place, folder):
    """Split PLACE on the left, start the tree there, and keep its pane in the
    state file, so that the key of the tree finds it. Returns the new pane. The
    new pane has the focus. Raises core.Fail when Herdr does not split."""
    new = panes.split_run(place, "left", folder or ".", tree_command(folder or "."), ratio=SHARE)
    terminal.call("pane", "rename", new, LABEL)
    path = state_file(home)
    records = read_state(path)
    records[(os.environ.get("HERDR_SOCKET_PATH", ""), place.tab)] = new
    write_state(path, records)
    return new


# The search -----------------------------------------------------------------
#
# The tree pane is narrow, so the paths of quick open do not fit in it. Herdr
# opens a popup only from a key of its configuration: it has no call that a
# program in a pane can use to open one. So the tree makes its own pane wider
# while the search is open, and gives the width back when the search closes.

WIDE = 100  # The width in cells that the search asks for...
WIDE_SHARE = 0.7  # ...but never more than this share of the tab.
SLACK = 1  # A pane within this many cells of its goal is close enough.


def widths(pane):
    """(x, width, area) of PANE in its tab, in cells, or None."""
    layout = terminal.layout_of(pane)
    area = (layout.get("area") or {}).get("width", 0)
    for item in layout.get("panes", []):
        rect = item.get("rect") or {}
        if item.get("pane_id") == pane and area and "width" in rect:
            return rect.get("x", 0), rect["width"], area
    return None


def fit_width(pane, goal):
    """Resize PANE toward GOAL cells wide, in at most three steps of Herdr
    (a step is a share of the split, so a nested split needs a second one).
    Returns the width that the pane has at the end, or None when Herdr does
    not answer or the pane has no neighbor to give or take room."""
    found = widths(pane)
    if not found:
        return None
    x, width, area = found
    # The edge that moves is the one with a neighbor: the right edge of a pane
    # on the left, else the left edge.
    right = x + width < area
    if not right and x == 0:
        return width
    for _ in range(3):
        if abs(goal - width) <= SLACK:
            break
        grow = goal > width
        direction = ("right" if grow else "left") if right else ("left" if grow else "right")
        result = terminal.call("pane", "resize", "--pane", pane, "--direction", direction,
                      "--amount", f"{abs(goal - width) / area:.4f}")
        if result is None:
            break
        layout = ((result.get("resize") or {}).get("layout")) or {}
        now = next((p.get("rect", {}).get("width") for p in layout.get("panes", []) if p.get("pane_id") == pane), None)
        if now is None or now == width:
            break
        width = now
    return width


def widen(pane):
    """Make the tree PANE wide enough for the search. Returns the width to give
    back with restore(), or None when the pane did not change."""
    found = widths(pane)
    if not found:
        return None
    _, width, area = found
    goal = min(max(WIDE, width), int(area * WIDE_SHARE))
    if goal - width <= SLACK:
        return None
    now = fit_width(pane, goal)
    return width if now is not None and now != width else None


def restore(pane, width):
    """Give the tree PANE its old WIDTH back."""
    if pane and width:
        fit_width(pane, width)
