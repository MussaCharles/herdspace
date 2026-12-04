"""The command palette, like Ctrl+Shift+P in VS Code.

The palette lists each action as "Group: Action", with its key or command at
the right, as in VS Code. It shows only the actions that fit the place: in
Herdr or not, in a project with tasks, in a git folder, on a client, and with
the tools that are installed. The recent list keeps the ids of the last
actions, with no paths and no text that the person typed.

Each group is a module of this package with two parts: items(ctx), which adds
its actions with ctx.add, and ACTIONS, a table from an action id to the
function that runs it. An id that ends with ":" matches each id that starts
with it, for example "open:" for "open:work".
"""
import importlib
import os
import subprocess
import sys

from .. import core, panes, places, prefix, ui

GROUPS = ["projects", "tasks", "files", "git", "agents", "layout", "tabs", "sessions", "network", "docker", "system",
          "herdspace", "herdr", "help"]
KEYS = {"ctrl-v": "right", "ctrl-s": "down", "alt-v": "left", "alt-s": "up", "ctrl-t": "tab"}


def group_module(name):
    return importlib.import_module(f"{__name__}.{name}")


class Context:
    """What an action needs: the folder, the path of hopen, the home folder,
    and the place in Herdr. ctx.place.where is the place that the person
    chose: right, down, tab, or ""."""

    def __init__(self, folder, self_path, home, place):
        self.dir, self.self_path, self.home, self.place = folder, self_path, home, place
        self.items = []

    @property
    def pane(self):
        return self.place.pane

    def add(self, action, group, text, hint=""):
        """Add one action, as (id, group, line, line with colors). The line
        with colors has the group in its color and the hint dim."""
        line = f"{group}: {text}"
        color = ui.sgr(ui.group_color(group)) + group + ui.RESET + f": {text}"
        if hint:
            pad = " " * (58 - len(line)) if len(line) < 58 else ""
            line = "%-58s %s" % (line, hint)
            color = color + pad + " " + ui.sgr(ui.UI_DIM) + hint + ui.RESET
        self.items.append((action, group, line, color))


# The menu "Where?" lives in places.py, so that quick open for folders uses
# it too. These names stay here for the palette and its tests.
PLACES, places_file, last_places, save_place = places.PLACES, places.places_file, places.last_places, places.save_place


def choose_place(ctx, name):
    return places.choose(ctx.home, name, places.PLACES)


def open_place(ctx, name, label, folder, command, default="right", popup=False):
    """Open COMMAND in FOLDER in a new pane or tab, for the action NAME. In
    Herdr, with no place chosen yet, the menu "Where?" asks: a new pane on
    the right, on the left, below, or above, or a new tab, and with POPUP,
    this popup. DEFAULT comes first the first time. After that, the place of
    the last time comes first, so that Enter keeps it. Esc goes back to the
    palette. Ctrl+V, Ctrl+S, and Ctrl+T in the palette skip the menu."""
    if ctx.place.where or not ctx.pane:
        panes.run_at(ctx.place, default, label, folder, command)
        return 0
    rows = places.first(places.PANES, default)
    if popup and panes.in_popup():
        rows = rows + [("popup", "Here, in this popup")]
    where = places.choose(ctx.home, name, rows)
    if not where:
        return BACK
    ctx.place.where = "" if where == "popup" else where
    panes.run_at(ctx.place, "here" if where == "popup" else where, label, folder, command)
    return 0


