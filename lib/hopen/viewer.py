"""hopen --view FILE[:LINE]: read a file of code in the terminal, with syntax
colors and the git changes of the file. hopen --view FOLDER lists the folder
(folder.py), and Enter there shows a file here.

The viewer never changes the file. Press e to open it in the editor at the
line. It loads the file again when the file changes, and it reads the git
changes again when the file or the git index changes, so that you can watch a
file while an agent writes it.

It is built to start at once, also for a large file:

- It reads the file, and colors only the lines on the screen (syntax.py).
  The state of a block comment or a long string at the start of each line
  comes from a smaller scan, and the viewer keeps it.
- git runs in a background thread after the first frame. The marks show when
  git is done.
- It imports only the small modules of hopen: not the Markdown renderer, the
  images, or the palette. bin/hopen starts it before the rest of hopen.

When the output is not a terminal, the viewer prints the file, as cat does.
"""
import itertools
import os
import re
import signal
import sys
import time

from . import cells, clipboard, core, crumbs, diffview, finder, mode, pager, previews, scrollpast, syntax, ui

TAB = 4  # The viewer shows a tab as spaces to the next multiple of TAB.
CAP = 5000  # The viewer colors only the first CAP characters of a line.
MAX_BYTES = 256 * 1024 * 1024  # A larger file is refused.
BAT_BYTES = 4 * 1024 * 1024  # bat colors a file with no table of syntax.py only below this size.
PLACES = 200  # The viewer keeps the place of this many files.
MARGIN = 3  # A jump puts its line this many rows below the top.
HSTEP = 8  # h and l move the text this many cells.
CACHE = 8192  # The viewer keeps the colors of at most this many lines.
CHECK = 0.25  # The viewer looks for a change of the file or of git after this many idle seconds.
SETTLE = 0.1  # After a change, it looks again after this long, and loads the file when it did not change again...
LONGEST = 1.0  # ...but never later than this after the first change, so that a long write still shows.
GIT_TIME = 10  # git stops after this many seconds.
MULTI = 0.5  # Clicks at one place within this many seconds make a double or a triple click.
EDGE = 0.05  # While a drag stays past the top or the bottom, the text scrolls one line each this many seconds.
REPLACEMENT = "�"
GLYPHS = {"add": "▎", "chg": "▎", "del": "▁"}
MARK_STYLES = {"add": "mark_add", "chg": "mark_change", "del": "mark_delete"}
CHANGES = {"head": "since the last commit", "unstaged": "not staged yet"}
BAT_THEMES = {"dark": "Dracula", "light": "OneHalfLight", "auto": "ansi"}
FG_RESET = "\033[39m"
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", re.M)
SGR = re.compile(r"\033\[([0-9;]*)m")
HELP = ("j k: line   space b: page   d u: half page   g G: top, end   h l: left, right   ] [: next change   D: diff colors   "
        "c: other changes   / ?: search   n N: next match   : go to a line   Backspace: back   click: line or path folder   "
        "yp yl yy: copy path, path:line, line   v: select lines   drag: copy (Shift: terminal)   p: own pane   "
        "e: edit at the line   r: load again   F1 g?: this help   q: quit")
USAGE = "Usage: hopen --view FILE[:LINE] | FOLDER [--line N] [--search TEXT] [--preview]"


# The file -------------------------------------------------------------------

def read_lines(path):
    """(lines, binary) of the file PATH. The lines have no tabs and no control
    characters: a control character shows as U+FFFD, so that a file cannot
    send its own terminal codes."""
    with open(path, "rb") as f:
        data = f.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise core.Fail(f"{path} is larger than {MAX_BYTES // (1024 * 1024)} MB.")
    binary = b"\0" in data[:8192]
    text = data.decode("utf-8", "replace")
    if "\r" in text:
        text = text.replace("\r\n", "\n")
    if "\t" in text:
        text = text.expandtabs(TAB)
    text = cells.CONTROL.sub(REPLACEMENT, text)
    lines = text.split("\n")
    if len(lines) > 1 and lines[-1] == "":
        lines.pop()
    return lines, binary


def changed_lines(old, new):
    """Which lines differ between the lists OLD and NEW, as text for a
    message: "lines 40-52", "line 7", or "" when they are the same. It
    compares from both ends, so a change in the middle is found with one scan."""
    if old == new:
        return ""
    n = min(len(old), len(new))
    start = 0
    while start < n and old[start] == new[start]:
        start += 1
    end = 0
    while end < n - start and old[-1 - end] == new[-1 - end]:
        end += 1
    last = len(new) - end
    first = start + 1
    if last < first:
        return f"{len(old) - len(new)} lines removed near line {first}" if len(old) > len(new) else ""
    return f"line {first}" if last == first else f"lines {first}-{last}"


def split_target(target):
    """(path, line) of FILE or FILE:LINE. A file whose name ends with ":N"
    keeps its name."""
    if not os.path.exists(target):
        path, sep, line = target.rpartition(":")
        if sep and path and line.isdigit():
            return path, int(line)
    return target, 0


# git ------------------------------------------------------------------------

def parse_diff(out):
    """{line: "add" | "chg" | "del"} from the output of git diff -U0. "del" is
    on the line above the removed lines, or on line 1 for a removal at the
    top."""
    marks = {}
    for m in HUNK.finditer(out):
        old_n = int(m.group(2)) if m.group(2) is not None else 1
        start = int(m.group(3))
        new_n = int(m.group(4)) if m.group(4) is not None else 1
        if new_n == 0:
            marks.setdefault(max(start, 1), "del")
        else:
            kind = "add" if old_n == 0 else "chg"
            for n in range(start, start + new_n):
                marks[n] = kind
    return marks


def git_marks(path, changes="head"):
    """(marks, git_dir) of the file PATH. MARKS is a dict as parse_diff
    returns it, "untracked" for a new file that git does not know, or None
    outside a repository. CHANGES is "head" (the changes since the last
    commit) or "unstaged" (the changes that are not staged yet). GIT_DIR is
    the absolute path of the .git folder, or ""."""
    import subprocess  # Only in the thread of git, after the first frame.
    folder, name = os.path.split(os.path.abspath(path))
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", LC_ALL="C", GIT_TERMINAL_PROMPT="0")

    def git(*args):
        try:
            return subprocess.run(["git", "-C", folder, *args], capture_output=True, text=True, errors="replace",
                                  env=env, stdin=subprocess.DEVNULL, timeout=GIT_TIME)
        except (OSError, subprocess.SubprocessError):
            return None

    top = git("rev-parse", "--absolute-git-dir")
    if not top or top.returncode != 0:
        return None, ""
    git_dir = top.stdout.strip()
    new = git("ls-files", "--others", "--exclude-standard", "-z", "--", name)
    if new and new.returncode == 0 and new.stdout:
        return "untracked", git_dir
    args = ["diff", "--no-color", "--no-ext-diff", "--no-textconv", "-U0"]
    if changes == "head":
        head = git("rev-parse", "--verify", "-q", "HEAD")
        # A repository with no commit yet: the changes since the index.
        args += ["HEAD"] if head and head.returncode == 0 else ["--cached"]
    out = git(*args, "--", name)
    if not out or out.returncode != 0:
        return {}, git_dir
    marks = diffview.Marks(parse_diff(out.stdout))
    marks.hunks = diffview.parse_hunks(out.stdout)
    return marks, git_dir


