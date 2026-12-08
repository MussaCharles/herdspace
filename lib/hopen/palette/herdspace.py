"""The herdspace group of the command palette."""
import os
import re
import shutil
import subprocess
import sys

from .. import core, look, mode, panes, prefix, system, ui
from . import open_place, then_wait


# The optional tools of herdspace add, as in lib/herdspace/tools.sh.
TOOLS = {
    "lazydocker": "A terminal UI for Docker: containers, logs, and stats.",
    "btop": "A live view of the CPU, memory, disks, network, and processes.",
    "ncdu": "An interactive view of disk use: folders and files from big to small.",
    "mermaid-cli": "Draws the Mermaid diagrams of a Markdown file in the reader. Takes about 800 MB with Chromium.",
}
COMMANDS = {"mermaid-cli": "mmdc"}  # A tool whose command has another name.


def state_file(home, name):
    data = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
    return os.path.join(data, "herdspace", name)


def added_tools(home):
    """The optional tools that herdspace add installed."""
    try:
        with open(state_file(home, "tools"), encoding="utf-8", errors="replace") as handle:
            return [line for line in handle.read().split("\n") if line in TOOLS]
    except OSError:
        return []


def addable(home):
    """The tools that herdspace add can add: the missing ones, and an ncdu
    that is older than the palette needs. Each with its note."""
    rows = {name: about for name, about in TOOLS.items() if not shutil.which(COMMANDS.get(name, name))}
    if "ncdu" not in rows and shutil.which("ncdu") and "ncdu" not in added_tools(home) and system.ncdu_old():
        floor = ".".join(str(part) for part in system.NCDU_FLOOR)
        rows["ncdu"] = f"Yours is older than {floor}. Adds a new one for you only, and the old one stays."
    return rows


def role(home):
    try:
        with open(state_file(home, "last-setup"), encoding="utf-8", errors="replace") as handle:
            return next((m.group(1) for m in (re.match(r"^role=(.*)$", l) for l in handle.read().split("\n")) if m), "")
    except OSError:
        return ""


def items(ctx):
    if not shutil.which("herdspace"):
        return
    ctx.add("hs-version", "herdspace", "Show the installed and the latest version", "herdspace --version")
    ctx.add("hs-update", "herdspace", "Update herdspace", "herdspace update")
    kind = role(ctx.home)
    if kind in ("client", "both"):
        ctx.add("hs-keys", "herdspace", "Show or change the Ghostty keys", "herdspace keys")
    if kind in ("server", "both"):
        ctx.add("hs-editor", "herdspace", "Choose the editor that herdspace opens for editing", "herdspace editor")
        ctx.add("hs-prefix", "herdspace", "Change the Herdr prefix key", f"now {prefix.now(ctx.home)}")
        ctx.add("hs-mode", "herdspace", "Change the light or dark mode", f"now {mode.current(ctx.home)}")
        ctx.add("hs-theme", "herdspace", "Change the Herdr theme", f"now {look.theme(ctx.home)}")
        ctx.add("hs-color", "herdspace", "Change the Herdr accent color", f"now {look.color_name(look.accent(ctx.home))}")
        if addable(ctx.home):
            ctx.add("hs-add", "herdspace", "Add a tool: lazydocker, btop, ncdu, or mermaid-cli", "herdspace add")
        if added_tools(ctx.home):
            ctx.add("hs-remove", "herdspace", "Remove a tool that herdspace added", "herdspace remove")


def run_here(*args):
    sys.stdout.flush()
    core.exec_program(list(args))


def update(ctx, action):
    if ctx.pane:
        return open_place(ctx, "hs-update", "update", ctx.home, "herdspace update", default="down")
    run_here("herdspace", "update")


def choose(prompt, rows):
    try:
        return ui.choose(prompt, rows)
    except ui.NoItem as error:
        print(f"  [err]  {error}", file=sys.stderr)
        raise SystemExit(1)


def keys(ctx, action):
    core.run(["herdspace", "keys"])
    pick = choose("Keys", "normal\tnormal: Cmd+T, Cmd+W, and Cmd+K stay with Ghostty\n"
                          "herdr\therdr: Cmd+T, Cmd+W, and Cmd+K go to Herdr")
    if not pick:
        raise SystemExit(0)
    if ctx.pane:
        return open_place(ctx, "hs-keys", "keys", ctx.home, f"herdspace keys {pick}", default="down")
    run_here("herdspace", "keys", pick)


