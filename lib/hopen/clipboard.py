"""Copy text to the clipboard from a terminal program, also over SSH.

The terminal escape OSC 52 asks the terminal to put text on the clipboard of
the computer that you sit at, so it works over SSH. Not every terminal allows
it, and it cannot tell the program if it did. So a program that runs on this
computer (not over SSH) also runs the clipboard command of the system:
pbcopy on a Mac, wl-copy on Wayland, or xclip or xsel on X11. Over SSH those
commands would fill the clipboard of the server, which nobody sees, so only
OSC 52 is used there.

This module imports only the standard library at the start. subprocess and
shutil load when a copy needs them.
"""
import os

OSC_LIMIT = 100_000  # The most bytes that the escape carries: some terminals refuse more.
TOOLS = (("pbcopy",), ("wl-copy",), ("xclip", "-selection", "clipboard"), ("xsel", "--clipboard", "--input"))


def over_ssh(env=None):
    env = os.environ if env is None else env
    return bool(env.get("SSH_CONNECTION") or env.get("SSH_TTY") or env.get("SSH_CLIENT"))


def osc52(text):
    """The escape that puts TEXT on the clipboard, or "" when it is too long."""
    import base64  # Only when something is copied: the start of the viewer does not load it.
    data = text.encode("utf-8", "replace")
    if len(data) > OSC_LIMIT:
        return ""
    return "\033]52;c;" + base64.b64encode(data).decode() + "\a"


def native(text, env=None):
    """Copy with the clipboard command of this system. Returns its name, or
    "" when there is none or it failed."""
    import shutil
    import subprocess
    env = os.environ if env is None else env
    for tool in TOOLS:
        if tool[0] == "wl-copy" and not env.get("WAYLAND_DISPLAY"):
            continue
        if tool[0] in ("xclip", "xsel") and not env.get("DISPLAY"):
            continue
        exe = shutil.which(tool[0])
        if not exe:
            continue
        try:
            done = subprocess.run([exe, *tool[1:]], input=text.encode("utf-8", "replace"), timeout=2,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            continue
        if done.returncode == 0:
            return tool[0]
    return ""


def copy(text, write, env=None):
    """Copy TEXT. WRITE sends the escape to the terminal. Returns a short
    word for the way that worked: "terminal" (OSC 52, which cannot be
    checked), the name of the command, or "" when nothing could be done."""
    env = os.environ if env is None else env
    escape = osc52(text)
    if escape:
        write(escape)
    if over_ssh(env):
        return "terminal" if escape else ""
    return native(text, env) or ("terminal" if escape else "")