def run_tool(ctx, label, command, default="tab"):
    """Run the full-screen program COMMAND, for example btop. In a popup with
    no place chosen, a menu asks where: in the popup, in a new pane on a side,
    or in a new tab. Esc goes back to the palette. In the popup, when the
    program ends, Enter closes the popup and Esc goes back. With Ctrl+V,
    Ctrl+S, or Ctrl+T, or outside a popup, it opens in DEFAULT or the chosen
    place, with no menu."""
    import signal
    if panes.in_popup() and not ctx.place.where and ctx.pane:
        where = choose_place(ctx, label.split(" ")[0])
        if not where:
            return BACK
        if where != "popup":
            ctx.place.where = where
    if not (panes.in_popup() and not ctx.place.where):
        panes.run_at(ctx.place, default, label, ctx.dir, command)
        return 0
    old = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        core.run(["bash", "-c", command], cwd=ctx.dir,
                 preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
    finally:
        signal.signal(signal.SIGINT, old)
    return then_wait(lambda: None)


def then_wait(action, *args):
    """Run a command, or a function that prints a result. In a popup, wait for
    a key, so that the person can read the result: Enter closes the popup, and
    Esc returns BACK, so that the palette opens again."""
    if callable(action):
        try:
            action(*args)
        except Exception:
            pass
    else:
        try:
            core.run([action, *args])
        except OSError as error:
            print(f"hopen: {action}: {error.strerror}", file=sys.stderr)
    sys.stdout.flush()
    if panes.in_popup() and ui.wait_close_or_back() == "back":
        return BACK
    return 0


def owner(action):
    """The names of the groups whose table has ACTION."""
    found = []
    for name in GROUPS:
        for key in group_module(name).ACTIONS:
            if action == key or (key.endswith(":") and action.startswith(key)):
                found.append(name)
                break
    return found


def items(ctx):
    for name in GROUPS:
        group_module(name).items(ctx)


def recent_file(home):
    cache = os.environ.get("XDG_CACHE_HOME") or os.path.join(home, ".cache")
    return os.path.join(cache, "herdspace", "palette-recent")


def remember(action, path):
    """Put ACTION first in the recent list, with at most 4 older ids. Agent
    ids change, so they stay out."""
    if action.startswith("agent:"):
        return
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
    except OSError:
        return
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            lines = handle.read().split("\n")
        if lines and lines[-1] == "":
            lines.pop()
    except OSError:
        lines = []
    keep = [line for line in lines if line != action][:4]
    try:
        with open(path + ".new", "w", encoding="utf-8") as handle:
            handle.write("".join(line + "\n" for line in [action] + keep))
        os.replace(path + ".new", path)
    except OSError:
        pass


def menu_rows(ctx, recent_path):
    """The rows of the menu: the recent actions first, in the group "Recently
    used", and then the other actions. Each action is one row, so that a
    search does not show it two times."""
    try:
        with open(recent_path, encoding="utf-8", errors="replace") as handle:
            ids = [line for line in handle.read().split("\n") if line]
    except OSError:
        ids = []
    recent = []
    for action in ids:
        match = next((item for item in ctx.items if item[0] == action), None)
        if match and match[0] not in [row[0] for row in recent]:
            recent.append((match[0], "Recently used", match[2], match[3]))
    used = {row[0] for row in recent}
    return recent + [item for item in ctx.items if item[0] not in used]


def menu(ctx, recent_path, read=None):
    """Show the menu, and return (id, place), or None. In fzf, Ctrl+V, Ctrl+S,
    and Ctrl+T choose the place. In the numbered menu, a word after the name
    or the number does: "edit right", "3 down", "git tab". The recent actions
    come first. With no fzf, the numbered menu has a heading for each group.
    An unknown answer raises ui.NoItem."""
    rows = menu_rows(ctx, recent_path)
    if ui.has_fzf():
        header = "Type to filter. Enter runs. Esc closes. At the right: the key or the command of each action."
        if ctx.pane:
            key = prefix.now(ctx.home)
            header += (f"\nThis palette: Cmd+Shift+P, or {key}, then A. On Linux, Cmd keys are Ctrl+Shift"
                       f" (Cmd+P is {key}, then F).")
            header += ("\nAn action that opens something asks where. Or press Ctrl+V (right), Alt+V (left), Ctrl+S (below),"
                       " Alt+S (above), Ctrl+T (tab).")
        field = "4" if ui.ui_color() else "3"
        text = "\n".join("\t".join(row) for row in rows)
        out = ui.run_fzf("Command palette", text, "--ansi", "--delimiter", "\t", "--with-nth", field, "--prompt",
                         "> ", "--header", header, "--expect", ",".join(KEYS), "--height", "100%",
                         "--reverse", "--no-multi", "--tiebreak=index")
        lines = out.split("\n")
        key, chosen = (lines + ["", ""])[:2]
        action = chosen.split("\t")[0]
        if not action:
            return None
        return action, KEYS.get(key, "")
    last = ""
    for number, row in enumerate(rows, 1):
        if row[1] != last:
            print(f"\n  {row[1]}", file=sys.stderr)
            last = row[1]
        print("  %3d) %s" % (number, row[2]), file=sys.stderr)
    if ctx.pane:
        print("\n  A word after the action opens a program in another place: right, down, left, up, or tab.", end="",
              file=sys.stderr)
    print("\n  Action? Type a number or a name: ", end="", file=sys.stderr, flush=True)
    answer = (read or ui._tty_line)()
    where = ""
    for word in ("right", "down", "left", "up", "tab"):
        if answer.endswith(" " + word):
            where, answer = word, answer[: -len(word) - 1]
            break
    if answer == "":
        return None
    ids = [row[0] for row in rows]
    if answer.isdigit():
        action = ids[int(answer) - 1] if 0 < int(answer) <= len(ids) else ""
    else:
        action = answer if answer in ids else ""
    if not action:
        raise ui.NoItem(f"No action {answer}.")
    return action, where


# An action returns BACK when the person pressed Esc after its result: the
# palette opens again in the same popup.
BACK = "back"


def run(ctx, action):
    for name in GROUPS:
        table = group_module(name).ACTIONS
        for key, func in table.items():
            if action == key or (key.endswith(":") and action.startswith(key)):
                result = func(ctx, action)
                return 0 if result is None else result
    return 0


def palette(self_path, home, print_only=False):
    """Show the actions that fit the current folder and place, and run the one
    that the person chooses. With PRINT_ONLY, print the actions only."""
    folder = os.environ.get("HERDR_ACTIVE_PANE_CWD") or os.environ.get("PWD") or os.getcwd()
    if print_only:
        ctx = Context(folder, self_path, home, panes.Place.active())
        items(ctx)
        for action, _, line, _ in ctx.items:
            print(f"{action}\t{line}")
        return 0
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise core.Fail("hopen --palette needs a terminal.")
    while True:
        result = palette_once(folder, self_path, home)
        if result != BACK:
            return result
        print("\033[2J\033[H", end="", flush=True)


def palette_once(folder, self_path, home):
    """Show the palette one time, and run the chosen action."""
    ctx = Context(folder, self_path, home, panes.Place.active())
    items(ctx)
    path = recent_file(home)
    try:
        chosen = menu(ctx, path)
    except ui.NoItem as error:
        print(f"  [err]  {error}", file=sys.stderr)
        return 1
    if not chosen:
        return 0
    action, ctx.place.where = chosen
    remember(action, path)
    try:
        os.chdir(folder)
    except OSError:
        raise core.Fail(f"No folder {folder}.")
    return run(ctx, action)
