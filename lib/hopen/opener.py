"""hopen --open: choose a file, a folder, or a workspace to open, as File >
Open, Open Folder, Open Workspace from File, and Open Recent of VS Code.

The picker starts in the folder of the pane. It lists the folders first, then
the files, with their icons. Typing filters the list. Enter goes into a folder
or opens a file or a list. Backspace on an empty filter, and the row "..", go
up. Tab opens a folder itself, and a typed path that ends with "/" goes there.
At the start, the last folders and workspaces show first, in the group Recent.

What each choice does is in opening.py. This module only chooses, so that it
starts as fast as the viewer: it imports only the small modules.

The picker is built to show at once, also for a large folder:

- The first frame has the first FIRST entries of the folder, read with
  os.scandir, which needs no stat for each entry. A folder with more entries
  goes on in a thread that starts after the first frame, and the list is
  complete when it ends ("Reading the folder" shows until then).
- A key press filters the names that are in memory. Nothing reads a file.
- The rows on the screen are built when the frame is drawn, and no more.
"""
import os
import re
import signal

from . import cells, core, folder, icons, mode, pager, ui

FIRST = 400  # The entries that the first frame has, before the thread reads the rest.
RECENT_SHOWN = 8  # The recent folders and workspaces that the start of the picker shows.
UP = ".."
HELP = (("type", "filter the list"), ("Enter", "open, or go into a folder"),
        ("↑ ↓ Ctrl+P Ctrl+N", "move"), ("→", "go into the folder"),
        ("Backspace ←", "delete a letter, or go up"),
        ("Tab Ctrl+O", "open this folder"), ("Ctrl+R", "recent folders, workspaces"),
        ("Ctrl+U", "clear the filter"), ("~/ /", "at the start: go to a path"),
        ("Esc", "clear the filter, or close"), ("Ctrl+C Ctrl+G", "close"), ("F1 ?", "this help"))
LIST_NAMES = ("herdspace.toml",)
LIST_END = ".code-workspace"


def list_kind(name):
    """True for the name of a list of projects: a herdspace.toml file or a
    VS Code workspace file."""
    return name in LIST_NAMES or name.endswith(LIST_END)


class Row:
    """One row of the picker. KIND is "header", "up", "dir", "file", "list",
    or "recent" (a recent folder or workspace). NAME is the name, SHOWN is
    what the row shows, and PATH is absolute. A row of an entry joins its path
    only when it is asked for, so that 50,000 rows cost little."""
    __slots__ = ("kind", "name", "_path", "is_dir", "shown", "hint")

    def __init__(self, kind, name, path="", is_dir=False, hint="", shown=None):
        self.kind, self.name, self._path, self.is_dir, self.hint = kind, name, path, is_dir, hint
        self.shown = shown if shown is not None else (
            cells.CONTROL.sub("?", name) + ("/" if is_dir and kind in ("dir", "recent") else ""))

    @property
    def path(self):
        return self._path if isinstance(self._path, str) else os.path.join(self._path[0], self.name)


def rank(name, query):
    """How well the filter QUERY (in lower case) fits NAME (in lower case):
    0 for a name that starts with it, 1 for a name that has it, 2 for a name
    that has its letters in order, and -1 for no match."""
    if name.startswith(query):
        return 0
    if query in name:
        return 1
    i = 0
    for char in name:
        if char == query[i]:
            i += 1
            if i == len(query):
                return 2
    return -1


def positions(name, query):
    """The places in the lowercase NAME that a match with QUERY marks."""
    start = name.find(query)
    if start >= 0:
        return list(range(start, start + len(query)))
    found, i = [], 0
    for k, char in enumerate(name):
        if i < len(query) and char == query[i]:
            found.append(k)
            i += 1
    return found if i == len(query) else []


class Reader:
    """Read one folder in steps. take(n) gives the next n entries."""

    def __init__(self, path):
        self.path = path
        self.scan = os.scandir(path)
        self.done = False
        self.cancel = False

    def take(self, count=None):
        found = []
        try:
            for item in self.scan:
                name = item.name
                if name != ".git":
                    try:
                        is_dir = item.is_dir()
                    except OSError:
                        is_dir = False
                    found.append(folder.Entry(name, is_dir))
                if (count is not None and len(found) >= count) or self.cancel:
                    return found
        except OSError:
            pass
        self.done = True
        self.scan.close()
        return found

    def close(self):
        self.cancel = True
        self.scan.close()


