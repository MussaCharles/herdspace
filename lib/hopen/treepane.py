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
