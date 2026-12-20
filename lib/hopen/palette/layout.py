"""The Layout group of the command palette."""
import os
import shutil
import subprocess
import sys

from .. import arrange, crumbs, diffview, icons, look, mode, panes, prefix, reveal, scrollpast, syntaxstyle, templates, terminal, treepane, ui
from . import then_wait

# The text size belongs to the terminal on the computer of the person, not to
# Herdr. Ghostty has these keys by default (Cmd on macOS, Ctrl on Linux), and
# it takes them before Herdr sees them.
SIZE_KEYS = ("  The text size belongs to Ghostty on your computer. Press Cmd+= to make the text bigger,\n"
             "  Cmd+- to make it smaller, and Cmd+0 to reset it. On Linux, press Ctrl in place of Cmd.")
# The choices of "Change the text size", with their Ghostty actions.
SIZES = [
    ("bigger", "increase_font_size:1", "Make the text bigger"),
    ("smaller", "decrease_font_size:1", "Make the text smaller"),
    ("reset", "reset_font_size", "Reset the text size"),
]
# The choices of "Show or hide the file icons". See icons.py.
ICON_CHOICES = [
    ("on", "Show the icons"),
    ("off", "Hide the icons"),
    ("auto", "Show them in Ghostty and in Herdr, and hide them in a terminal that is not known"),
]
assert tuple(value for value, _ in ICON_CHOICES) == icons.CHOICES
# The choices of "Show or hide the path at the top of the viewer". See crumbs.py.
PAST_CHOICES = [("0", "none, the last line sits on the bottom"), ("1", "1 line"), ("3", "3 lines (default)"),
                ("5", "5 lines"), ("10", "10 lines")]
CRUMB_CHOICES = [
    ("on", "Show the path at the top"),
    ("off", "Hide the path, for one more line of text"),
]
assert tuple(value for value, _ in CRUMB_CHOICES) == crumbs.CHOICES
REVEAL_CHOICES = [
    ("on", "The project tree follows the file that the viewer shows"),
    ("off", "The project tree stays where it is"),
]
assert tuple(value for value, _ in REVEAL_CHOICES) == reveal.CHOICES


