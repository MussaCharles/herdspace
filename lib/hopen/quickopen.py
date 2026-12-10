"""Quick open, like Ctrl+P in VS Code, and the menus of hopen --find and --grep.

Quick open lets the person choose a file of the project, and opens it with the
focus on it. In Herdr, Enter opens the file in the focused pane when it runs
a Neovim or Vim, or is a shell at its prompt, else in the Neovim pane of the tab, else in
a new split on the right. A shell or a new split shows a file of code in the
viewer of hopen (hopen --view), and a Markdown file in the reader. Ctrl+V,
Alt+V, Ctrl+S, Alt+S, and Ctrl+T open the file in a new pane on a side or in
a new tab. A new pane runs its program with exec, so that the pane closes
when the program quits. Ctrl+E opens the editor in place of the viewer or the
reader.
"""
import os
import re
import shlex
import shutil
import subprocess
import sys

from . import core, editor, icons, mode, panes, places, search, ui

KEYS = {"ctrl-v": "right", "ctrl-s": "down", "alt-v": "left", "alt-s": "up", "ctrl-t": "tab"}
EXPECT = ",".join(KEYS) + ",ctrl-e"
MARKDOWN_HELP = ("A Markdown file opens in the reader, and a file of code in the viewer. "
                 "Ctrl+E opens your editor.")


def need(command, what):
    if not shutil.which(command):
        raise core.Fail(f"{what} needs {command}. The server setup installs it.")


def need_terminal(what):
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise core.Fail(f"{what} needs a terminal.")


def file_line(path):
    """A path of the file list as the menu shows it: no "./" in front, except
    for a name that starts with "-", which keeps it."""
    return re.sub(r"^\./([^-])", r"\1", path)


def dimmed(path):
    return ui.dim_folders([file_line(path)])[0]


def preview_file(field="{}"):
    """The preview command. FIELD is the placeholder of fzf for the path: {2}
    when an icon is in front of it."""
    return f"bat --color=always --style=numbers {field}" if shutil.which("bat") else f"cat {field}"


def with_icons(home, transform, is_dir=False):
    """TRANSFORM with an icon in front of each path, for fzf. Returns the new
    function, the fzf options, and the placeholder of the path. The icon and
    the path are two fields, split by a tab: --nth 2 searches only the path,
    and {2} is the path in the preview. With the icons off (see icons.py),
    nothing changes."""
    if not icons.enabled(home):
        return transform, [], "{}"
    codes = icons.codes(mode.look(home)) if ui.ui_color() else {}

    def line(path):
        glyph, family = icons.icon(os.path.basename(path.rstrip("/")), is_dir)
        return codes.get(family, "") + glyph + (ui.RESET if codes else "") + "\t" + transform(path)

    return line, ["--delimiter", "\t", "--nth", "2", "--tabstop", "2"], "{2}"


def path_of(line, extra):
    """The path of a line that fzf printed. With the icons on (EXTRA is not
    empty), it is the text after the icon and the tab. Else a tab is part of
    the name."""
    return line.split("\t", 1)[-1] if extra else line


