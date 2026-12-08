"""The Projects group of the command palette."""
import os
import sys

from .. import core, icons, lists, prefix, ui
from . import then_wait


def session_command():
    """The command that attaches to the current session."""
    session = os.environ.get("HERDR_SESSION", "default")
    return "herdr" if session in ("default", "") else f"herdr --session {session}"


def items(ctx):
    ctx.add("open", "Projects", "Open a file, a folder, or a workspace",
            f"Cmd+O, {prefix.now(ctx.home)} Shift+O" if ctx.pane else "hopen --open")
    if ctx.pane:
        ctx.add("here", "Projects", "Open this folder as its own workspace", "herdr workspace create")
        ctx.add("window", "Projects", "Open this session in a new window", session_command())
    else:
        ctx.add("folder", "Projects", "Open this folder in Herdr", "hopen .")
        found, _ = lists.find_lists(ctx.home)
        show = icons.enabled(ctx.home)
        for name, path in found:
            glyph = icons.workspace_icon(icons.workspace_kind(path))[0] + " " if show else ""
            ctx.add(f"open:{name}", "Projects", f"Open the list {glyph}{name}", f"hopen {name}")
    ctx.add("all", "Projects", "Open every list in the background", "hopen --all")
    ctx.add("lists", "Projects", "Show every list and its state", "hopen --list")
    ctx.add("convert", "Projects", "Write a herdspace.toml from a VS Code list", "hopen --convert")


def open_any(ctx, action):
    """The picker of hopen --open, in the place of this popup."""
    sys.stdout.flush()
    core.exec_program([ctx.self_path, "--open", ctx.dir])


def here(ctx, action):
    from ..panes import herdr_run
    label = icons.label_with_icon(ctx.home, "folder", os.path.basename(ctx.dir))
    return herdr_run("workspace", "create", "--cwd", ctx.dir, "--label", label, "--focus")


def window(ctx, action):
    return then_wait(lambda: print(
        "  Open a new terminal window, connect to this machine, and run:\n\n"
        f"    {session_command()}\n\n"
        "  Each window keeps its own workspace and tab. Keep the two windows on\n"
        "  different tabs while an agent runs: https://github.com/herdrdev/herdr/issues/5749"))


def folder(ctx, action):
    sys.stdout.flush()
    core.exec_program([ctx.self_path, "."])


def open_list(ctx, action):
    sys.stdout.flush()
    core.exec_program([ctx.self_path, action[len("open:"):]])


def convert(ctx, action):
    name = ui.ask_text("The name of the VS Code list")
    if name:
        then_wait(ctx.self_path, "--convert", name)
    return 0


ACTIONS = {
    "open": open_any,
    "here": here,
    "window": window,
    "folder": folder,
    "open:": open_list,
    "all": lambda ctx, action: then_wait(ctx.self_path, "--all", "--no-attach"),
    "lists": lambda ctx, action: then_wait(ctx.self_path, "--list"),
    "convert": convert,
}
