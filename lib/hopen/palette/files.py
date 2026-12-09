"""The Files group of the command palette."""
import os
import re
import shlex
import shutil
import subprocess
import sys

from .. import core, panes, prefix, quickopen, search, ui
from . import open_place, then_wait


# The keys that a palette action sends to the viewer of the pane before the palette.
VIEWER_KEYS = {
    "view-symbols": ("gs", "Go to a symbol in the viewer (or a heading in the reader)"),
    "view-outline": ("go", "Show or hide the outline of the viewer"),
    "view-fold-all": ("zM", "Close all folds in the viewer"),
    "view-unfold-all": ("zR", "Open all folds in the viewer"),
    "view-blame": ("gb", "Show or hide the git blame of the line in the viewer"),
    "view-blame-commit": ("gB", "Show the commit of the line in the viewer"),
}


def viewer_keys(ctx, action):
    """Press the keys of ACTION in the viewer of the pane that was in front of
    the palette. Only a pane that runs the viewer or the reader gets them: a
    shell would type them."""
    keys = VIEWER_KEYS[action][0]
    if not ctx.pane or not panes.pane_runs(ctx.pane, "viewer"):
        def say():
            print("  The pane before the palette does not show a file in the viewer.")
            print(f"  Open a file with hopen --view FILE, then choose this action again (it presses {keys}).")
        return then_wait(say)
    core.run(["herdr", "pane", "send-text", ctx.pane, keys], stdout=subprocess.DEVNULL)
    return 0


def items(ctx):
    # In Herdr, quick open replaces the find action.
    fzf = bool(shutil.which("fzf"))
    if not ctx.pane and fzf:
        ctx.add("find", "Files", "Find a file, and open it", "ff")
    if ctx.pane and fzf:
        ctx.add("quick", "Files", "Quick open: a file in the viewer, or in your editor with Ctrl+E", f"Cmd+P, {prefix.now(ctx.home)} F")
        ctx.add("quick-folder", "Files", "Quick open a folder: view it, or open a shell there",
                f"Cmd+Shift+O, {prefix.now(ctx.home)} Shift+F")
    if shutil.which("rg"):
        ctx.add("grep", "Files", "Search in the files, and open a result", "fif TEXT")
        ctx.add("ignored", "Files", "Choose folders, and search them with the ignored files", "hopen --with-ignored")
    if fzf:
        ctx.add("edit", "Files", "Edit a file in your editor", "hopen --edit")
    ctx.add("read-md", "Files", "Read a Markdown file, rendered", "hopen --read FILE.md")
    ctx.add("md-source", "Files", "View the source of a Markdown file, with its git changes (m switches in the reader)",
            "hopen --view FILE.md")
    ctx.add("view", "Files", "View a file of code, with its git changes", "hopen --view FILE")
    ctx.add("view-folder", "Files", "View the files of this folder, with their git changes", "hopen --view .")
    if ctx.pane:
        for action, (keys, label) in VIEWER_KEYS.items():
            ctx.add(action, "Files", label, f"{keys} in the viewer")


def stop(status):
    raise SystemExit(status)


def find(ctx, action):
    panes.run_at(ctx.place, "here", "find", ctx.dir, f"{shlex.quote(ctx.self_path)} --find")


def quick(ctx, action):
    return quickopen.quick_open(ctx.dir, [], ctx.home)


def quick_folder(ctx, action):
    return quickopen.quick_folder(ctx.dir, ctx.home)


