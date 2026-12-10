"""hopen --view FOLDER: the files and folders of a folder, with their git
changes. Enter shows a file in the code viewer (viewer.py), and q or
Backspace there comes back to the list at the same place.

The list is built to show at once, also for a large folder:

- It reads only one level of the folder, with os.scandir, which needs no
  stat for each entry. The sizes are read only for the rows on the screen.
- git runs in a background thread. When it is done, the list leaves out the
  entries that .gitignore names, as quick open does, and marks the changed
  files and the folders with changes inside.
- The rows on the screen are built once and kept until something changes.
"""
import os
import signal
import time

from . import cells, core, crumbs, icons, mode, pager, scrollpast, ui

PLACES_KEPT = 200  # The list keeps the place of this many folders while it runs.
CHECK = 1.0  # The list looks for a change of the folder or of git after this many idle seconds.
GIT_TIME = 10  # git stops after this many seconds.
WAIT_GIT = 0.03  # The first frame waits at most this long for git, so that the ignored entries do not show and go.
GLYPHS = {"add": "▎", "chg": "▎", "del": "▁"}
MARK_STYLES = {"add": "mark_add", "chg": "mark_change", "del": "mark_delete"}
UNITS = ("B", "K", "M", "G", "T")
HELP = (("j k", "move down, up"), ("Enter l →", "open the file or folder"), ("h ← Backspace -", "up a folder"),
        ("space b", "page down, up"), ("d u", "half page down, up"), ("g G", "top, end"),
        ("/", "search the names"), ("n N", "next, previous match"), ("Esc", "clear the search"),
        ("i", "show or hide the ignored files"), ("click", "open a file, or go into a folder"), ("click path", "go to a folder of the path"),
        ("e", "edit the file"), ("r", "load again"), ("q", "quit"), ("F1 ?", "this help"))


# The folder -----------------------------------------------------------------

class Entry:
    __slots__ = ("name", "is_dir", "shown", "size")

    def __init__(self, name, is_dir):
        self.name, self.is_dir = name, is_dir
        self.shown = cells.CONTROL.sub("?", name) + ("/" if is_dir else "")
        self.size = None  # Read when the row shows.


def read_folder(path):
    """The entries of the folder PATH, one level, with no .git: the folders
    first, then the files, each in the order of the names with no case."""
    entries = []
    with os.scandir(path) as found:
        for item in found:
            name = item.name
            if name == ".git":
                continue
            try:
                is_dir = item.is_dir()
            except OSError:
                is_dir = False
            entries.append(Entry(name, is_dir))
    entries.sort(key=lambda e: (not e.is_dir, e.name.casefold(), e.name))
    return entries


def human_size(size):
    n, unit = float(size), 0
    while n >= 1024 and unit < len(UNITS) - 1:
        n /= 1024
        unit += 1
    return f"{int(n)}{UNITS[0]}" if unit == 0 else f"{n:.1f}{UNITS[unit]}"


# git ------------------------------------------------------------------------

def parse_status(out, prefix, codes=None):
    """(marks, ignored) of the entries of a folder from the output of git
    status --porcelain=v1 -z --ignored=matching. PREFIX is the path of the
    folder in the repository, with "/" at the end, or "". MARKS is {name:
    "add" | "chg" | "del"}: a folder gets "chg" when a file inside changed.
    IGNORED is the set of the names that .gitignore names. When CODES is a
    dict, it gets {name: two-letter code of git} for each entry that has a
    status of its own, for the git codes of the lazygit look."""
    marks, ignored = {}, set()
    items = out.split("\0")
    i = 0
    while i < len(items):
        item = items[i]
        i += 1
        if len(item) < 4:
            continue
        code, path = item[:2], item[3:]
        if code[0] in "RC":
            i += 1  # A rename has the old path in the next item.
        if prefix:
            if not path.startswith(prefix):
                continue
            path = path[len(prefix):]
        name, sep, rest = path.partition("/")
        if not name:
            continue
        inside = bool(sep and rest)
        if code == "!!":
            if not inside:
                ignored.add(name)
            continue
        if inside:
            kind = "chg"
        elif code == "??" or "A" in code:
            kind = "add"
        elif "D" in code:
            kind = "del"
        else:
            kind = "chg"
        if codes is not None and not inside:
            codes[name] = code
        if marks.get(name) != "chg":
            marks[name] = kind if name not in marks else "chg"
    return marks, ignored