def template_dir(home):
    return os.environ.get("HOPEN_TEMPLATES") or os.path.join(
        os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"), "hopen", "templates")


def items(ctx):
    if ctx.pane:
        for line in templates.show_templates(template_dir(ctx.home))[1:]:
            name = line.split(" ")[0]
            if name != "plain":
                ctx.add(f"apply:{name}", "Layout", f"Split the current tab with the template {name}", f"hopen --apply {name}")
        key = prefix.now(ctx.home)
        ctx.add("split-right", "Layout", "Split right", f"{key} V")
        ctx.add("split-down", "Layout", "Split down", f"{key} -")
        ctx.add("move-right", "Layout", "Move the pane to the right of its neighbor", "herdr pane move")
        ctx.add("move-left", "Layout", "Move the pane to the left of its neighbor", "herdr pane move")
        ctx.add("move-above", "Layout", "Move the pane above its neighbor", "herdr pane move")
        ctx.add("move-below", "Layout", "Move the pane below its neighbor", "herdr pane move")
        ctx.add("move-stack", "Layout", "Switch the direction of the stack: one above the other, or side by side",
                "herdr pane move")
        ctx.add("zoom", "Layout", "Zoom the pane, or return", f"{key} Z")
        ctx.add("terminal", "Layout", "Show or hide the terminal below", f"Cmd+J, {key} T")
        ctx.add("tree", "Layout", "Show, focus, or hide the project tree on the left", f"Cmd+B, {key} E")
    ctx.add("templates", "Layout", "Show every template", "hopen --templates")
    ctx.add("text-size", "Layout", "Change the text size", "Cmd+= Cmd+- Cmd+0")
    ctx.add("icons", "Layout", "Show or hide the file icons of the tree, the folder view, and quick open",
            "hopen --icons")
    ctx.add("breadcrumbs", "Layout", "Show or hide the path at the top of the viewer, the folder view, and the reader",
            f"hopen --breadcrumbs, now {crumbs.setting(ctx.home)}")
    ctx.add("auto-reveal", "Layout", "Make the project tree follow the file of the viewer, or not",
            f"hopen --auto-reveal, now {reveal.setting(ctx.home)}")
    ctx.add("scroll-past", "Layout", "Choose how many lines the viewer scrolls past the end of the file",
            f"hopen --scroll-past, now {scrollpast.lines(ctx.home)}")
    ctx.add("diff-colors", "Layout", "Choose how the viewer shows the git changes: with the deleted lines, as colors, or as a strip",
            f"hopen --diff, D in the viewer, now {diffview.setting(ctx.home)}")
    ctx.add("syntax-style", "Layout", "Choose the syntax colors of the viewer: the herdspace style or the Neovim style",
            f"hopen --syntax-style, now {syntaxstyle.setting(ctx.home, 'style')}")
    ctx.add("viewer-background", "Layout", "Choose whether the viewer paints its background: auto, on, or off",
            f"hopen --background, now {syntaxstyle.setting(ctx.home, 'background')}")
    ctx.add("view-theme", "Layout", "Choose the colors of the viewer, the folder view, the tree, and the reader",
            f"now {mode.setting(ctx.home)}")


def can_script():
    """True when hopen runs on the Mac that shows Ghostty: macOS, no SSH, and
    Ghostty runs. Over SSH, the server cannot reach the terminal."""
    if sys.platform != "darwin" or os.environ.get("SSH_CONNECTION") or not shutil.which("osascript"):
        return False
    try:
        out = subprocess.run(["osascript", "-e", 'application "Ghostty" is running'], capture_output=True,
                             text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    return out.stdout.strip() == "true"


def ghostty_action(action):
    """Run the Ghostty ACTION, for example increase_font_size:1, on the
    focused terminal with AppleScript (Ghostty 1.3 or later). True if Ghostty
    took it. The first time, macOS asks for the Automation permission."""
    script = (f'tell application "Ghostty" to perform action "{action}" '
              "on focused terminal of selected tab of front window")
    try:
        return subprocess.run(["osascript", "-e", script], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def text_size(ctx, action):
    """On the Mac with Ghostty, change the text size until Esc. Else, show the
    keys of the terminal."""
    if not can_script():
        return then_wait(print, SIZE_KEYS)
    rows = "\n".join(f"{key}\t{label}" for key, _, label in SIZES)
    while True:
        try:
            pick = ui.choose("Text size", rows)
        except ui.NoItem:
            pick = ""
        if not pick:
            return 0
        if not ghostty_action(dict((k, a) for k, a, _ in SIZES)[pick]):
            print("  Ghostty did not take the change. It needs Ghostty 1.3 or later, and the permission in\n"
                  "  System Settings, Privacy & Security, Automation.")
            return then_wait(print, SIZE_KEYS)


def file_icons(ctx, action):
    """Choose on, off, or auto for the file icons, and show the result."""
    rows = "\n".join(f"{value}\t{label}" for value, label in ICON_CHOICES)
    try:
        pick = ui.choose("File icons", rows)
    except ui.NoItem:
        pick = ""
    if not pick:
        return 0
    return then_wait(ctx.self_path, "--icons", pick)


def diff_colors(ctx, action):
    """Choose full, colors, or strip for the git changes of the viewer, and show the result."""
    rows = "\n".join(f"{value}\t{label}" for value, label in diffview.LABELS.items())
    try:
        pick = ui.choose("Git changes in the viewer", rows)
    except ui.NoItem:
        pick = ""
    if not pick:
        return 0
    return then_wait(ctx.self_path, "--diff", pick)


def scroll_past(ctx, action):
    """Choose how many lines show under the end of the file, and show the result."""
    rows = "\n".join(f"{value}\t{label}" for value, label in PAST_CHOICES)
    try:
        pick = ui.choose("Lines past the end", rows)
    except ui.NoItem:
        pick = ""
    if not pick:
        return 0
    return then_wait(ctx.self_path, "--scroll-past", pick)


def path_header(ctx, action):
    """Choose on or off for the path at the top of the viewer, and show the result."""
    rows = "\n".join(f"{value}\t{label}" for value, label in CRUMB_CHOICES)
    try:
        pick = ui.choose("Path at the top", rows)
    except ui.NoItem:
        pick = ""
    if not pick:
        return 0
    return then_wait(ctx.self_path, "--breadcrumbs", pick)


def tree_follow(ctx, action):
    """Choose on or off for the tree that follows the viewer, and show the result."""
    rows = "\n".join(f"{value}\t{label}" for value, label in REVEAL_CHOICES)
    try:
        pick = ui.choose("Project tree follows the viewer", rows)
    except ui.NoItem:
        pick = ""
    if not pick:
        return 0
    return then_wait(ctx.self_path, "--auto-reveal", pick)


def view_theme(ctx, action):
    """Choose a theme for the viewer, the folder view, the tree, and the reader
    (or herdr, to follow Herdr), with a sample of each, and show the result."""
    now = mode.setting(ctx.home)
    print(f"  The theme of hopen: {now}. Choose a new one. Esc keeps it.", flush=True)
    try:
        pick = ui.choose("Theme", look.view_rows(now, look.menu_colors()), ansi=True)
    except ui.NoItem:
        pick = ""
    if not pick or pick == now:
        return 0
    return then_wait(ctx.self_path, "--theme", pick)


def syntax_style(ctx, action):
    """Choose the syntax style of the viewer (herdspace or neovim), with a
    sample of each, and show the result."""
    now = syntaxstyle.setting(ctx.home, "style")
    print(f"  The syntax style: {now}. Choose a new one. Esc keeps it.", flush=True)
    colors = ui.has_fzf() and ui.ui_color()
    try:
        pick = ui.choose("Syntax style", look.style_rows(now, mode.look(ctx.home), colors), ansi=True)
    except ui.NoItem:
        pick = ""
    if not pick or pick == now:
        return 0
    return then_wait(ctx.self_path, "--syntax-style", pick)


def viewer_background(ctx, action):
    """Choose auto, on, or off for the painted background of the viewer."""
    rows = "\n".join(f"{value}\t{value:<5} {label}" for value, label in syntaxstyle.BACKGROUND_LABELS.items())
    try:
        pick = ui.choose("Background of the viewer", rows)
    except ui.NoItem:
        pick = ""
    if not pick:
        return 0
    return then_wait(ctx.self_path, "--background", pick)


def move_pane(ctx, side):
    """Move the pane that had the focus next to its neighbor. A reason that it
    did nothing stays on the screen until a key."""
    reason = arrange.move_next_to(ctx.pane, side)
    return then_wait(print, reason) if reason else 0


ACTIONS = {
    "apply:": lambda ctx, action: then_wait(ctx.self_path, "--apply", action[len("apply:"):]),
    "split-right": lambda ctx, action: panes.split_run(ctx.place, "right", ctx.dir),
    "split-down": lambda ctx, action: panes.split_run(ctx.place, "down", ctx.dir),
    "move-right": lambda ctx, action: move_pane(ctx, "right"),
    "move-left": lambda ctx, action: move_pane(ctx, "left"),
    "move-above": lambda ctx, action: move_pane(ctx, "above"),
    "move-below": lambda ctx, action: move_pane(ctx, "below"),
    "move-stack": lambda ctx, action: move_pane(ctx, "stack"),
    "zoom": lambda ctx, action: panes.herdr_run("pane", "zoom", "--pane", ctx.pane, "--toggle"),
    "terminal": lambda ctx, action: terminal.toggle(ctx.home, ctx.place, ctx.dir),
    "tree": lambda ctx, action: treepane.toggle(ctx.home, ctx.place, ctx.dir),
    "templates": lambda ctx, action: then_wait(ctx.self_path, "--templates"),
    "text-size": text_size,
    "icons": file_icons,
    "breadcrumbs": path_header,
    "auto-reveal": tree_follow,
    "scroll-past": scroll_past,
    "diff-colors": diff_colors,
    "view-theme": view_theme,
    "syntax-style": syntax_style,
    "viewer-background": viewer_background,
}
