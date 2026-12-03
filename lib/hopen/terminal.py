"""Show or hide a terminal pane below the editor, like Cmd+J in VS Code.

hopen --terminal works on the current tab of Herdr:

- With no terminal, it splits the current pane down, in the folder of the
  pane, and focuses the new pane.
- When the terminal shows, it moves the pane to its own tab, with the label
  "terminal". The shell keeps running, and the other panes keep their places.
  Zoom does not do this: with three or more panes, it hides all but one.
- When the terminal is hidden, it moves the pane back below the pane that it
  was under, with the same height, and focuses it. Herdr closes the empty tab.

The state file keeps one line for each tab: the Herdr socket, the tab, the
terminal pane, the pane above it, and the height of the editor part. Pane IDs
repeat across Herdr sessions, so the socket is part of the key. hopen checks
that each pane still exists before it uses it.
"""
import json
import os
import subprocess

from . import core

LABEL = "terminal"
# The editor part of the split. The terminal gets the rest.
RATIO = 0.7


def call(*args):
    """Run a Herdr command, and return its result, or None when it fails."""
    try:
        out = core.run(["herdr", *args], capture_output=True, text=True)
    except OSError:
        return None
    if out.returncode != 0:
        return None
    try:
        return json.loads(out.stdout).get("result") or {}
    except ValueError:
        return None


def notify(text):
    """Show TEXT in Herdr. The key runs hopen in the background, with no
    window for its output."""
    try:
        core.run(["herdr", "notification", "show", "hopen", "--body", text],
                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def state_file(home):
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(home, ".local", "state")
    return os.path.join(base, "hopen", "terminals.tsv")


def read_state(path):
    """The records of the state file: {(socket, tab): (pane, above, ratio)}."""
    records = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                fields = line.rstrip("\n").split("\t")
                if len(fields) == 5:
                    records[(fields[0], fields[1])] = (fields[2], fields[3], fields[4])
    except OSError:
        pass
    return records


def write_state(path, records):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for (socket, tab), (pane, above, ratio) in sorted(records.items()):
            f.write("\t".join((socket, tab, pane, above, ratio)) + "\n")
    os.replace(tmp, path)


def pane_tab(pane):
    """The tab of PANE, or "" when the pane is gone."""
    if not pane:
        return ""
    result = call("pane", "get", pane)
    return ((result or {}).get("pane") or {}).get("tab_id", "")


def layout_of(pane):
    return ((call("pane", "layout", "--pane", pane) or {}).get("layout")) or {}


def above_of(pane, layout):
    """The pane above PANE, and the height share of that pane, as (pane,
    ratio). The ratio is RATIO when it cannot be measured."""
    neighbor = ((call("pane", "neighbor", "--pane", pane, "--direction", "up") or {})
                .get("neighbor") or {}).get("neighbor_pane_id", "")
    rects = {p.get("pane_id"): p.get("rect") or {} for p in layout.get("panes", [])}
    top, low = rects.get(neighbor, {}).get("height", 0), rects.get(pane, {}).get("height", 0)
    ratio = RATIO
    if top and low:
        ratio = min(0.9, max(0.1, round(top / (top + low), 2)))
    return neighbor, f"{ratio:g}"


def toggle(home, place, folder):
    """Show, hide, or open the terminal of the current tab. Return 0, or 1
    when Herdr did not do it."""
    if not place.pane or not place.tab:
        raise core.Fail("hopen --terminal runs in a Herdr pane, or from a key of Herdr.")
    socket = os.environ.get("HERDR_SOCKET_PATH", "")
    path = state_file(home)
    records = read_state(path)

    # The key was pressed in the tab of a hidden terminal: show it in its tab.
    for (sock, tab), (pane, above, ratio) in list(records.items()):
        if sock == socket and pane == place.pane and tab != place.tab:
            if tab_pane(tab) and show(pane, tab, target(above, tab), ratio):
                return 0
            del records[(sock, tab)]
            write_state(path, records)
            break

    record = records.get((socket, place.tab))
    if record:
        pane, above, ratio = record
        where = pane_tab(pane)
        if where == place.tab:
            return hide(pane, path, records, (socket, place.tab))
        if where and show(pane, place.tab, target(above, place.tab) or place.pane, ratio):
            return 0
        del records[(socket, place.tab)]

    new = (call("pane", "split", place.pane, "--direction", "down", "--ratio", f"{RATIO:g}",
                "--cwd", folder or ".", "--focus") or {}).get("pane", {}).get("pane_id", "")
    if not new:
        notify("Herdr did not split the pane.")
        return 1
    records[(socket, place.tab)] = (new, place.pane, f"{RATIO:g}")
    write_state(path, records)
    return 0


def target(above, tab):
    """ABOVE when it is still in TAB, else another pane of TAB."""
    return above if above and pane_tab(above) == tab else tab_pane(tab)


def tab_pane(tab):
    """A pane of TAB, to learn if the tab still exists."""
    for pane in ((call("pane", "list") or {}).get("panes") or []):
        if pane.get("tab_id") == tab:
            return pane.get("pane_id", "")
    return ""


def hide(pane, path, records, key):
    """Move PANE to its own tab, and keep the pane above it for later."""
    layout = layout_of(pane)
    if len(layout.get("panes", [])) < 2:
        notify("The terminal is the only pane of the tab, so it stays.")
        return 1
    above, ratio = above_of(pane, layout)
    if call("pane", "move", pane, "--new-tab", "--label", LABEL, "--no-focus") is None:
        notify("Herdr did not move the terminal.")
        return 1
    records[key] = (pane, above or records[key][1], ratio)
    write_state(path, records)
    return 0


def show(pane, tab, above, ratio):
    """Move PANE back into TAB, below ABOVE, and focus it."""
    args = ["pane", "move", pane, "--tab", tab, "--split", "down", "--ratio", ratio or f"{RATIO:g}", "--focus"]
    if above:
        args += ["--target-pane", above]
    return call(*args) is not None