def git_status(path, codes=None):
    """(marks, ignored, git_dir) of the folder PATH, as parse_status returns
    them, or (None, set(), "") outside a repository."""
    import subprocess  # Only in the thread of git, after the folder is read.
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", LC_ALL="C", GIT_TERMINAL_PROMPT="0")

    def git(*args):
        try:
            return subprocess.run(["git", "-C", path, *args], capture_output=True, text=True, errors="replace",
                                  env=env, stdin=subprocess.DEVNULL, timeout=GIT_TIME)
        except (OSError, subprocess.SubprocessError):
            return None

    top = git("rev-parse", "--absolute-git-dir", "--show-prefix")
    if not top or top.returncode != 0:
        return None, set(), ""
    lines = top.stdout.split("\n")
    git_dir, prefix = lines[0].strip(), (lines[1] if len(lines) > 1 else "")
    out = git("status", "--porcelain=v1", "-z", "--ignored=matching", "--untracked-files=normal", "--", ".")
    if not out or out.returncode != 0:
        return {}, set(), git_dir
    marks, ignored = parse_status(out.stdout, prefix, codes)
    return marks, ignored, git_dir


# The list -------------------------------------------------------------------

class FolderView(pager.Pager):
    HELP = HELP  # The keys of the help box (the module constant).
    lazy = False  # The lazygit look: the rows show the two-letter code of git.
    lazy_colors = {}
    WAKE_KEYS = ((b"r", "resize"), (b"g", "git"))

    def __init__(self, path, home, fd_in=0, fd_out=1, look="dark"):
        super().__init__(os.path.join(home or "/tmp", ".cache", "herdspace", "viewer"), fd_in, fd_out)
        self.home, self.look = home, look
        self.past = scrollpast.lines(home)
        self.codes = {style: ui.sgr(color) for style, color in mode.syntax_colors(look).items()}
        self.icons = icons.enabled(home)
        self.icon_codes = icons.codes(look) if self.icons else {}
        self.lazy = mode.STYLE == "lazygit"
        self.lazy_colors = mode.lazy_colors(look) if self.lazy else {}
        self.show_crumbs = crumbs.enabled(home)
        self.show_ignored = False
        self.places = {}  # {folder: (top, chosen name)} while the list runs.
        self.git_busy = self.git_again = False
        self.git_result = None
        self.checked = 0.0
        self.open_folder(os.path.abspath(path))

    def apply_look(self, look):
        """Use the colors of a new look, and draw the rows again."""
        super().apply_look(look)
        mode.apply_ui(look)
        self.codes = {style: ui.sgr(color) for style, color in mode.syntax_colors(look).items()}
        self.icon_codes = icons.codes(look) if self.icons else {}
        self.lazy = mode.STYLE == "lazygit"
        self.lazy_colors = mode.lazy_colors(look) if self.lazy else {}
        if self.crumbs:
            self.crumbs.forget()
        self.rows_cache = {}

    # The folder --------------------------------------------------------------

    def open_folder(self, path, choose=""):
        """Show the folder PATH, with the cursor on the entry CHOOSE, or where
        it was the last time."""
        self.path = path
        self.crumbs = crumbs.for_path(path, self.home, on=self.show_crumbs)
        self.all = read_folder(path)
        self.seen = self.stamp()
        self.marks, self.ignored, self.in_repo, self.git_dir, self.git_seen = {}, set(), False, "", None
        self.git_codes = {}  # {name: two-letter code of git}, for the lazygit look.
        self.git_result = None
        self.filter()
        top, name = self.places.get(path, (0, ""))
        self.top, self.cursor = top, 0
        self.go_name(choose or name)
        self.rows_cache = {}

    def stamp(self):
        try:
            st = os.stat(self.path)
        except OSError:
            return None
        return (st.st_mtime_ns, st.st_ino)

    def filter(self):
        """The entries that show: with no ignored entries, unless i shows them."""
        if self.show_ignored or not self.ignored:
            self.entries = self.all
        else:
            ignored = self.ignored
            self.entries = [e for e in self.all if e.name not in ignored]
        self.rows_cache = {}

    def go_name(self, name):
        """Put the cursor on the entry NAME, if it shows, and keep it on the
        screen."""
        if name:
            for k, entry in enumerate(self.entries):
                if entry.name == name:
                    self.cursor = k
                    break
        self.cursor = max(0, min(self.cursor, len(self.entries) - 1))
        self.keep_cursor()

    def chosen(self):
        return self.entries[self.cursor] if self.entries else None

    def keep_place(self):
        entry = self.chosen()
        self.places[self.path] = (self.top, entry.name if entry else "")
        while len(self.places) > PLACES_KEPT:
            self.places.pop(next(iter(self.places)))

    def total(self):
        return len(self.entries)

    # Drawing -----------------------------------------------------------------

    def layout(self):
        self.rows, self.cols, _ = self.fit(*pager.terminal_size(self.fd_out))
        self.head = 1 if self.crumbs and self.rows >= crumbs.MIN_ROWS else 0
        self.height = max(1, self.rows - 1 - self.head)
        self.top = max(0, min(self.top, self.bottom()))
        self.keep_cursor()
        self.target = None
        self.rows_cache = {}

    def keep_cursor(self):
        if self.cursor < self.top:
            self.top = self.cursor
        elif self.cursor >= self.top + self.height:
            self.top = self.cursor - self.height + 1
        self.top = max(0, min(self.top, self.bottom()))

    def size_of(self, entry):
        if entry.size is None:
            if entry.is_dir:
                entry.size = ""
            else:
                try:
                    entry.size = human_size(os.stat(os.path.join(self.path, entry.name)).st_size)
                except OSError:
                    entry.size = ""
        return entry.size

    def row(self, k):
        """The text of the entry K on the screen: the mark of git, the name,
        and the size of a file."""
        chosen = k == self.cursor
        cached = self.rows_cache.get(k)
        if cached is not None and not chosen:
            return cached
        codes, entry = self.codes, self.entries[k]
        kind = self.marks.get(entry.name)
        gutter = codes[MARK_STYLES[kind]] + GLYPHS[kind] + cells.RESET if kind else " "
        extra = 0
        if self.lazy:
            # The lazygit look: the two-letter code of git, as in the file list of lazygit.
            code = self.git_codes.get(entry.name) or ("!!" if entry.name in self.ignored else "  ")
            gutter = mode.lazy_code(code, self.lazy_colors) + " "
            extra = 2
        size = self.size_of(entry)
        lead, lead_width = "", 0
        if self.icons:
            glyph, family = icons.icon(entry.name, entry.is_dir)
            lead = (ui.sgr(ui.UI_DIM) if entry.name in self.ignored else self.icon_codes[family]) + glyph + \
                cells.RESET + " "
            lead_width = 2
        room = max(1, self.cols - 2 - len(size) - 2 - lead_width - extra)
        name = cells.cut(entry.shown, room)
        if self.query and self.query_folded in entry.name.casefold():
            name = pager.mark(name, [(i, i + len(self.query)) for i in self.found_in(name)])
        if entry.name in self.ignored:
            color = ui.sgr(ui.UI_DIM)
        elif entry.is_dir:
            color = codes["head"] + cells.BOLD
        else:
            color = ""
        gap = " " * max(1, self.cols - 2 - lead_width - extra - cells.width_of(entry.shown[:len(name)]) - len(size) - 1)
        text = lead + color + name + cells.RESET + gap + codes["number"] + size + cells.RESET
        if chosen:
            return gutter + cells.bg(ui.UI_ROW) + text.replace(cells.RESET, cells.RESET + cells.bg(ui.UI_ROW)) + \
                cells.RESET
        found = gutter + text
        self.rows_cache[k] = found
        return found

    def found_in(self, name):
        hay, needle, start, out = name.casefold(), self.query_folded, 0, []
        while needle:
            start = hay.find(needle, start)
            if start < 0:
                break
            out.append(start)
            start += len(needle)
        return out

    def header(self):
        """The header row: the path of the folder."""
        icon = None
        if self.icons:
            glyph, family = icons.folder_icon(os.path.basename(self.path), True)
            icon = (glyph, self.icon_codes[family])
        return "\033[1;1H\033[2K" + self.crumbs.build(self.cols, icon)

    def draw(self):
        out = ["\033[?2026h"]
        total = len(self.entries)
        head = self.head
        if head:
            out.append(self.header())
        for y in range(self.height):
            k = self.top + y
            out.append(f"\033[{y + 1 + head};1H\033[2K")
            if k < total:
                out.append(self.row(k))
            elif k == 0:
                out.append(" " + ui.sgr(ui.UI_DIM) + "An empty folder." + cells.RESET)
        out.append(self.status())
        out.append(self.help_over())
        out.append("\033[?2026l")
        self.write("".join(out))

    def frame_title(self):
        return os.path.basename(self.path.rstrip("/")) or self.path

    def frame_hint(self):
        total = len(self.entries)
        return f"{self.cursor + 1} of {total}" if total else ""

    def status(self):
        total = len(self.entries)
        name = cells.CONTROL.sub("?", os.path.basename(self.path) or self.path)
        left = f" {name}/ "
        middle = f" {self.cursor + 1 if total else 0}/{total} "
        if self.message:
            return self.status_bar(left, middle, self.message)
        hidden = len(self.all) - total
        if self.query:
            info = f"/{self.query}   n N: next"
        elif self.in_repo:
            changed = len(self.marks)
            info = f"{changed} changed" if changed else "No change"
            if hidden:
                info += f"   {hidden} ignored, i: show"
        else:
            info = ""
        keys = "F1: keys   q: quit"
        if cells.width_of(left) + len(middle) + len(keys) + 2 > self.cols:
            middle = ""
        room = self.cols - cells.width_of(left) - len(middle) - len(keys) - 5
        info = cells.cut(info, room) if room > 0 else ""
        right = f"{info}   {keys}" if info else keys
        return self.status_bar(left, middle, right)

    # Moves -------------------------------------------------------------------

    def move(self, step):
        if self.entries:
            self.cursor = max(0, min(self.cursor + step, len(self.entries) - 1))
            self.keep_cursor()

    def up_folder(self):
        parent = os.path.dirname(self.path)
        if parent == self.path:
            self.message = "This is the top folder."
            return
        self.keep_place()
        here = os.path.basename(self.path)
        try:
            self.open_folder(parent, choose=here)
        except OSError as error:
            self.message = f"Cannot read {parent}: {error.strerror}."
            return
        self.layout()
        self.start_git()

    def open_entry(self):
        entry = self.chosen()
        if not entry:
            return
        target = os.path.join(self.path, entry.name)
        self.keep_place()
        if entry.is_dir:
            try:
                self.open_folder(target)
            except OSError as error:
                self.message = f"Cannot read {entry.shown}: {error.strerror}."
                return
            self.layout()
            self.start_git()
            return
        self.view_file(target)

    def view_file(self, target):
        """Show the file TARGET in the code viewer, in this terminal, and come
        back to the list when it quits."""
        from . import viewer
        shown = cells.CONTROL.sub("?", os.path.basename(target))
        try:
            if os.path.getsize(target) > viewer.MAX_BYTES:
                self.message = f"{shown} is too large to show."
                return
            view = viewer.Viewer(target, self.home, self.fd_in, self.fd_out, look=self.look)
        except OSError as error:
            self.message = f"Cannot show {shown}: {error.strerror}."
            return
        view.saved = self.saved
        view.from_list = True
        previous = signal.signal(signal.SIGWINCH, lambda *_: view.wake(b"r"))
        try:
            view.run_inside()
        finally:
            signal.signal(signal.SIGWINCH, previous)
            view.close()
        self.layout()
        self.check(force=True)

    def set_query(self, query):
        self.query = query
        self.query_folded = query.casefold()
        self.rows_cache = {}

    def next_match(self, step):
        if not self.query or not self.entries:
            return
        n = len(self.entries)
        for i in range(1, n + 1):
            k = (self.cursor + step * i) % n
            if self.query_folded in self.entries[k].name.casefold():
                self.cursor = k
                self.keep_cursor()
                return
        self.message = f"No match for /{self.query}"

    # Keys --------------------------------------------------------------------

    def handle(self, key):
        """Act on KEY. Returns False to quit."""
        self.message = ""
        if self.helping:
            self.helping = False
            return True
        if isinstance(key, tuple):
            self.mouse(key)
            return True
        page = max(1, self.height - 2)
        if key in ("q", "Q", "\x03"):
            return False
        if key in ("j", "down", "\x0e"):
            self.move(1)
        elif key in ("k", "up", "\x10"):
            self.move(-1)
        elif key in (" ", "f", "pgdn", "\x06"):
            self.move(page)
        elif key in ("b", "pgup", "\x02"):
            self.move(-page)
        elif key in ("d", "\x04"):
            self.move(page // 2)
        elif key in ("u", "\x15"):
            self.move(-(page // 2))
        elif key in ("g", "home"):
            self.move(-len(self.entries))
        elif key in ("G", "end"):
            self.move(len(self.entries))
        elif key in ("\r", "\n", "l", "right"):
            self.open_entry()
        elif key in ("h", "left", "-", "\x7f", "\x08", "back"):
            self.up_folder()
        elif key == "/":
            query = self.ask("/")
            if query is not None:
                self.set_query(query)
                entry = self.chosen()
                if query and entry and self.query_folded not in entry.name.casefold():
                    self.next_match(1)
        elif key == "n":
            self.next_match(1)
        elif key == "N":
            self.next_match(-1)
        elif key == "esc":
            self.set_query("")
        elif key == "i":
            self.show_ignored = not self.show_ignored
            name = self.chosen().name if self.chosen() else ""
            self.filter()
            self.go_name(name)
            self.message = "The ignored files show." if self.show_ignored else "The ignored files are hidden."
        elif key == "r":
            self.check(force=True)
            self.message = "Loaded again."
        elif key == "e":
            self.edit()
        elif key in ("?", "f1"):
            self.helping = True
        return True

    def mouse(self, key):
        kind, *where = key
        if kind == "wheel":
            self.move(where[0])
        elif kind == "click":
            row, col = where
            if self.head and row == 1:
                self.click_header(col)
                return
            k = self.top + row - 1 - self.head
            if row - self.head <= self.height and k < len(self.entries):
                # One click acts, as in lazygit: it chooses the row and opens it.
                self.cursor = k
                self.open_entry()

    def edit(self):
        """Open the chosen file, or this folder, in the editor, in the place of
        the list."""
        from . import editor
        entry = self.chosen()
        target = os.path.join(self.path, entry.name) if entry and not entry.is_dir else self.path
        words = editor.edit_words(self.home, target)
        self.leave()
        os.chdir(self.path)
        core.exec_program(words)

    # git ---------------------------------------------------------------------

    def start_git(self):
        if self.git_busy:
            self.git_again = True
            return
        import threading
        self.git_busy, self.git_again = True, False
        path = self.path

        def job():
            codes = {}
            try:
                result = git_status(path, codes)
            except Exception:  # The list must keep running.
                result = (None, set(), "")
            self.git_codes = codes
            self.git_result = (path, result)
            self.git_busy = False
            self.wake(b"g")

        threading.Thread(target=job, daemon=True).start()

    def apply_git(self):
        if not self.git_result:
            return
        path, (marks, ignored, git_dir) = self.git_result
        if path != self.path:
            return
        name = self.chosen().name if self.chosen() else ""
        self.in_repo = marks is not None
        self.marks, self.ignored, self.git_dir = marks or {}, ignored, git_dir
        self.git_seen = self.git_stamp()
        self.filter()
        self.go_name(name)

    def git_stamp(self):
        if not self.git_dir:
            return None
        stamp = []
        for name in ("index", "HEAD"):
            try:
                stamp.append(os.stat(os.path.join(self.git_dir, name)).st_mtime_ns)
            except OSError:
                stamp.append(0)
        return tuple(stamp)

    def wait_git(self, seconds):
        """Wait at most SECONDS for git, before the first frame."""
        end = time.monotonic() + seconds
        while self.git_busy:
            left = end - time.monotonic()
            if left <= 0:
                return
            if pager.select.select([self.wake_r], [], [], left)[0]:
                os.read(self.wake_r, 4096)
                break
        self.apply_git()

    # The loop ----------------------------------------------------------------

    def check(self, force=False):
        """Read the folder again when it changed, and git when the folder or
        the index changed. Returns True when the screen needs a new frame."""
        if self.stamp() != self.seen or force:
            entry = self.chosen()
            name = entry.name if entry else ""
            try:
                self.all = read_folder(self.path)
            except OSError:
                return False
            self.seen = self.stamp()
            self.filter()
            self.go_name(name)
            self.start_git()
            return True
        if self.in_repo and not self.git_busy and self.git_stamp() != self.git_seen:
            self.start_git()
        return False

    def idle(self):
        now = time.monotonic()
        if now - self.checked < CHECK:
            return False
        self.checked = now
        return self.check()

    def event(self, key):
        if key == "resize":
            self.layout()
            return True
        if key == "git":
            if self.git_again:
                self.start_git()
            self.apply_git()
            return True
        return self.handle(key)

    def click_header(self, col):
        """A click on a folder part of the header shows that folder."""
        path = self.crumbs.folder_at(col) if self.crumbs else ""
        if not path or path == self.path:
            return
        self.keep_place()
        here = self.path
        try:
            below = os.path.relpath(here, path).split(os.sep)[0]
            self.open_folder(path, choose="" if below.startswith("..") else below)
        except OSError as error:
            self.message = f"Cannot read {os.path.basename(path)}: {error.strerror}."
            self.open_folder(here)
        self.layout()
        self.start_git()

    def run_inside(self):
        """Show the folder in a terminal that the caller set up already."""
        self.start_git()
        self.layout()
        self.wait_git(WAIT_GIT)
        self.loop()

    def run(self):
        previous = signal.signal(signal.SIGWINCH, lambda *_: self.wake(b"r"))
        self.enter()
        try:
            self.run_inside()
        finally:
            self.leave()
            signal.signal(signal.SIGWINCH, previous)
        return 0

    query_folded = ""


def print_folder(path, out=None):
    """Print the entries of the folder with no pager, for a pipe or a file."""
    import sys
    out = out or sys.stdout.write
    for entry in read_folder(path):
        out(entry.shown + "\n")
    return 0


def view(path, home):
    """hopen --view FOLDER."""
    import sys
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return print_folder(path)
    look = mode.look(home)
    mode.apply_ui(look)
    sys.stdout.flush()
    try:
        folder_view = FolderView(path, home, look=look)
    except OSError as error:
        raise core.Fail(f"Cannot read {path}: {error.strerror}.")
    return folder_view.run()