def order(entries):
    """Folders first, then files, each in the order of the names with no case."""
    return sorted(entries, key=lambda e: (not e.is_dir, e.name.casefold(), e.name))


class Opener(pager.Pager):
    framed = False  # The picker is a menu, like the popups of Herdr, not a pane.
    HELP = HELP  # The keys of the help box (the module constant).
    WAKE_KEYS = ((b"r", "resize"), (b"d", "read"))

    def __init__(self, path, home, fd_in=0, fd_out=1, look="dark", recent=()):
        super().__init__(os.path.join(home or "/tmp", ".cache", "herdspace", "viewer"), fd_in, fd_out)
        self.home, self.look = home, look
        self.codes = {style: ui.sgr(color) for style, color in mode.syntax_colors(look).items()}
        self.icons = icons.enabled(home)
        self.icon_codes = icons.codes(look) if self.icons else {}
        self.recent = list(recent)  # (kind, path) of the recent folders and workspaces, newest first.
        self.start = os.path.abspath(path)
        self.places = {}  # {folder: name of the row that had the cursor}
        self.query = ""
        self.result = None  # (kind, path): "file", "dir", or "list", when the person chose.
        self.reader = None
        self.generation = 0
        self.reading = False
        self.lines = []  # The rows that show, with the headers.
        self.cursor = 0
        self.rows_cache = {}
        self.open_path(self.start, recent=True)

    def apply_look(self, look):
        super().apply_look(look)
        mode.apply_ui(look)
        self.codes = {style: ui.sgr(color) for style, color in mode.syntax_colors(look).items()}
        self.icon_codes = icons.codes(look) if self.icons else {}
        self.rows_cache = {}

    # The folder --------------------------------------------------------------

    def open_path(self, path, choose="", recent=False):
        """Show the folder PATH, with the cursor on the entry CHOOSE, or where
        it was the last time. With RECENT, the recent list shows at the top."""
        reader = Reader(path)
        first = reader.take(FIRST)
        if self.reader:
            self.reader.close()
        self.generation += 1
        self.path, self.reader = path, reader
        self.reading = not reader.done
        self.set_entries(order(first))
        self.show_recent = recent
        self.query = ""
        self.choose = choose or self.places.get(path, "")
        self.build()
        self.rows_cache = {}

    def set_entries(self, entries):
        """Use ENTRIES, and keep their names in lower case for the filter."""
        self.entries = entries
        self.folded = [entry.name.casefold() for entry in entries]

    def finish_read(self):
        """The thread has read the rest: use all the entries."""
        found = self.found
        if found is None or found[0] != self.generation:
            return
        self.set_entries(order(self.entries_first + found[1]))
        self.reading = False
        name = self.current().name if self.current() else ""
        self.build(keep=name)

    def start_read(self):
        """Read the rest of a large folder in a thread, after the first frame."""
        if not self.reading or getattr(self, "thread_for", None) == self.generation:
            return
        self.thread_for = self.generation
        self.entries_first = list(self.entries)
        self.found = None
        import threading  # Only a large folder needs it.
        generation, reader = self.generation, self.reader

        def job():
            try:
                rest = reader.take()
            except Exception:  # The picker must keep running.
                rest = []
            if not reader.cancel:
                self.found = (generation, rest)
                self.wake(b"d")

        threading.Thread(target=job, daemon=True).start()

    # The rows ----------------------------------------------------------------

    def build(self, keep=""):
        """Make the rows from the entries, the recent list, and the filter.
        The cursor goes to the row named KEEP, or CHOOSE, or the first row
        that can be chosen."""
        query = self.query.casefold()
        rows = []
        if self.show_recent and self.recent:
            shown = []
            for kind, path in self.recent[:RECENT_SHOWN * 3]:
                name = os.path.basename(path.rstrip("/")) or path
                parent = os.path.dirname(path)
                if kind == "list" and name in LIST_NAMES:
                    # Many projects have a herdspace.toml, so the folder gives the name.
                    name = os.path.basename(parent) + "/" + name
                    parent = os.path.dirname(parent)
                if query and rank(name.casefold(), query) < 0:
                    continue
                shown.append(Row("recent", name, path, kind == "dir", core.short_path(parent, self.home)))
                if len(shown) >= RECENT_SHOWN:
                    break
            if shown:
                rows.append(Row("header", "Recent"))
                rows += shown
                rows.append(Row("header", core.short_path(self.path, self.home) or "/"))
        if os.path.dirname(self.path) != self.path and (not query or UP.startswith(query)):
            rows.append(Row("up", UP, os.path.dirname(self.path), True))
        chosen = []
        base = (self.path,)
        if query:
            # A regular expression checks "has the letters in order" in C, so that 50,000 names filter fast.
            subseq = re.compile(".*?".join(re.escape(char) for char in query)).search
            for entry, folded in zip(self.entries, self.folded):
                if query in folded:
                    score = 0 if folded.startswith(query) else 1
                elif subseq(folded):
                    score = 2
                else:
                    continue
                chosen.append((not entry.is_dir, score, entry))
        else:
            chosen = [(not entry.is_dir, 0, entry) for entry in self.entries]
        if query:
            chosen.sort(key=lambda t: (t[0], t[1]))
        for is_file, _, entry in chosen:
            kind = "dir" if entry.is_dir else ("list" if list_kind(entry.name) else "file")
            rows.append(Row(kind, entry.name, base, entry.is_dir, "", entry.shown))
        self.lines = rows
        self.rows_cache = {}
        self.cursor = 0
        want = keep or self.choose
        self.choose = ""
        if want:
            for k, row in enumerate(rows):
                if row.kind != "header" and row.name == want:
                    self.cursor = k
                    break
            else:
                self.first_row()
        else:
            self.first_row()
        self.keep_cursor()

    def first_row(self):
        """Put the cursor on the first row that can be chosen. With a filter,
        that is the first match; with none, the first folder or file, and the
        row .. only in an empty folder."""
        for k, row in enumerate(self.lines):
            if row.kind not in ("header", "up") or (row.kind == "up" and (self.query or self.only_up())):
                self.cursor = k
                return
        for k, row in enumerate(self.lines):
            if row.kind != "header":
                self.cursor = k
                return
        self.cursor = 0

    def only_up(self):
        return not any(row.kind not in ("header", "up") for row in self.lines)

    def current(self):
        return self.lines[self.cursor] if 0 <= self.cursor < len(self.lines) else None

    def total(self):
        return len(self.lines)

    # Drawing -----------------------------------------------------------------

    def layout(self):
        self.rows, self.cols, _ = pager.terminal_size(self.fd_out)
        self.height = max(1, self.rows - 2)
        self.keep_cursor()
        self.rows_cache = {}

    def keep_cursor(self):
        if self.cursor < self.top:
            self.top = self.cursor
        elif self.cursor >= self.top + self.height:
            self.top = self.cursor - self.height + 1
        self.top = max(0, min(self.top, max(0, len(self.lines) - self.height)))
        # Keep a header with the row below it when the list starts there.
        if self.top > 0 and self.lines[self.top].kind != "header" and self.lines[self.top - 1].kind == "header" \
                and self.cursor > self.top:
            self.top -= 1

    def row_text(self, k):
        row = self.lines[k]
        chosen = k == self.cursor
        cached = self.rows_cache.get(k)
        if cached is not None:
            return cached
        codes = self.codes
        dim = ui.sgr(ui.UI_DIM)
        if row.kind == "header":
            return " " + dim + cells.BOLD + cells.cut(row.shown, self.cols - 2) + cells.RESET
        lead, lead_width = "", 0
        if self.icons:
            if row.kind == "up":
                glyph, family = icons.FOLDER_OPEN, icons.FOLDER_FAMILY
            else:
                # A recent list shows "folder/herdspace.toml", so the icon comes from the file name.
                glyph, family = icons.icon(os.path.basename(row.path) if row.kind == "recent" else row.name, row.is_dir)
            lead = self.icon_codes.get(family, "") + glyph + cells.RESET + " "
            lead_width = 2
        hint = row.hint
        room = max(1, self.cols - 3 - lead_width - (cells.width_of(hint) + 2 if hint else 0))
        name = cells.cut(row.shown, room)
        if self.query and row.kind not in ("up",):
            plain = row.shown.casefold()
            spans = [(i, i + 1) for i in positions(plain, self.query.casefold()) if i < len(name)]
            if spans:
                name = pager.mark(name, spans)
        color = codes["head"] + cells.BOLD if row.is_dir else ""
        used = lead_width + cells.width_of(row.shown[:len(name)])
        gap = " " * max(1, self.cols - 3 - used - (cells.width_of(hint) if hint else 0))
        text = lead + color + name + cells.RESET + (gap + dim + hint + cells.RESET if hint else "")
        if chosen:
            return "  " + cells.bg(ui.UI_ROW) + text.replace(cells.RESET, cells.RESET + cells.bg(ui.UI_ROW)) + cells.RESET
        found = "  " + text
        self.rows_cache[k] = found
        return found

    def top_bar(self):
        """The first line: where the picker is, and the filter."""
        place = core.short_path(self.path, self.home) or "/"
        if not place.endswith("/"):
            place += "/"
        left = f" Open  {place}"
        room = max(8, self.cols - 12)
        if cells.width_of(left) > room:
            left = " Open  …" + left[-(room - 9):]
        text = ui.sgr(ui.UI_ACCENT) + cells.BOLD + left + cells.RESET + ui.sgr(ui.UI_FG) + self.query
        if self.query:
            text += "\033[7m \033[27m"
        else:
            text += "\033[7m \033[27m" + ui.sgr(ui.UI_DIM) + " type to filter" + cells.RESET
        return "\033[1;1H\033[2K" + text + cells.RESET

    def draw(self):
        out = ["\033[?2026h", self.top_bar()]
        total = len(self.lines)
        for y in range(self.height):
            k = self.top + y
            out.append(f"\033[{y + 2};1H\033[2K")
            if k < total:
                if k == self.cursor:
                    self.rows_cache.pop(k, None)
                out.append(self.row_text(k))
            elif k == 0:
                out.append(" " + ui.sgr(ui.UI_DIM) + ("No match." if self.query else "An empty folder.") + cells.RESET)
        out.append(self.status())
        out.append(self.help_over())
        out.append("\033[?2026l")
        self.write("".join(out))
        self.start_read()

    def status(self):
        row = self.current()
        count = sum(1 for r in self.lines if r.kind not in ("header", "up"))
        left = " Open "
        middle = f" {count}{'+' if self.reading else ''} "
        if self.message:
            return self.status_bar(left, middle, self.message)
        if self.reading:
            info = "Reading the folder"
        elif row is not None and row.kind in ("dir", "recent") and row.is_dir:
            info = "Enter: go in   Tab: open as a folder"
        elif row is not None and row.kind in ("list", "recent"):
            info = "Enter: open the workspace"
        elif row is not None and row.kind == "file":
            info = "Enter: open the file   Tab: open this folder"
        else:
            info = "Tab: open this folder"
        keys = "F1: keys   Esc: close"
        room = self.cols - cells.width_of(left) - len(middle) - len(keys) - 5
        info = cells.cut(info, room) if room > 0 else ""
        return self.status_bar(left, middle, f"{info}   {keys}" if info else keys)

    # Moves -------------------------------------------------------------------

    def move(self, step):
        """Move the cursor STEP rows, over the headers."""
        k, rows = self.cursor, self.lines
        if not rows:
            return
        direction = 1 if step > 0 else -1
        for _ in range(abs(step)):
            n = k + direction
            while 0 <= n < len(rows) and rows[n].kind == "header":
                n += direction
            if not 0 <= n < len(rows):
                break
            k = n
        self.cursor = k
        self.keep_cursor()

    def go(self, path, choose="", recent=False):
        """Go to the folder PATH. A folder that cannot be read leaves the
        picker where it is, with a message."""
        here = self.current()
        if here and here.kind != "header":
            self.places[self.path] = here.name
        try:
            self.open_path(path, choose, recent)
        except OSError as error:
            self.message = f"Cannot read {core.short_path(path, self.home)}: {error.strerror}."
            return
        self.top = 0
        self.layout()
        self.keep_cursor()

    def up(self):
        parent = os.path.dirname(self.path)
        if parent == self.path:
            self.message = "This is the top folder."
            return
        self.go(parent, choose=os.path.basename(self.path))

    def pick(self, kind, path):
        self.result = (kind, path)

    def activate(self):
        row = self.current()
        if row is None or row.kind == "header":
            return True
        if row.kind == "up":
            self.up()
        elif row.kind == "dir":
            self.go(row.path)
        elif row.kind == "recent":
            self.pick("dir" if row.is_dir else "list", row.path)
            return False
        elif row.kind == "list":
            self.pick("list", row.path)
            return False
        else:
            self.pick("file", row.path)
            return False
        return True

    def open_here(self):
        """Tab: open the folder under the cursor, or else this folder."""
        row = self.current()
        if row is not None and row.kind in ("dir", "recent") and row.is_dir:
            self.pick("dir", row.path)
        elif row is not None and row.kind == "recent":
            self.pick("list", row.path)
        else:
            self.pick("dir", self.path)
        return False

    def typed(self, char):
        """Add a character to the filter. A "/" after a path that is a folder
        goes there: ~/work/ or /etc/ or ../x/."""
        query = self.query + char
        if char == "/":
            text = os.path.expanduser(query)
            target = os.path.normpath(text if os.path.isabs(text) else os.path.join(self.path, text))
            if os.path.isdir(target):
                self.go(target)
                return
        self.set_query(query)

    def set_query(self, query):
        self.query = query
        self.build()
        self.cursor = 0
        self.first_row()
        self.top = 0
        self.keep_cursor()

    # Keys --------------------------------------------------------------------

    def handle(self, key):
        """Act on KEY. Returns False to close."""
        self.message = ""
        if self.helping:
            self.helping = False
            return True
        if isinstance(key, tuple):
            return self.mouse(key)
        page = max(1, self.height - 1)
        if key in ("\x03", "\x07"):
            return False
        if key in ("\r", "\n"):
            return self.activate()
        if key in ("down", "\x0e"):
            self.move(1)
        elif key in ("up", "\x10"):
            self.move(-1)
        elif key in ("pgdn", "\x06"):
            self.move(page)
        elif key in ("pgup", "\x02"):
            self.move(-page)
        elif key == "home":
            self.cursor = 0
            self.first_row()
            self.keep_cursor()
        elif key == "end":
            self.move(len(self.lines))
        elif key in ("\t", "\x0f"):
            return self.open_here()
        elif key in ("\x7f", "\b"):
            if self.query:
                self.set_query(self.query[:-1])
            else:
                self.up()
        elif key in ("left", "back"):
            if self.query:
                self.set_query(self.query[:-1])
            else:
                self.up()
        elif key == "right":
            row = self.current()
            if row is not None and row.kind in ("dir", "up") and row.is_dir:
                self.go(row.path)
        elif key == "\x15":
            self.set_query("")
        elif key == "\x12":
            self.go(self.start, recent=True)
        elif key == "esc":
            if self.query:
                self.set_query("")
            else:
                return False
        elif key in ("?", "f1"):
            self.helping = True
        elif isinstance(key, str) and len(key) == 1 and key.isprintable():
            self.typed(key)
        return True

    def mouse(self, key):
        kind, *where = key
        if kind == "wheel":
            self.move(where[0])
        elif kind == "click":
            row, _ = where
            k = self.top + row - 2
            if 1 < row <= self.height + 1 and 0 <= k < len(self.lines) and self.lines[k].kind != "header":
                if k == self.cursor:
                    return self.activate()
                self.cursor = k
        return True

    # The loop ----------------------------------------------------------------

    def event(self, key):
        if key == "resize":
            self.layout()
            return True
        if key == "read":
            self.finish_read()
            return True
        return self.handle(key)

    def run(self):
        previous = signal.signal(signal.SIGWINCH, lambda *_: self.wake(b"r"))
        self.enter()
        try:
            self.layout()
            self.loop()
        finally:
            self.leave()
            if self.reader:
                self.reader.close()
            signal.signal(signal.SIGWINCH, previous)
        return self.result

    entries_first = ()
    found = None


