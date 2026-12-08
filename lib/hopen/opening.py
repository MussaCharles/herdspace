"""What hopen --open does with the choice of the picker (opener.py).

- A file opens as quick open opens it (panes.open_target): in the code viewer,
  and a Markdown file in the reader.
- A folder opens as a workspace of Herdr, with the project tree on the left,
  as Open Folder of VS Code. A workspace that has the folder is focused, and
  no second copy opens.
- A list (herdspace.toml, or a VS Code workspace file) opens its session with
  all its projects, as Open Workspace from File. In the session of the pane,
  the workspaces of the projects join it, and the first one gets the focus. A
  list of another session starts that session in the background, and says how
  to attach, because one Herdr window shows one session.

The folders and the lists that open go to a recent list, for Open Recent. It
keeps the last MOST of them in one small file of the state folder.

This module imports only the small modules at the top. The Herdr parts load
when the choice needs them, so that the picker starts fast.
"""
import json
import os
import re

from . import core, icons

MOST = 20  # The recent list keeps this many folders and lists.
HIDDEN = re.compile(r"[\x00-\x1f\x7f]")


def recent_file(home):
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(home, ".local", "state")
    return os.path.join(base, "hopen", "recent.tsv")


def read_recent(home):
    """The recent folders and lists, newest first, as (kind, path) with kind
    "dir" or "list". A path that is gone does not show."""
    found = []
    try:
        with open(recent_file(home), encoding="utf-8", errors="surrogateescape") as handle:
            for line in handle:
                kind, _, path = line.rstrip("\n").partition("\t")
                ok = os.path.isdir(path) if kind == "dir" else os.path.isfile(path)
                if kind in ("dir", "list") and path and ok:
                    found.append((kind, path))
    except OSError:
        pass
    return found


def remember(home, kind, path):
    """Put the folder or list PATH first in the recent list. A path with a
    control character stays out, because it would break the file."""
    if kind not in ("dir", "list") or HIDDEN.search(path):
        return
    keep = [(k, p) for k, p in read_recent(home) if p != path][:MOST - 1]
    target = recent_file(home)
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target + ".tmp", "w", encoding="utf-8", errors="surrogateescape") as handle:
            handle.write("".join(f"{k}\t{p}\n" for k, p in [(kind, path)] + keep))
        os.replace(target + ".tmp", target)
    except OSError:
        pass


def fail(text):
    """Show a problem. In a popup, wait for a key, so that it can be read."""
    import sys
    from . import panes, ui
    print(f"  [err]  {text}", file=sys.stderr)
    if panes.in_popup():
        ui.wait_close_or_back(back=False)
    return 1


def tell(text):
    """Show a note. In a popup, wait for a key, so that it can be read."""
    from . import panes, ui
    print("\n  " + text.replace("\n", "\n  "))
    if panes.in_popup():
        ui.wait_close_or_back(back=False)
    return 0


def workspaces(panes):
    """(name, workspace id) of each workspace of the Herdr session. The name
    has no icon in front (see icons.strip_label)."""
    try:
        found = json.loads(panes.herdr("workspace", "list")).get("result", {}).get("workspaces", [])
    except ValueError:
        return []
    return [(icons.strip_label(w.get("label", "")), w.get("workspace_id", "")) for w in found]


def workspace_with(panes, path):
    """The ID of the workspace that has the folder PATH, or "". A workspace
    has the folder when one of its panes is in it, and a workspace that is
    named like the folder wins."""
    real = os.path.realpath(path)
    try:
        listed = json.loads(panes.herdr("pane", "list")).get("result", {}).get("panes", [])
    except ValueError:
        return ""
    ids = []
    for pane in listed:
        for key in ("cwd", "foreground_cwd"):
            where = pane.get(key)
            if where and os.path.realpath(where) == real and pane.get("workspace_id") not in ids:
                ids.append(pane.get("workspace_id"))
    if len(ids) > 1:
        name = os.path.basename(real)
        named = [wid for label, wid in workspaces(panes) if label == name and wid in ids]
        if named:
            return named[0]
    return ids[0] if ids else ""


