"""The preview viewer of a tab: one code viewer that the project tree reuses.

Each Enter on a file in the tree used to open a new viewer pane. Now the first
Enter opens a viewer with --preview, and the next Enters send it the new file,
as the preview tab of VS Code does. This module is the small contract between
the tree and that viewer. It imports only the standard library, so that the
viewer starts fast.

- A preview viewer writes a registry file, PID.json, in the folder of the
  state: the Herdr socket, the tab, and the pane of the viewer.
- The tree looks for a live viewer in its own tab (find). If there is one, it
  writes the path in the mailbox PID.open and sends the signal SIGUSR1 to the
  viewer (send). The viewer reads the mailbox (take) and shows the file.
- The key p of the viewer keeps the file: the viewer removes its registry file,
  so that the next Enter in the tree opens a new viewer.
"""
import json
import os
import signal


def folder(home):
    """The folder of the registry and the mailboxes."""
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(home, ".local", "state")
    return os.path.join(base, "hopen", "previews")


def alive(pid):
    """True when a process with this PID runs."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True  # The process exists, and belongs to another user.
    return True


def register(home, socket, tab, pane):
    """Write the registry file of this viewer. Returns its path."""
    where = folder(home)
    os.makedirs(where, exist_ok=True)
    path = os.path.join(where, f"{os.getpid()}.json")
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"socket": socket, "tab": tab, "pane": pane}, f)
    os.replace(path + ".tmp", path)
    return path


def unregister(path):
    """Remove the registry file and the mailbox of a viewer."""
    for name in (path, path[:-len(".json")] + ".open"):
        try:
            os.unlink(name)
        except OSError:
            pass


def find(home, socket, tab):
    """(pid, pane) of the newest live preview viewer in the TAB of the Herdr
    session SOCKET, or None. A registry file of a process that is gone is
    removed."""
    where = folder(home)
    try:
        names = [n for n in os.listdir(where) if n.endswith(".json")]
    except OSError:
        return None
    best = None
    for name in names:
        path = os.path.join(where, name)
        try:
            pid = int(name[:-len(".json")])
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            stamp = os.stat(path).st_mtime_ns
        except (OSError, ValueError):
            continue
        if not alive(pid):
            unregister(path)
            continue
        if isinstance(data, dict) and data.get("socket") == socket and data.get("tab") == tab:
            if best is None or stamp > best[0]:
                best = (stamp, pid, str(data.get("pane", "")))
    return best[1:] if best else None


def send(home, pid, path):
    """Ask the viewer PID to show PATH. True when the signal went out."""
    box = os.path.join(folder(home), f"{pid}.open")
    try:
        with open(box + ".tmp", "w", encoding="utf-8") as f:
            f.write(path)
        os.replace(box + ".tmp", box)
        os.kill(pid, signal.SIGUSR1)
    except OSError:
        return False
    return True


def take(home):
    """The path in the mailbox of this process, which is then empty. "" when
    there is none."""
    box = os.path.join(folder(home), f"{os.getpid()}.open")
    try:
        with open(box, encoding="utf-8") as f:
            path = f.read()
        os.unlink(box)
    except OSError:
        return ""
    return path