def ignored(ctx, action):
    # Only the chosen folders are read, so the search stays fast.
    top = core.run(["git", "-C", ctx.dir, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    folder = top.stdout.rstrip("\n") if top.returncode == 0 else ctx.dir
    old = os.getcwd()
    os.chdir(folder)
    try:
        names = sorted(search.list_folders(), key=core.collate)
    finally:
        os.chdir(old)
    if not names:
        then_wait(lambda: print(f"  No folder in {folder}."))
        stop(0)
    try:
        picked = ui.pick_folders("\n".join(names))
    except ui.NoItem as error:
        print(f"  [err]  {error}", file=sys.stderr)
        stop(1)
    if not picked:
        stop(0)
    search_in = [search.search_dir(name) for name in picked if name]
    try:
        choice = ui.choose("Search", "open\tOpen a file of these folders\ntext\tSearch the text in these folders")
    except ui.NoItem as error:
        print(f"  [err]  {error}", file=sys.stderr)
        stop(1)
    if choice == "open":
        return quickopen.quick_open(folder, search_in, ctx.home)
    if choice == "text":
        text = ui.ask_text("Search for")
        if not text:
            stop(0)
        return quickopen.grep_files(folder, text, search_in, ctx.home)
    return 0


def grep(ctx, action):
    text = ui.ask_text("Search for")
    if not text:
        stop(0)
    panes.run_at(ctx.place, "here", "search", ctx.dir, f"{shlex.quote(ctx.self_path)} --grep {shlex.quote(text)}")


def edit(ctx, action):
    """Choose a file of the folder, and edit it in your editor ($VISUAL, then
    $EDITOR, then nano or vi). hopen --edit does the choosing."""
    return open_place(ctx, "edit", "edit", ctx.dir, f"{shlex.quote(ctx.self_path)} --edit")


def pick_markdown(ctx):
    """Choose a Markdown file of the folder: its name, relative to the folder."""
    out = core.run(search.files_command([]), cwd=ctx.dir, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         text=True, errors="surrogateescape").stdout
    names = sorted((quickopen.file_line(line) for line in out.split("\n") if line), key=core.collate)
    names = [name for name in names if re.search(r"\.(md|markdown)$", name, re.I)]
    if not names:
        then_wait(lambda: print(f"  No Markdown file in {ctx.dir}."))
        stop(0)
    try:
        pick = ui.choose("Markdown file", "\n".join(f"{name}\t{name}" for name in names))
    except ui.NoItem as error:
        print(f"  [err]  {error}", file=sys.stderr)
        stop(1)
    if not pick:
        stop(0)
    return pick


def read_md(ctx, action):
    pick = pick_markdown(ctx)
    return open_place(ctx, "read-md", os.path.basename(pick), ctx.dir,
                      f"{shlex.quote(ctx.self_path)} --read {shlex.quote(pick)}", popup=True)


def md_source(ctx, action):
    """Choose a Markdown file, and show its source in the code viewer, with Markdown colors and git changes."""
    pick = pick_markdown(ctx)
    return open_place(ctx, "md-source", os.path.basename(pick), ctx.dir,
                      f"{shlex.quote(ctx.self_path)} --view {shlex.quote(pick)}", popup=True)


def view(ctx, action):
    """Choose a file of the folder, and show it in the code viewer."""
    out = core.run(search.files_command([]), cwd=ctx.dir, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                   text=True, errors="surrogateescape").stdout
    names = sorted((quickopen.file_line(line) for line in out.split("\n") if line), key=core.collate)
    if not names:
        then_wait(lambda: print(f"  No file in {ctx.dir}."))
        stop(0)
    try:
        pick = ui.choose("File to view", "\n".join(f"{name}\t{name}" for name in names))
    except ui.NoItem as error:
        print(f"  [err]  {error}", file=sys.stderr)
        stop(1)
    if not pick:
        stop(0)
    return open_place(ctx, "view", os.path.basename(pick), ctx.dir,
                      f"{shlex.quote(ctx.self_path)} --view {shlex.quote(pick)}", popup=True)


def view_folder(ctx, action):
    """Show this folder in the folder list of the viewer."""
    return open_place(ctx, "view-folder", os.path.basename(ctx.dir) or ctx.dir, ctx.dir,
                      f"{shlex.quote(ctx.self_path)} --view {shlex.quote(ctx.dir)}", popup=True)


ACTIONS = {
    "find": find,
    "quick": quick,
    "quick-folder": quick_folder,
    "ignored": ignored,
    "grep": grep,
    "edit": edit,
    "read-md": read_md,
    "md-source": md_source,
    "view": view,
    "view-folder": view_folder,
    **{action: viewer_keys for action in VIEWER_KEYS},
}
