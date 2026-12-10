"""The project tree follows the file that a viewer shows, as the Explorer of
VS Code does with explorer.autoReveal.

This module is the small contract between the viewers and the tree of a tab.
It imports only the standard library, so that the viewer starts fast.

- A viewer writes the path that it shows to one small file for its tab
  (announce): when it shows a new file, and when its pane gets the focus. The
  file is in the folder of previews.py, and its name comes from the Herdr
  socket and the tab. The write is one small file and no Herdr call.
- The tree looks at the time of that file in its idle check (stamp), and reads
  the path only when the time changed (read). It never walks the repository.

The setting: HOPEN_AUTO_REVEAL=on or off in the environment wins. Else the file
auto-reveal of the hopen configuration folder holds on or off, which "hopen
--auto-reveal" writes. The default is on.
"""
import os

from . import previews

CHOICES = ("on", "off")
FILE = "auto-reveal"  # In the hopen configuration folder.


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
    """The choice that counts: HOPEN_AUTO_REVEAL, or the saved choice."""
    env = os.environ if env is None else env
    value = env.get("HOPEN_AUTO_REVEAL", "").strip().lower()
    return value if value in CHOICES else saved(home)


def enabled(home, env=None):
    """True when the tree follows the viewer."""
    return setting(home, env) == "on"


def save(home, value):
    """Save the choice VALUE (on or off)."""
    path = config_file(home)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(value + "\n")


def show(home, value=""):
    """hopen --auto-reveal [on|off]: show the setting, or save a new one.
    Returns the text to print and the exit code."""
    if value:
        value = value.lower()
        if value not in CHOICES:
            return "Usage: hopen --auto-reveal [on|off]", 2
        save(home, value)
    text = f"  Auto reveal: {setting(home)}."
    if os.environ.get("HOPEN_AUTO_REVEAL", "").strip().lower() in CHOICES:
        text += "\n  HOPEN_AUTO_REVEAL is set in the environment, and it wins over the saved choice."
    return text, 0


# The file of a tab ----------------------------------------------------------

def shown_file(home, socket, tab):
    """The file that holds the path that the viewers of TAB show, in the Herdr
    session SOCKET. Pane IDs and tab IDs repeat across sessions, so the socket
    is part of the name."""
    import hashlib  # Here, and not at the top: the viewer imports this module, and a screen outside Herdr never needs it.
    key = hashlib.sha1(f"{socket}\0{tab}".encode("utf-8", "replace")).hexdigest()[:16]
    return os.path.join(previews.folder(home), f"shown-{key}.txt")


def announce(home, path, env=None):
    """Write PATH as the file that the viewer of this tab shows. Only inside
    Herdr, and only when the tree follows. A viewer calls it after its first
    frame, so that it never slows the screen. Returns True when it wrote."""
    env = os.environ if env is None else env
    socket, tab = env.get("HERDR_SOCKET_PATH", ""), env.get("HERDR_TAB_ID", "")
    if not (socket and tab and path) or not enabled(home, env):
        return False
    target = shown_file(home, socket, tab)
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target + ".tmp", "w", encoding="utf-8", errors="surrogateescape") as handle:
            handle.write(path)
        os.replace(target + ".tmp", target)
    except OSError:
        return False
    return True


def stamp(target):
    """The time of the file TARGET in nanoseconds, or 0 when it is not there.
    One stat: the tree calls it in each idle check."""
    try:
        return os.stat(target).st_mtime_ns
    except OSError:
        return 0


def read(target):
    """The path in the file TARGET, or "" when there is none."""
    try:
        with open(target, encoding="utf-8", errors="surrogateescape") as handle:
            return handle.read()
    except OSError:
        return ""