def git_staged(path):
    """True when the file PATH has staged changes. One more git command, in
    the thread of git, after the first frame."""
    import subprocess
    folder, name = os.path.split(os.path.abspath(path))
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", LC_ALL="C", GIT_TERMINAL_PROMPT="0")
    try:
        done = subprocess.run(["git", "-C", folder, "diff", "--cached", "--quiet", "--no-ext-diff", "--", name],
                              capture_output=True, env=env, stdin=subprocess.DEVNULL, timeout=GIT_TIME)
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 1


def bat_spans(path, theme, lines):
    """The spans of each line, colored by bat, for a file with no table of
    syntax.py. A span holds the SGR code of bat as its style. A line whose
    text does not match LINES gets no colors. None when bat is missing."""
    import shutil
    import subprocess
    exe = shutil.which("bat") or shutil.which("batcat")  # Debian names it batcat.
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "--no-config", "--color=always", "--style=plain", "--paging=never",
                              "--wrap=never", f"--tabs={TAB}", "--theme", theme, "--", path],
                             capture_output=True, stdin=subprocess.DEVNULL, timeout=GIT_TIME)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    found = []
    for n, line in enumerate(out.stdout.decode("utf-8", "replace").split("\n")[:len(lines)]):
        spans, plain, pos, style, start = [], [], 0, "", 0
        for m in SGR.finditer(line):
            text = line[pos:m.start()]
            plain.append(text)
            here = start + len(text)
            if style and here > start:
                spans.append((start, here, style))
            start = here
            params = m.group(1)
            if params in ("", "0"):
                style = ""
            elif params.startswith("0;"):
                style = "\033[" + params[2:] + "m"
            else:
                style += m.group(0)
            pos = m.end()
        text = line[pos:]
        plain.append(text)
        if style and text:
            spans.append((start, start + len(text), style))
        found.append(spans if "".join(plain) == lines[n] else [])
    return found


# The viewer -----------------------------------------------------------------