def open_folder(place, path, home, self_path):
    """Open the folder as a workspace of Herdr, or focus the one that has it."""
    from . import panes, treepane
    if not place.pane:
        core.exec_program([self_path, path])
    existing = workspace_with(panes, path)
    if existing:
        return 0 if panes.herdr_run("workspace", "focus", existing) == 0 else fail("Herdr did not focus the workspace.")
    try:
        label = icons.label_with_icon(home, "folder", os.path.basename(path.rstrip("/")) or path)
        made = json.loads(panes.herdr("workspace", "create", "--cwd", path, "--label", label, "--focus")).get("result", {})
    except ValueError:
        made = {}
    root = made.get("root_pane", {}).get("pane_id", "")
    if not root:
        return fail("Herdr did not open a workspace.")
    new = panes.Place(root, made.get("workspace", {}).get("workspace_id", ""), made.get("tab", {}).get("tab_id", ""))
    try:
        treepane.start(home, new, path)
    except core.Fail:
        return 0  # The workspace is open. The tree can wait for Cmd+B.
    panes.focus_pane(root)
    return 0


def session_of(path):
    """The session name of the list PATH, or None, with a message."""
    from . import lists
    try:
        return "\n".join(lists.read_list(path, "session"))
    except (lists.ListError, OSError) as error:
        import sys
        print(error, file=sys.stderr)
        return None


def open_list(place, path, home, self_path):
    """Open the list PATH: its session, with all its projects."""
    from . import lists, panes
    if not place.pane:
        core.exec_program([self_path, path])
    session = session_of(path)
    if not session or not core.valid_name(session):
        return fail(f"Could not read {core.short_path(path, home)}.")
    current = os.environ.get("HERDR_SESSION") or "default"
    same = session == current
    if same:
        env = {k: v for k, v in os.environ.items() if k != "HERDR_ENV"}
    else:
        # Herdr uses HERDR_SOCKET_PATH before HERDR_SESSION, so another session needs a clean start.
        env = {k: v for k, v in os.environ.items() if not k.startswith("HERDR_")}
    done = core.run([self_path, path, "--no-attach"], env=env)
    if done.returncode != 0:
        return fail(f"hopen could not open {core.short_path(path, home)}.")
    if not same:
        command = f"herdr --session {session}"
        return tell(f"The session {session} is open, with the projects of {core.short_path(path, home)}.\n"
                    f"Herdr shows one session in a window. To see it, open a new window and run:\n\n    {command}")
    first = ""
    try:
        for line in lists.read_list(path, "items"):
            fields = line.split("\x1e")
            if fields[0] in ("R", "P") and len(fields) > 1:
                first = session if fields[0] == "R" else fields[1]
                break
    except (lists.ListError, OSError):
        pass
    target = next((wid for label, wid in workspaces(panes) if label == first), "")
    if target:
        panes.herdr_run("workspace", "focus", target)
    return 0


def open_file(place, path, home):
    """Open a file as quick open does."""
    from . import editor, panes
    root = os.path.dirname(path) or "."
    if not place.pane:
        os.chdir(root)
        editor.open_in_editor(os.path.basename(path))
        return 0
    place.where = ""
    panes.open_target(place, path, root, "", home)
    return 0


def open_chosen(kind, path, home, self_path):
    """Do what the person chose. KIND is "file", "dir", or "list"."""
    from . import panes
    place = panes.Place.active()
    if kind == "file":
        return open_file(place, path, home)
    if not place.pane:
        remember(home, kind, path)  # Outside Herdr, the folder or list replaces this process.
    if kind == "dir":
        status = open_folder(place, path, home, self_path)
    else:
        status = open_list(place, path, home, self_path)
    if status == 0:
        remember(home, kind, path)
    return status