def editor_mode(ctx, action):
    """Choose the editor of herdspace only: it never changes $EDITOR of the shell."""
    core.run(["herdspace", "editor"])
    rows = ["default\tYour $VISUAL, then your $EDITOR, then nano or vi"]
    for name in ("nvim", "vim", "nano", "micro", "hx", "code"):
        if shutil.which(name):
            rows.append(f"{name}\t{name}")
    rows.append("other\tAnother command, for example code --wait")
    pick = choose("Editor", "\n".join(rows))
    if pick == "other":
        pick = ui.ask_text("The editor command").strip()
    if not pick:
        raise SystemExit(0)
    return then_wait("herdspace", "editor", pick)


# The keys that the prefix menu offers, with the reason for each.
PREFIXES = [
    ("alt+space", "Option+Space on a Mac. One hand. The herdspace default."),
    ("ctrl+a", "as many tmux users. The shell loses Ctrl+A for the line start."),
    ("ctrl+s", "one hand. Editors and the shell lose Ctrl+S."),
    ("ctrl+b", "the default of Herdr and tmux. The keys are far apart."),
]


def prefix_rows(now):
    rows = []
    for key, why in PREFIXES:
        mark = "  (now)" if key == now else ""
        rows.append(f"{key}\t%-12s %s{mark}" % (prefix.label(key), why))
    rows.append("other\tAnother key       Type a key, for example ctrl+q or cmd+shift+space.")
    return "\n".join(rows)


def change_prefix(ctx, action):
    now = prefix.current(ctx.home)
    print(f"  The prefix of Herdr: {prefix.label(now)}. Choose a new one. Esc keeps it.", flush=True)
    pick = choose("Prefix", prefix_rows(now))
    if pick == "other":
        pick = ui.ask_text("The key, as Herdr writes it (ctrl+q)").strip()
    if not pick or pick == now:
        raise SystemExit(0)
    return then_wait("herdspace", "prefix", pick)


def change_theme(ctx, action):
    now = look.theme(ctx.home)
    print(f"  The theme of Herdr: {now}. Choose a new one. Esc keeps it.", flush=True)
    pick = choose_look("Theme", look.theme_rows(now, look.menu_colors()))
    if not pick or pick == now:
        raise SystemExit(0)
    return then_wait("herdspace", "theme", pick)


MODES = [
    ("auto", "Follow the light or dark mode of your computer"),
    ("light", "Always light"),
    ("dark", "Always dark"),
]


def change_mode(ctx, action):
    now = mode.current(ctx.home)
    print(f"  The mode: {now}. Choose a new one. Esc keeps it.", flush=True)
    rows = "\n".join(f"{name}\t%-6s {why}" % name + ("  (now)" if name == now else "") for name, why in MODES)
    pick = choose("Mode", rows)
    if not pick or pick == now:
        raise SystemExit(0)
    return then_wait("herdspace", "mode", pick)


def change_color(ctx, action):
    now = look.accent(ctx.home)
    print(f"  The accent color of Herdr: {look.color_name(now)}. Choose a new one. Esc keeps it.", flush=True)
    pick = choose_look("Color", look.color_rows(now, look.menu_colors()))
    if not pick or (pick == "default" and not now) or dict(look.COLORS).get(pick) == now:
        raise SystemExit(0)
    return then_wait("herdspace", "color", pick)


def choose_look(prompt, rows):
    try:
        return ui.choose(prompt, rows, ansi=True)
    except ui.NoItem as error:
        print(f"  [err]  {error}", file=sys.stderr)
        raise SystemExit(1)


def add_tool(ctx, action):
    rows = "\n".join(f"{name}\t%-11s {about}" % name for name, about in addable(ctx.home).items())
    pick = choose("Add", rows)
    if not pick:
        raise SystemExit(0)
    return then_wait("herdspace", "add", pick)


def remove_tool(ctx, action):
    pick = choose("Remove", "\n".join(f"{name}\t%-11s {TOOLS[name]}" % name for name in added_tools(ctx.home)))
    if not pick:
        raise SystemExit(0)
    return then_wait("herdspace", "remove", pick)


ACTIONS = {
    "hs-version": lambda ctx, action: then_wait("herdspace", "--version"),
    "hs-update": update,
    "hs-keys": keys,
    "hs-editor": editor_mode,
    "hs-prefix": change_prefix,
    "hs-mode": change_mode,
    "hs-theme": change_theme,
    "hs-color": change_color,
    "hs-add": add_tool,
    "hs-remove": remove_tool,
}