def choose(folder, search_in, home):
    """Ask for a file with the menu of quick open. Returns (root, key, name,
    place): the top of the project, the key that ended the menu ("" for
    Enter), the path from the top, and the Herdr place of this process. The name
    is "" when the person closed the menu."""
    need("fzf", "hopen --quick-open")
    need_terminal("hopen --quick-open")
    top = core.run(["git", "-C", folder, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    root = top.stdout.rstrip("\n") if top.returncode == 0 else folder
    place = panes.Place.active()
    header = "Type to filter. Enter opens the file. Esc closes."
    if place.pane:
        header += "\nCtrl+V opens the file in a new pane on the right, Alt+V on the left, Ctrl+S below, Alt+S above, Ctrl+T in a new tab."
    header += "\n" + MARKDOWN_HELP
    shown, extra, field = with_icons(home, dimmed)
    out = ui.run_fzf_from("Quick open", search.files_command(search_in), root, shown, "--ansi", "--prompt",
                          "Open file > ", "--header", header, "--expect", EXPECT,
                          "--preview", preview_file(field), "--height", "100%", "--reverse", *extra)
    lines = out.split("\n")
    key, name = (lines + ["", ""])[:2]
    return root, key, path_of(name, extra) if name else "", place


def quick_open(folder, search_in, home):
    root, key, name, place = choose(folder, search_in, home)
    if not name:
        return 0
    read = key != "ctrl-e"
    if not place.pane:
        os.chdir(root)
        editor.open_file(name, read=read)
    place.where = KEYS.get(key, "")
    panes.open_target(place, f"{root}/{name}", root, "", home, read=read)
    return 0


def folder_line(path):
    """A folder of the list, with no "/" at the end, as file_line shows it."""
    return file_line(path.rstrip("/") or path)


def folder_preview(field="{}"):
    return f"ls -A -p -- {field}"


def quick_folder(folder, home):
    """Choose a folder of the project. Enter asks where to show it in the
    folder list of the viewer, or where to go there with a shell. The keys
    open a shell there in a new pane or tab. Outside Herdr, print the folder,
    so that cd "$(hopen --quick-folder)" goes there."""
    need("fzf", "hopen --quick-folder")
    need_terminal("hopen --quick-folder")
    top = core.run(["git", "-C", folder, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    root = top.stdout.rstrip("\n") if top.returncode == 0 else folder
    place = panes.Place.active()
    header = "Type to filter. Enter chooses the folder. Esc closes."
    if place.pane:
        header = "Type to filter. Enter views the folder, or opens a shell there. Esc closes."
        header += "\nCtrl+V opens a shell there on the right, Alt+V on the left, Ctrl+S below, Alt+S above, Ctrl+T in a new tab."
    shown, extra, field = with_icons(home, lambda line: ui.dim_folders([folder_line(line)])[0], True)
    out = ui.run_fzf_from("Quick open a folder", search.folders_command(), root, shown, "--ansi", "--prompt",
                          "Folder > ", "--header", header, "--expect", ",".join(KEYS), "--preview",
                          folder_preview(field), "--height", "100%", "--reverse", *extra)
    lines = out.split("\n")
    key, name = (lines + ["", ""])[:2]
    if not name:
        return 0
    name = path_of(name, extra)
    path = os.path.normpath(os.path.join(root, name))
    if not place.pane:
        print(path)
        return 0
    return go_folder(place, path, KEYS.get(key, ""), home)


def go_folder(place, path, where, home):
    """Show PATH in the folder list of the viewer, go there in the current
    pane, or open a shell there in WHERE. With no WHERE, the menu "Where?"
    asks: the viewer comes first, until the person chooses another place."""
    shell = panes.pane_runs(place.pane, "shell")
    if not where:
        rows = [row for row in places.FOLDERS if shell or row[0] not in ("here", "view-here")]
        where = places.choose(home, "folder-view", rows)
        if not where:
            return 0
    if where.startswith("view-"):
        command = editor.viewer_command(path)
        side = where[len("view-"):]
        if side == "here":
            panes.run_in(place.pane, command)
            return 0
        place.where = side
        panes.run_at(place, side, os.path.basename(path) or path, path, "exec " + command)
        return 0
    if where == "here":
        panes.run_in(place.pane, f"cd -- {shlex.quote(path)}")
        return 0
    place.where = where
    panes.run_at(place, where, os.path.basename(path) or path, path)
    return 0


def find_file(folder, search_in, edit=False):
    need("fzf", "hopen --find")
    need_terminal("hopen --find")
    shown, extra, field = with_icons(os.environ.get("HOME", ""), dimmed)
    name = path_of(ui.run_fzf_from("Find a file", search.files_command(search_in), folder, shown, "--ansi",
                                   "--prompt", "Open file > ", "--preview", preview_file(field), "--height", "80%",
                                   "--reverse", *extra).rstrip("\n"), extra)
    if not name:
        return 0
    os.chdir(folder)
    editor.open_file(name, read=not edit)


def grep_files(folder, text, search_in, home):
    need("rg", "hopen --grep")
    need("fzf", "hopen --grep")
    need_terminal("hopen --grep")
    preview = ("bat --color=always --style=numbers --highlight-line {2} {1}" if shutil.which("bat")
               else "sed -n '{2},+20p' {1}")
    command = search.text_command(text, search_in)
    args = ["--ansi", "--delimiter", ":", "--prompt", f"Search {text} > "]
    if not panes.in_popup():
        hit = ui.run_fzf_from("Search", command, folder, lambda line: line, *args, "--preview", preview,
                              "--preview-window", "+{2}-5", "--height", "80%", "--reverse").rstrip("\n")
        if not hit:
            return 0
        os.chdir(folder)
        fields = hit.split(":")
        editor.open_file(fields[0], fields[1] if len(fields) > 1 else "", text)
    # In a Herdr popup, the result opens like quick open, at its line.
    env = os.environ.get
    place = panes.Place(env("HERDR_ACTIVE_PANE_ID") or "", env("HERDR_ACTIVE_WORKSPACE_ID") or "",
                        env("HERDR_ACTIVE_TAB_ID") or "")
    out = ui.run_fzf_from("Search", command, folder, lambda line: line, *args, "--header",
                          "Enter opens the result. Ctrl+V opens it in a new pane on the right, Alt+V on the left, Ctrl+S below, Alt+S above,"
                          " Ctrl+T in a new tab.\n"
                          + MARKDOWN_HELP, "--expect", EXPECT, "--preview", preview, "--preview-window", "+{2}-5",
                          "--height", "100%", "--reverse")
    lines = out.split("\n")
    key, hit = (lines + ["", ""])[:2]
    if not hit:
        return 0
    place.where = KEYS.get(key, "")
    fields = hit.split(":")
    panes.open_target(place, f"{os.path.abspath(folder)}/{fields[0]}", folder, fields[1] if len(fields) > 1 else "", home,
                      text, key != "ctrl-e")
    return 0