def choose(path, home, recent=()):
    """Run the picker in the terminal. Returns (kind, path): kind is "file",
    "dir", or "list". Returns None when the person closed it."""
    look = mode.look(home)
    mode.apply_ui(look)
    try:
        picker = Opener(path, home, look=look, recent=recent)
    except OSError as error:
        raise core.Fail(f"Cannot read {path}: {error.strerror}.")
    return picker.run()


USAGE = "Usage: hopen --open [FOLDER]"


def main(args, self_path="", home=None):
    """The arguments after --open: [FOLDER]. Choose, then open the choice."""
    import sys
    home = os.environ.get("HOME", "") if home is None else home
    args = list(args)
    if args[:1] in (["-h"], ["--help"]):
        print(USAGE)
        return 0
    if args[:1] == ["--"]:
        args = args[1:]
    if len(args) > 1 or (args and args[0].startswith("-")):
        print(USAGE, file=sys.stderr)
        return 2
    if os.path.isabs(self_path or ""):
        os.environ["HOPEN_SELF"] = self_path
    start = args[0] if args else (os.environ.get("HERDR_ACTIVE_PANE_CWD") or os.environ.get("PWD") or os.getcwd())
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("hopen --open needs a terminal.", file=sys.stderr)
        return 1
    from . import opening
    try:
        picked = choose(start, home, opening.read_recent(home))
        if not picked:
            return 0
        return opening.open_chosen(picked[0], picked[1], home, self_path)
    except core.Fail as fail:
        return fail.code