class Viewer(pager.Pager):
    WAKE_KEYS = ((b"r", "resize"), (b"g", "git"), (b"b", "bat"), (b"o", "open"))

    def __init__(self, path, home, fd_in=0, fd_out=1, line=0, query="", look="dark", preview=False, pipe=None):
        super().__init__(os.path.join(home or "/tmp", ".cache", "herdspace", "viewer"), fd_in, fd_out, pipe)
        self.preview = preview  # The project tree reuses this viewer for its next files (previews.py).
        self.registry = ""  # The registry file of a preview viewer, while it runs.
        self.next_viewer = None  # The viewer that takes the terminal when a new file arrives.
        self.path, self.home = path, home
        self.past = scrollpast.lines(home)
        self.key = os.path.abspath(path)
        self.name = cells.CONTROL.sub("", os.path.basename(path))
        self.look = look
        self.codes = {style: ui.sgr(color) for style, color in mode.tree_colors(look).items()}
        self.crumbs = crumbs.for_path(path, home)  # The header with the path, or None when it is off.
        self.icon = self.file_icon(look)
        self.select_codes = self.selection_codes(look)
        self.staged = self.untracked = self.reloaded = False
        self.changes = self.settings.get("changes") if self.settings.get("changes") in CHANGES else "head"
        self.start_line, self.start_query = line, query
        self.left = 0  # The first cell of the text on the screen: h and l move it.
        self.line = 0  # The chosen line: a jump or a click chooses it, and e opens the editor there.
        self.back, self.forward = [], []
        self.marks, self.starts, self.in_repo = {}, [], False
        self.diff = diffview.setting(home)  # full, colors, or strip (diffview.py).
        self.dels, self.pairs, self.dels_on = {}, {}, False  # The deleted lines before a line, and the old text of a changed one.
        self.intra, self.bgs = {}, None  # The changed characters of the lines seen, and the background colors.
        self.git_dir, self.git_seen = "", None
        self.git_busy = self.git_again = False
        self.git_result = None
        self.bat, self.bat_busy = None, False
        self.checked = 0.0
        self.load()

    # The file ----------------------------------------------------------------

    def load(self):
        st = os.stat(self.path)
        self.lines, self.binary = read_lines(self.path)
        self.seen = (st.st_mtime_ns, st.st_size, st.st_ino)
        lang = syntax.language_of(self.path, self.lines[0] if self.lines else "") if not self.binary else None
        self.lang = lang
        self.lexer = syntax.lexer(lang) if lang else None
        self.sel = None
        self.states = [None]
        self.spans_cache = {}
        self.rows_cache = {}
        self.bat = None
        self.number_width = len(str(len(self.lines)))
        self.finder = finder.Finder(self.lines)
        self.hit = None  # The place of the match that n went to: (line, column) from 0.
        if self.query:
            self.set_query(self.query)
        if self.git_result is not None or self.in_repo:
            self.apply_marks()

    def stamp(self):
        """The time, the size, and the inode of the file: one stat. None when
        the file is gone. A program that writes a new file and renames it over
        this one gives a new inode."""
        try:
            st = os.stat(self.path)
        except OSError:
            return None
        return (st.st_mtime_ns, st.st_size, st.st_ino)

    def changed(self):
        stamp = self.stamp()
        return stamp is not None and stamp != self.seen

    def total(self):
        return len(self.lines)

    def state_at(self, k):
        """The state of the lexer at the start of line K."""
        states, lines, lexer = self.states, self.lines, self.lexer
        while len(states) <= k:
            i = len(states) - 1
            states.append(lexer.state_after(lines[i][:CAP], states[i]))
        return states[k]

    def spans(self, k):
        """The colored spans of line K: (start, end, style)."""
        found = self.spans_cache.get(k)
        if found is not None:
            return found
        if self.bat is not None:
            found = self.bat[k] if k < len(self.bat) else []
        elif self.lexer:
            state = self.state_at(k) if self.lexer.has_state else None
            found = self.lexer.line(self.lines[k][:CAP], state)[0]
        else:
            found = []
        if len(self.spans_cache) >= CACHE:
            self.spans_cache.clear()
        self.spans_cache[k] = found
        return found

    # Drawing -----------------------------------------------------------------

    def layout(self):
        self.rows, self.cols, _ = pager.terminal_size(self.fd_out)
        self.head = 1 if self.crumbs and self.rows >= crumbs.MIN_ROWS else 0
        self.height = max(1, self.rows - 1 - self.head)
        self.text_width = max(1, self.cols - self.number_width - 2)
        self.top = max(0, min(self.top, self.bottom()))
        self.target = None
        self.rows_cache = {}

    def window(self, text):
        """(first, end) characters of TEXT in the cells left to left +
        text_width. A wide character that does not fit is left out."""
        left, width = self.left, self.text_width
        if text.isascii():
            return min(left, len(text)), min(left + width, len(text))
        cell, first, n = 0, None, len(text)
        for i, char in enumerate(text):
            if first is None and cell >= left:
                first, cell = i, 0
            size = cells.char_width(char)
            if first is not None and cell + size > width:
                return first, i
            cell += size
        return (n if first is None else first), n

    def row(self, k):
        """The text of line K on the screen: the mark of git, the number, and
        the colored text in the window."""
        cached = self.rows_cache.get(k)
        if cached is not None:
            return cached
        codes = self.codes
        kind = self.marks.get(k + 1)
        gutter = codes[MARK_STYLES[kind]] + GLYPHS[kind] + cells.RESET if kind else " "
        number_code = (codes["head"] + cells.BOLD) if k + 1 == self.line else codes["number"]
        if self.select and min(self.select, self.line) <= k + 1 <= max(self.select, self.line):
            number_code = codes["head"] + cells.BOLD + "\033[7m"  # The lines that v selected.
        out = [gutter, number_code, f"{k + 1:>{self.number_width}}", cells.RESET, " "]
        text = self.lines[k]
        first, end = self.window(text)
        back = self.line_back(kind)
        body, pos = [], first
        for start, stop, style in self.spans(k):
            if stop <= first:
                continue
            if start >= end:
                break
            start, stop = max(start, first), min(stop, end)
            if start > pos:
                body.append(text[pos:start])
            body.append((codes.get(style) or style) + text[start:stop] + FG_RESET)
            pos = stop
        if pos < end:
            body.append(text[pos:end])
        line = "".join(body)
        if back:
            line = self.paint_back(line, back, k, text, first, end)
        if self.query and self.finder.count:
            spans = [(max(s, first) - first, min(e, end) - first) for s, e in self.finder.on_line(k)
                     if e > first and s < end]
            now = None
            if self.hit and self.hit[0] == k:
                size = len(self.finder.needle)
                now = (max(self.hit[1], first) - first, min(self.hit[1] + size, end) - first)
            line = pager.mark(line, spans, now)
        if self.sel or self.select:
            span = self.sel_span(k, len(text))
            if span and min(span[1], end) > max(span[0], first):
                on, off = self.select_codes
                line = pager.mark(line, [(max(span[0], first) - first, min(span[1], end) - first)], None, on,
                                  back if back and off == "\033[49m" else off)
        out.append(line)
        if end < len(text):
            out.append(cells.RESET + codes["number"] + "›")
        out.append(cells.RESET)
        found = "".join(out)
        if len(self.rows_cache) >= CACHE:
            self.rows_cache.clear()
        self.rows_cache[k] = found
        return found

    def line_back(self, kind):
        """The background code of a line with the mark KIND, or "" when the
        changes show as the strip only."""
        if self.diff == "strip" or not self.bgs or kind not in ("add", "chg"):
            return ""
        return self.bgs["add"]

    def pad_back(self, line, back, text, first, end):
        """LINE (the text from FIRST to END) with the background BACK to the
        right edge of the text. A line that the window cuts needs no padding."""
        if end < len(text):
            return back + line
        used = end - first if text.isascii() else cells.width_of(text[first:end])
        return back + line + " " * max(0, self.text_width - used)

    def paint_back(self, line, back, k, text, first, end):
        """The line K with its background, and the stronger background on the
        characters that changed from the old line that pairs with it."""
        old = self.pairs.get(k) if self.diff != "strip" else None
        if old is not None:
            found = self.intra.get(k)
            if found is None:
                found = self.intra[k] = diffview.change_range(old, text)[1]
            a, b = max(found[0], first), min(found[1], end)
            if b > a:
                line = pager.mark(line, [(a - first, b - first)], None, self.bgs["add_strong"], back)
        return self.pad_back(line, back, text, first, end)

    def del_row(self, at, i):
        """The row of the deleted line I of the block before the line AT: the
        mark - in the gutter, no number, and the old text on a red background,
        with a stronger red on the characters that changed."""
        old, partner = self.dels[at][i]
        codes = self.codes
        out = [codes[MARK_STYLES["del"]] + "-" + cells.RESET, " " * self.number_width, "  "]
        first, end = self.window(old)
        line = old[first:end]
        back = self.bgs["del"] if self.bgs else ""
        if back:
            if partner is not None and partner < len(self.lines):
                found = diffview.change_range(old, self.lines[partner])[0]
                a, b = max(found[0], first), min(found[1], end)
                if b > a:
                    line = pager.mark(line, [(a - first, b - first)], None, self.bgs["del_strong"], back)
            line = self.pad_back(line, back, old, first, end)
        out.append(line)
        if end < len(old):
            out.append(cells.RESET + codes["number"] + "›")
        out.append(cells.RESET)
        return "".join(out)

    def screen_rows(self):
        """The rows of the screen, from the top: ("line", K) for a line of the
        file, and ("del", AT, I) for a deleted line of git. Deleted lines show
        before the line AT, and the ones after the last line show at the end."""
        total, y, k, dels = len(self.lines), 0, self.top, self.dels if self.dels_on else {}
        while y < self.height:
            for i in range(len(dels.get(k, ()))):
                if y >= self.height:
                    return
                yield ("del", k, i)
                y += 1
            if k >= total or y >= self.height:
                return
            yield ("line", k)
            y += 1
            k += 1

    def shown(self):
        """The number of lines of the file that the screen holds from the top."""
        if not self.dels_on:
            return self.height
        return sum(1 for row in self.screen_rows() if row[0] == "line")

    def bottom(self):
        """The largest top. The deleted lines take rows too, so the last line
        sits PAST rows above the bottom, as the pager says, counting them."""
        if not self.dels_on:
            return super().bottom()
        total, dels = len(self.lines), self.dels
        if total + sum(len(block) for block in dels.values()) <= self.height:
            return 0
        budget = self.height - min(self.past, self.height - 1)
        rows, k = len(dels.get(total, ())), total
        while k > 0 and rows + 1 + len(dels.get(k - 1, ())) <= budget:
            k -= 1
            rows += 1 + len(dels.get(k, ()))
        return k

    def file_icon(self, look):
        """(glyph, color code) of the icon in front of the file name in the
        header, or None when the icons are off or there is no header."""
        if not self.crumbs:
            return None
        from . import icons
        if not icons.enabled(self.home):
            return None
        glyph, family = icons.file_icon(self.name)
        return glyph, icons.codes(look)[family]

    def header(self):
        """The header row: the path of the file, and its state at the right
        end. The state comes from the data that the viewer has: the git
        thread, and the check of the file."""
        state = []
        codes = self.codes
        if self.untracked:
            state.append(("new", codes["t_new"]))
        elif self.marks:
            state.append(("changed", codes["t_mod"]))
        if self.staged:
            state.append(("staged", codes["t_add"]))
        if self.reloaded:
            state.append(("reloaded", codes["head"]))
        return "\033[1;1H\033[2K" + self.crumbs.build(self.cols, self.icon, tuple(state))

    def selection_codes(self, look):
        """(on, off): the codes that show selected text, with the selection
        color of the theme. The auto mode has none: it uses reverse video."""
        color = mode.palette(look).get("row")
        return (cells.bg(color), "\033[49m") if color else (pager.MATCH, pager.NO_MATCH)

    def draw(self):
        out = ["\033[?2026h"]
        total = len(self.lines)
        head = self.head
        if head:
            out.append(self.header())
        if self.dels_on:
            for y in range(self.height):
                out.append(f"\033[{y + 1 + head};1H\033[2K")
            for y, item in enumerate(self.screen_rows()):
                out.append(f"\033[{y + 1 + head};1H")
                out.append(self.row(item[1]) if item[0] == "line" else self.del_row(item[1], item[2]))
        else:
            for y in range(self.height):
                k = self.top + y
                out.append(f"\033[{y + 1 + head};1H\033[2K")
                if k < total:
                    out.append(self.row(k))
        out.append(self.status())
        out.append("\033[?2026l")
        self.write("".join(out))

    def status(self):
        total = len(self.lines)
        shown = min(total, self.top + self.shown())
        share = 100 if self.top >= self.bottom() else int(100 * shown / max(1, total))
        here = self.line if self.top < self.line <= self.top + self.shown() else self.top + 1
        left = f" {self.name} "
        middle = f" {here}/{total}  {share}% " + (f" {self.lang} " if self.lang else "")
        if self.message:
            return self.status_bar(left, middle, self.message)
        if self.query:
            sign = "?" if self.way < 0 else "/"
            if not self.finder.count:
                info = f"No match for {sign}{self.query}"
            elif self.hit:
                number = self.finder.number(self.finder.offset(*self.hit))
                info = f"[{number}/{self.finder.count}] {sign}{self.query}   n N: next"
            else:
                info = f"{self.finder.count} found for {sign}{self.query}   n N: next"
        elif self.binary:
            info = "A binary file."
        elif self.in_repo:
            blocks = len(self.starts)
            what = "change" if blocks == 1 else "changes"
            info = (f"{blocks} {what} {CHANGES[self.changes]}   ] [: next   c: other changes" if blocks
                    else f"No change {CHANGES[self.changes]}   c: other changes")
        else:
            info = ""
        # The keys to quit stay at the end: in a narrow pane, the info is cut.
        keys = "F1: keys   q: quit"
        for short in (f" {here}/{total} ", ""):  # In a narrow pane, the middle gets shorter first.
            if cells.width_of(left) + len(middle) + len(keys) + 2 <= self.cols:
                break
            middle = short
        room = self.cols - cells.width_of(left) - len(middle) - len(keys) - 5
        info = cells.cut(info, room) if room > 0 else ""
        right = f"{info}   {keys}" if info else keys
        return self.status_bar(left, middle, right)

    # Copy --------------------------------------------------------------------

    def shown_path(self, relative):
        """The path of the file for a copy: absolute, or relative to the folder
        where the viewer runs (the project, when the tree opened it). A file
        outside that folder keeps its absolute path."""
        path = os.path.abspath(self.path)
        if relative:
            here = os.path.relpath(os.path.realpath(path), os.path.realpath(os.getcwd()))
            if not here.startswith(".."):
                return here
        return path

    def copy(self, text, what):
        """Copy TEXT to the clipboard (clipboard.py), and say WHAT was copied."""
        how = clipboard.copy(text, self.write)
        if how:
            self.message = f"Copied {what}" + ("" if how == "terminal" else f" ({how})")
        else:
            self.message = f"Cannot copy {what}: it is too long for the terminal, and no clipboard command was found."

    def lines_range(self):
        """(first, last) of the selected lines, from 1, or the chosen line."""
        line = self.current()
        a, b = (self.select, self.line) if self.select else (line, line)
        return min(a, b), max(a, b)

    def yank_key(self, key):
        """The key after y: what to copy."""
        first, last = self.lines_range()
        at = str(first) if first == last else f"{first}-{last}"
        if key in ("p", "P"):
            path = self.shown_path(key == "P")
            self.copy(path, f"the path {path}")
        elif key in ("l", "L"):
            ref = f"{self.shown_path(key == 'L')}:{at}"
            self.copy(ref, ref)
        elif key == "y":
            self.copy("\n".join(self.lines[first - 1:last]), f"line {at}" if first == last else f"lines {at}")
            self.select = 0
            self.rows_cache = {}
        elif key != "esc":
            self.message = "Copy: p path, P relative path, l path:line, L relative path:line, y the text of the line"

    def select_key(self, key):
        """A key while v has selected lines: j and k, the page keys, and the
        wheel move the end of the selection. y copies, v and Esc end it."""
        if key in ("v", "esc"):
            self.select = 0
        elif key in ("j", "down", "k", "up", " ", "pgdn", "b", "pgup", "d", "u", "g", "G", "home", "end"):
            page = self.shown()
            step = {"j": 1, "down": 1, "k": -1, "up": -1, " ": page - 2, "pgdn": page - 2,
                    "b": 2 - page, "pgup": 2 - page, "d": page // 2, "u": -(page // 2)}
            if key in ("g", "home"):
                end = 1
            elif key in ("G", "end"):
                end = len(self.lines)
            else:
                end = self.line + step[key]
            self.choose(max(1, min(end, len(self.lines))))
            if self.line <= self.top:
                self.top = self.line - 1
            elif self.line > self.top + self.shown():
                self.top = self.line - self.shown()
            self.top = max(0, min(self.top, self.bottom()))
        elif key == "y":
            self.yank_key("y")
            return
        elif key in ("l", "L"):
            self.yank_key(key)
            self.select = 0
        else:
            return
        self.rows_cache = {}
        if self.select:
            first, last = self.lines_range()
            self.message = f"Selected {last - first + 1} lines.   y: copy the text   l: copy path:lines   Esc: stop"

    # Moves -------------------------------------------------------------------

    def jump(self, line):
        """Go to LINE (from 1), MARGIN rows below the top, choose it, and keep
        the place for Backspace."""
        self.back.append(self.top)
        self.forward = []
        self.choose(line)
        self.top = max(0, min(line - 1 - MARGIN, self.bottom()))

    def choose(self, line):
        old, self.line = self.line, line
        self.rows_cache.pop(old - 1, None)
        self.rows_cache.pop(line - 1, None)

    def current(self):
        """The chosen line when it is on the screen, else the line MARGIN rows
        below the top."""
        if self.line and self.top < self.line <= self.top + self.shown():
            return self.line
        return self.top + 1 + MARGIN

    def next_change(self, step):
        if not self.starts:
            self.message = "No change in this file." if self.in_repo else "Not in a git repository."
            return
        here = self.current()
        if step > 0:
            later = [n for n in self.starts if n > here]
            target = later[0] if later else None
        else:
            earlier = [n for n in self.starts if n < here]
            target = earlier[-1] if earlier else None
        if target is None:
            self.message = "No more changes below." if step > 0 else "No more changes above."
            return
        self.jump(target)

    def anchor(self):
        """Where a search starts: the offset of the match that n went to last,
        when it is still on the screen, else the start of the chosen line (or
        the line MARGIN rows below the top). Also says if a search starts
        after the place (a match there was seen already)."""
        f = self.finder
        if self.hit and self.top <= self.hit[0] < self.top + self.shown():
            return f.offset(*self.hit), True
        return f.offset(min(self.current(), len(self.lines)) - 1), False

    def find_from(self, way, start, seen):
        """The place (line, column) of the next match in the direction WAY
        from the offset START, or None. SEEN means that START is a match that
        was shown: the search goes past it. The search goes round the end of
        the file, and then WRAPPED says so."""
        f = self.finder
        if not f.count:
            return None
        size = max(1, len(f.needle))
        self.wrapped = False
        if way > 0:
            at = f.after(start + (size if seen else 0))
            if at < 0:
                at, self.wrapped = f.after(0), True
        else:
            at = f.before(start)
            if at < 0:
                at, self.wrapped = f.before(len(f.text) + 1), True
        return f.place(at) if at >= 0 else None

    def show_match(self, place, record=True):
        """Go to the match at PLACE: choose its line, scroll to it, and move
        the text sideways when the match is out of the window. RECORD keeps the
        old place for Backspace."""
        line, col = place
        self.hit = place
        if record:
            self.jump(line + 1)
        else:
            self.choose(line + 1)
            self.top = max(0, min(line - MARGIN, self.bottom()))
        size = len(self.finder.needle)
        if col < self.left or col + size > self.left + self.text_width:
            self.left = max(0, col - 8)
        self.rows_cache = {}

    def next_match(self, step, record=True):
        """n (STEP 1) and N (STEP -1): the next match in the direction of the
        last search, or against it."""
        if not self.finder.count:
            return
        start, seen = self.anchor()
        place = self.find_from(step * self.way, start, seen)
        if place:
            self.show_match(place, record)
            if self.wrapped:
                self.message = "Search went round the end of the file."

    def set_query(self, query):
        self.query = query
        self.hit = None
        self.finder.set(query)
        self.rows_cache = {}

    def search(self, way):
        """/ (WAY 1) and ? (WAY -1): ask for the text, and show the first match
        while the person types. Esc puts everything back."""
        origin = (self.top, self.line, self.left, self.query, self.hit, self.way)
        self.way = way
        start, seen = self.anchor()

        def typing(text):
            self.set_query(text)
            self.hit = None
            self.top, self.line, self.left = origin[0], origin[1], origin[2]
            place = self.find_from(way, start, False) if text else None
            if place:
                self.show_match(place, record=False)

        query = self.ask("/" if way > 0 else "?", typing)
        if query == "" and origin[3]:
            query = origin[3]  # An empty answer repeats the last search.
            self.top, self.line, self.left = origin[0], origin[1], origin[2]
            self.set_query(query)
            self.hit = origin[4]
            self.next_match(1)
            return
        if query is None or query == "":
            self.top, self.line, self.left = origin[0], origin[1], origin[2]
            self.set_query(origin[3])
            self.hit, self.way = origin[4], origin[5]
            return
        if self.hit:
            self.back.append(origin[0])
            self.forward = []
        else:
            self.top, self.line, self.left = origin[0], origin[1], origin[2]

    def go_to_line(self, answer):
        """The answer of : or Ctrl+G: a line number, $ for the last line, or
        +N and -N from the chosen line."""
        answer = (answer or "").strip()
        if not answer:
            return
        here = self.current()
        try:
            if answer == "$":
                line = len(self.lines)
            elif answer[0] in "+-" and answer[1:].isdigit():
                line = here + int(answer)
            elif answer.isdigit():
                line = int(answer)
            else:
                raise ValueError(answer)
        except ValueError:
            self.message = f"Not a line number: {answer}"
            return
        self.jump(max(1, min(line, len(self.lines))))

    def move_left(self, cells_count):
        widest = max((len(self.lines[k]) for k in range(self.top, min(self.top + self.shown(), len(self.lines)))),
                     default=0)
        new = max(0, min(self.left + cells_count, max(0, widest - self.text_width + HSTEP)))
        if new != self.left:
            self.left = new
            self.rows_cache = {}

    def go_history(self, way):
        """Go back or forward to an earlier place. Back with no earlier place
        returns False, so that a file of the folder list goes back to the list."""
        source, other = (self.back, self.forward) if way == "back" else (self.forward, self.back)
        if not source and way == "back" and self.from_list:
            return False
        if not source:
            self.message = "No place to go back to." if way == "back" else "No place to go forward to."
            return
        other.append(self.top)
        self.top = max(0, min(source.pop(), self.bottom()))

    # Keys --------------------------------------------------------------------

    def handle(self, key):
        """Act on KEY. Returns False to quit."""
        self.message = ""
        self.reloaded = False
        if not (isinstance(key, tuple) and key[0] in ("wheel", "hwheel")):
            self.target = None  # A key stops a wheel scroll where it is.
        if isinstance(key, tuple):
            self.mouse(key)
            return True
        if key in ("q", "Q", "\x03"):
            return False
        if self.yank:
            self.yank = False
            self.yank_key(key)
            return True
        if self.select:
            self.select_key(key)
            return True
        if key == "y":
            self.yank = True
            self.message = "Copy: p path   P relative path   l path:line   L relative path:line   y the text of the line"
            return True
        if key == "v":
            self.choose(self.current())
            self.select = self.line
            self.message = "Select lines with j and k. y copies the text, Esc stops."
            self.rows_cache = {}
            return True
        undo, self.g_undo = self.g_undo, None
        if key == "?" and undo:
            # g? is the help key of file plugins in Neovim: g has moved to the
            # top already, so put the place back.
            self.top = undo[0]
            del self.back[undo[1]:]
            self.message = HELP
            return True
        if key == "g":
            self.g_undo = (self.top, len(self.back))
        if key in ("g", "home", "G", "end"):
            self.back.append(self.top)
            self.forward = []
            self.move_key(key)
        elif self.move_key(key):
            pass
        elif key in ("h", "left"):
            self.move_left(-HSTEP)
        elif key in ("l", "right"):
            self.move_left(HSTEP)
        elif key == "0":
            self.move_left(-self.left)
        elif key == "]":
            self.next_change(1)
        elif key == "[":
            self.next_change(-1)
        elif key == "c":
            self.changes = "unstaged" if self.changes == "head" else "head"
            self.settings["changes"] = self.changes
            self.save_settings()
            self.message = f"The marks show the changes {CHANGES[self.changes]}."
            self.start_git()
        elif key == "D":
            self.diff = diffview.after(self.diff)
            try:
                diffview.save(self.home, self.diff)
            except OSError:
                pass
            self.message = f"Git changes: {self.diff} ({diffview.LABELS[self.diff]})."
            self.apply_diff_mode()
        elif key in (":", "\x07"):
            self.go_to_line(self.ask("Go to line: "))
        elif key == "/":
            self.search(1)
        elif key == "?":
            self.search(-1)
        elif key == "n":
            self.next_match(1)
        elif key == "N":
            self.next_match(-1)
        elif key == "esc":
            self.set_sel(None)
            self.set_query("")
        elif key in ("back", "\x7f", "\x08"):
            if self.go_history("back") is False:
                return False
        elif key == "forward":
            self.go_history("forward")
        elif key == "r":
            self.reload()
            self.message = "Loaded again."
        elif key == "e":
            self.edit()
        elif key == "p":
            self.pin()
        elif key == "f1":
            self.message = HELP
        return True

    def mouse(self, key):
        kind, *where = key
        if kind == "wheel":
            self.glide(where[0])
        elif kind == "hwheel":
            self.move_left(where[0] * 2)
        elif kind == "click":
            self.press(*where)
        elif kind == "drag":
            self.drag(*where)
        elif kind == "release":
            self.release()

    # The mouse selection ------------------------------------------------------

    def char_at(self, k, col):
        """The index of the character of line K under the screen column COL.
        A column left of the text gives the first character on the screen, and
        a column past the end of the line gives the length of the line."""
        text = self.lines[k]
        first, _ = self.window(text)
        cell = col - (self.number_width + 3)
        if cell <= 0:
            return first
        if text.isascii():
            return min(first + cell, len(text))
        pos, used = first, 0
        while pos < len(text):
            size = cells.char_width(text[pos])
            if used + size > cell:
                break
            used += size
            pos += 1
        return pos

    def set_sel(self, sel):
        """Change the selection of the mouse, and forget the rows that show
        the old or the new one."""
        old, self.sel = self.sel, sel
        if old and sel:
            lines = [old[1][0], sel[1][0], sel[0][0]]
        else:
            lines = [point[0] for point in (old or sel or ())]
        if not lines:
            return
        low, high = min(lines), max(lines)
        if high - low < len(self.rows_cache):
            for k in range(low, high + 1):
                self.rows_cache.pop(k, None)
        else:
            for k in [k for k in self.rows_cache if low <= k <= high]:
                del self.rows_cache[k]

    def sel_range(self):
        """(first, last) of the mouse selection, each (line, character) from
        0, the last character included, or None."""
        if not self.sel:
            return None
        a, b = self.sel
        return (a, b) if a <= b else (b, a)

    def sel_span(self, k, size):
        """The (start, end) characters of line K, which has SIZE characters,
        that a selection shows: the lines of v, or the text of the mouse."""
        if self.select and min(self.select, self.line) <= k + 1 <= max(self.select, self.line):
            return (0, size) if size else None
        found = self.sel_range()
        if not found or not found[0][0] <= k <= found[1][0]:
            return None
        start = found[0][1] if k == found[0][0] else 0
        end = min(size, found[1][1] + 1) if k == found[1][0] else size
        return (start, end) if end > start else None

    def sel_text(self):
        """(text, what) of the mouse selection: the text of the file, with no
        line numbers or marks, and a short name for the message."""
        (l1, c1), (l2, c2) = self.sel_range()
        lines = self.lines
        if l1 == l2:
            text = lines[l1][c1:c2 + 1]
        else:
            text = "\n".join([lines[l1][c1:]] + lines[l1 + 1:l2] + [lines[l2][:c2 + 1]])
        count = l2 - l1 + 1
        if count > 1:
            return text, f"{count} lines"
        return text, "1 character" if len(text) == 1 else f"{len(text)} characters"

    def on_deleted(self, row):
        """True when the screen row ROW shows a deleted line of git."""
        y = row - 1 - self.head
        if not self.dels_on or not 0 <= y < self.height:
            return False
        item = next(itertools.islice(self.screen_rows(), y, None), None)
        return item is not None and item[0] == "del"

    def point(self, row, col, clamp):
        """(line, character, edge) at the screen position: EDGE is -1 above
        the text, 1 below it, and 0 inside. With CLAMP, a position past the
        text gives the nearest line. Without CLAMP, a position outside gives
        None."""
        y = row - 1 - self.head
        edge = -1 if y < 0 else 1 if y >= self.height else 0
        if edge and not clamp:
            return None
        shown = min(self.top + self.shown(), len(self.lines)) - 1
        if not self.dels_on:
            k = self.top if edge < 0 else shown if edge > 0 else self.top + y
        elif edge:
            k = self.top if edge < 0 else shown
        else:
            item = next(itertools.islice(self.screen_rows(), y, None), None)
            if item is not None and item[0] == "del":
                # A deleted line is no text of the file: the point is the end of the line above.
                k = min(item[1], len(self.lines)) - 1
                return (k, len(self.lines[k]), 0) if k >= 0 else (0, 0, 0)
            k = item[1] if item else shown + 1
        if k > shown:
            return (shown, len(self.lines[shown]), 1) if clamp else None
        return k, self.char_at(k, col), edge

    def press(self, row, col):
        """The left button went down. A click in the header opens a folder, a
        click in the text chooses a line and starts a drag. A second click at
        the same place selects a word, and a third one a line."""
        if self.head and row == 1:
            self.click_header(col)
            return
        found = None if self.on_deleted(row) else self.point(row, col, False)
        self.set_sel(None)
        self.dragging = False
        if not found:
            return
        k, ci, _ = found
        self.choose(k + 1)
        if self.select:
            self.rows_cache = {}
        self.message = f"Line {k + 1}.   e: edit at this line"
        self.dragging, self.press_at = True, (k, ci)
        when, last, count = time.monotonic(), self.last_click, 1
        if last and last[1:3] == (k, ci) and when - last[0] < MULTI:
            count = last[3] % 3 + 1
        self.last_click = (when, k, ci, count)
        text = self.lines[k]
        if count == 2 and text:
            low = min(ci, len(text) - 1)
            high = low
            same = self.word_class(text[low])
            while low > 0 and self.word_class(text[low - 1]) == same:
                low -= 1
            while high + 1 < len(text) and self.word_class(text[high + 1]) == same:
                high += 1
            self.set_sel(((k, low), (k, high)))
        elif count == 3 and text:
            self.set_sel(((k, 0), (k, len(text) - 1)))

    @staticmethod
    def word_class(char):
        """0 for a space, 1 for a letter, a digit, or _, 2 for another sign."""
        return 0 if char.isspace() else 1 if char.isalnum() or char == "_" else 2

    def drag(self, row, col):
        """The pointer moved with the left button down: the selection goes from
        the place of the click to here. Past the top or the bottom, the text
        scrolls."""
        if not self.dragging:
            return
        k, ci, edge = self.point(row, col, True)
        self.edge = edge
        if edge:
            self.scroll(edge)
            k, ci, _ = self.point(row, col, True)
        if self.sel is None and (k, ci) == self.press_at:
            return
        self.set_sel((self.press_at, (k, ci)))

    def release(self):
        """The left button went up: the drag is over, and the selected text goes
        to the clipboard."""
        was = self.dragging
        self.dragging, self.edge = False, 0
        if was and self.sel:
            text, what = self.sel_text()
            self.copy(text, what)

    # git and bat -------------------------------------------------------------

    def start_git(self):
        if self.git_busy:
            self.git_again = True
            return
        import threading
        self.git_busy, self.git_again = True, False
        changes = self.changes

        def job():
            try:
                result = git_marks(self.path, changes)
                self.staged_result = result[0] is not None and git_staged(self.path)
                self.git_result = result
            except Exception:  # The viewer must keep running.
                self.staged_result = False
                self.git_result = (None, "")
            self.git_busy = False
            self.wake(b"g")

        threading.Thread(target=job, daemon=True).start()

    def apply_marks(self):
        marks, git_dir = self.git_result if self.git_result else (None, "")
        self.in_repo = marks is not None
        self.git_dir = git_dir
        self.untracked = marks == "untracked"
        self.staged = bool(getattr(self, "staged_result", False))
        if marks == "untracked":
            marks = {n: "add" for n in range(1, len(self.lines) + 1)}
        self.marks = marks or {}
        self.build_dels(getattr(marks, "hunks", ()))
        self.starts = [n for n in sorted(self.marks) if self.marks.get(n - 1) != self.marks[n]]
        self.git_seen = self.git_stamp()
        self.rows_cache = {}

    def build_dels(self, hunks):
        """Find the deleted lines of the hunks, and where they show: a removal
        shows before the line that follows it, and the old lines of a changed
        hunk show before the new ones, as VS Code does. Also the old text that
        pairs with each changed line, for the changed characters."""
        dels, pairs = {}, {}

        def clean(text):
            return cells.CONTROL.sub(REPLACEMENT, text.expandtabs(TAB) if "\t" in text else text)

        for _, start, new_n, minus in hunks:
            if not minus:
                continue
            at = start if new_n == 0 else start - 1  # The index of the line that the block shows before.
            block = dels.setdefault(at, [])
            for i, text in enumerate(minus):
                partner = at + i if i < new_n else None
                block.append((clean(text), partner))
                if partner is not None:
                    pairs[partner] = block[-1][0]
        self.dels, self.pairs, self.intra = dels, pairs, {}
        self.dels_on = self.diff == "full" and bool(dels)
        if self.diff != "strip" and self.bgs is None:
            self.bgs = self.diff_codes(self.look)
        self.top = max(0, min(self.top, self.bottom()))

    def apply_diff_mode(self):
        """Show the changes in the mode self.diff: draw all rows again."""
        self.bgs = self.diff_codes(self.look) if self.diff != "strip" else None
        self.dels_on = self.diff == "full" and bool(self.dels)
        self.top = max(0, min(self.top, self.bottom()))
        self.target = None
        self.rows_cache = {}

    def diff_codes(self, look):
        """The background codes of the changes in LOOK: add, add_strong, del,
        del_strong."""
        p = mode.palette(look)
        found = diffview.colors(p, diffview.text_colors(p, mode.syntax_colors(look)))
        return {name: cells.bg(color) for name, color in found.items()}

    def git_stamp(self):
        """The times of the index and HEAD of git: a commit or git add changes
        them."""
        if not self.git_dir:
            return None
        stamp = []
        for name in ("index", "HEAD"):
            try:
                stamp.append(os.stat(os.path.join(self.git_dir, name)).st_mtime_ns)
            except OSError:
                stamp.append(0)
        return tuple(stamp)

    def apply_look(self, look):
        """Use the colors of a new look: the syntax colors, the status line, and
        the lines that were drawn with the old colors."""
        before = mode.kind(self.look)
        super().apply_look(look)
        mode.apply_ui(look)
        self.codes = {style: ui.sgr(color) for style, color in mode.tree_colors(look).items()}
        self.icon = self.file_icon(look)
        self.select_codes = self.selection_codes(look)
        self.bgs = self.diff_codes(look) if self.diff != "strip" and self.marks else None
        if self.crumbs:
            self.crumbs.forget()
        self.rows_cache = {}
        if self.bat is not None and mode.kind(look) != before:
            self.bat = None  # The colors of bat belong to the light or dark kind.
            self.spans_cache = {}
            self.start_bat()

    def start_bat(self):
        if self.lexer or self.binary or self.bat_busy or self.seen[1] > BAT_BYTES or not self.lines:
            return
        import threading
        self.bat_busy = True
        path, theme, lines = self.path, BAT_THEMES.get(mode.kind(self.look), "Dracula"), self.lines

        def job():
            try:
                self.bat_result = (lines, bat_spans(path, theme, lines))
            except Exception:  # The viewer must keep running.
                self.bat_result = (lines, None)
            self.bat_busy = False
            self.wake(b"b")

        threading.Thread(target=job, daemon=True).start()

    # The loop ----------------------------------------------------------------

    def reload(self):
        """Load the file again, keep the place and the chosen line when the
        file still has them, and run git and bat again. Returns the lines that
        changed, as changed_lines says."""
        before = self.lines
        self.load()
        self.layout()
        self.line = min(self.line, len(self.lines))
        self.start_git()
        self.start_bat()
        return changed_lines(before, self.lines)

    def idle_timeout(self):
        if self.dragging and self.edge:
            return EDGE
        return SETTLE if self.settling else CHECK

    def idle(self):
        """Look for a change of the file, one stat each CHECK seconds. After a
        change, wait until the file stays the same for SETTLE seconds (or
        LONGEST seconds pass), so that an agent that writes in many steps
        causes one load. The scroll place and the chosen line stay, the
        message says which lines changed, and git gives the marks again."""
        if self.dragging and self.edge:
            # The pointer rests past the top or the bottom: the text goes on scrolling.
            before = self.top
            self.scroll(self.edge)
            if self.top != before and self.sel:
                shown = min(self.top + self.shown(), len(self.lines)) - 1
                k = self.top if self.edge < 0 else shown
                self.set_sel((self.sel[0], (k, len(self.lines[k]) if self.edge > 0 else 0)))
            return self.top != before
        now = time.monotonic()
        if not self.settling and now - self.checked < CHECK:
            return False
        self.checked = now
        stamp = self.stamp()
        if stamp is None:
            if not self.gone:
                self.gone, self.message = True, "The file was deleted. This is its last text."
                return True
            return False
        self.gone = False
        if stamp != self.seen:
            first = self.settling or now
            if stamp != self.settling_stamp and now - first < LONGEST:
                self.settling, self.settling_stamp = first, stamp
                return False
            self.settling = 0.0
            self.settling_stamp = None
            span = self.reload()
            self.message = f"Changed on disk: {span}" if span else ""
            self.reloaded = bool(span)
            return True
        self.settling = 0.0
        self.settling_stamp = None
        if self.in_repo and not self.git_busy and self.git_stamp() != self.git_seen:
            self.start_git()
        return False

    def event(self, key):
        if key == "resize":
            self.layout()
            return True
        if key == "open":
            self.open_next()
            return self.next_viewer is None
        if key == "git":
            if self.git_again:
                self.start_git()
            self.apply_marks()
            return True
        if key == "bat":
            lines, spans = getattr(self, "bat_result", (None, None))
            if spans is not None and lines is self.lines:
                self.bat = spans
                self.spans_cache, self.rows_cache = {}, {}
            return True
        if not self.handle(key):
            self.keep_place()
            return False
        return True

    def go_start(self):
        """Go to the start line, the first match of the start query, or the
        place where the person stopped last time."""
        if self.start_query:
            self.set_query(self.start_query)
        if self.start_line:
            line = max(1, min(self.start_line, len(self.lines)))
            self.choose(line)
            self.top = max(0, min(line - 1 - MARGIN, self.bottom()))
            return
        if self.finder.count:
            self.next_match(1)
            self.back = []
            return
        place = self.settings.get("places", {}).get(self.key)
        if isinstance(place, int):
            self.top = max(0, min(place, self.bottom()))

    def keep_place(self):
        self.keep(self.key, self.top, PLACES)

    def edit(self):
        """Open the file in the editor at the chosen line, in the place of the
        viewer."""
        from . import editor
        line = self.current() if self.line else self.top + 1
        words = editor.edit_words(self.home, self.path, line)
        self.keep_place()
        self.leave()
        core.exec_program(words)

    def run(self):
        current = [self]  # A preview viewer hands the terminal to a new viewer for each file.
        previous = signal.signal(signal.SIGWINCH, lambda *_: current[0].wake(b"r"))
        before = None
        if self.preview:
            before = signal.signal(signal.SIGUSR1, lambda *_: current[0].wake(b"o"))
            self.register()
        self.enter()
        try:
            while True:
                current[0].run_inside()
                if current[0].next_viewer is None:
                    break
                current[0] = current[0].next_viewer
        finally:
            self.leave()
            if self.registry:
                previews.unregister(self.registry)
            if before is not None:
                signal.signal(signal.SIGUSR1, before)
            signal.signal(signal.SIGWINCH, previous)
        return 0

    def register(self):
        """Tell the project tree of this tab that it can reuse this viewer.
        Only inside Herdr: the registry file names the tab."""
        env = os.environ
        if env.get("HERDR_SOCKET_PATH") and env.get("HERDR_TAB_ID"):
            self.registry = previews.register(self.home, env["HERDR_SOCKET_PATH"], env["HERDR_TAB_ID"],
                                              env.get("HERDR_PANE_ID", ""))

    def pin(self):
        """Keep this file in its own pane: the tree opens its next file in a
        new viewer."""
        if not self.registry:
            self.message = "This viewer is already its own pane." if not self.preview else "Not in Herdr."
            return
        previews.unregister(self.registry)
        self.registry, self.preview = "", False
        self.message = "Kept: the tree opens the next file in a new pane."

    def open_next(self):
        """The tree sent a file (the mailbox of previews.py): make the viewer
        for it, which takes the terminal. A file that cannot be shown leaves
        a message here."""
        path = previews.take(self.home)
        if not path or not os.path.isfile(path):
            return
        self.keep_place()
        try:
            new = Viewer(path, self.home, self.fd_in, self.fd_out, look=self.look, preview=True, pipe=(self.wake_r, self.wake_w))
        except (OSError, core.Fail) as error:
            self.message = f"Cannot show {os.path.basename(path)}: {getattr(error, 'strerror', None) or error}"
            return
        new.registry = self.registry
        if hasattr(self, "saved"):
            new.saved = self.saved
        self.next_viewer = new

    def run_inside(self):
        """Show the file in a terminal that the caller already set up: run,
        or the folder list (folder.py)."""
        self.layout()
        self.go_start()
        self.draw()
        # git and bat start after the first frame, so the frame never waits.
        self.start_git()
        self.start_bat()
        self.loop()

    g_undo = None  # The place before g, so that g? can put it back.
    way = 1  # The direction of the last search: 1 for /, -1 for ?.
    wrapped = False
    settling = 0.0  # When a change was first seen, while the viewer waits for the file to stay the same.
    settling_stamp = None
    gone = False
    yank = False  # y was pressed: the next key says what to copy.
    select = 0  # The line where v started a selection, or 0.
    sel = None  # The selection of the mouse: ((line, character), (line, character)), from 0, or None.
    press_at = (0, 0)  # The place of the last press of the left button.
    dragging = False  # The left button is down, and the pointer selects.
    edge = 0  # While a drag stays above (-1) or below (1) the text, the text scrolls.
    last_click = None  # (time, line, character, count) of the last press, for the double and the triple click.
    from_list = False  # True when the folder list shows the file: Backspace at the first place goes back to it.


def print_file(path, out=None):
    """Print the file with no pager, for a pipe or a file."""
    out = out or sys.stdout.write
    lines, _ = read_lines(path)
    for line in lines:
        out(line + "\n")
    return 0


def view(path, home, line=0, query="", preview=False):
    """hopen --view PATH. LINE (from 1) is the line to show and choose. QUERY
    marks its matches, as / does."""
    path, at = split_target(path)
    line = line or at
    if os.path.isdir(path):
        from . import folder
        return folder.view(path, home)
    if not os.path.isfile(path):
        raise core.Fail(f"No file {path}.")
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return print_file(path)
    look = mode.look(home)
    mode.apply_ui(look)
    sys.stdout.flush()
    return Viewer(path, home, line=line, query=query, look=look, preview=preview).run()


def main(args, home=None):
    """The arguments after --view: FILE[:LINE] [--line N] [--search TEXT]."""
    home = os.environ.get("HOME", "") if home is None else home
    path, line, query, preview = "", 0, "", False
    args = list(args)
    while args:
        arg = args.pop(0)
        if arg == "--preview":
            preview = True
        elif arg in ("--line", "--search"):
            if not args:
                print(USAGE, file=sys.stderr)
                return 2
            value = args.pop(0)
            if arg == "--line":
                if not value.isdigit():
                    print(USAGE, file=sys.stderr)
                    return 2
                line = int(value)
            else:
                query = value
        elif arg in ("-h", "--help"):
            print(USAGE)
            return 0
        elif arg == "--" and args and not path:
            path = args.pop(0)
        elif arg.startswith("-") or path:
            print(USAGE, file=sys.stderr)
            return 2
        else:
            path = arg
    if not path:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        return view(path, home, line, query, preview)
    except core.Fail as fail:
        return fail.code
