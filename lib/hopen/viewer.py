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
import bisect
import itertools
import os
import re
import signal
import sys
import time

from . import blame, cells, core, crumbs, diffview, finder, mode, outline, pager, previews, reveal, scrollpast, syntax, ui
from .gitmarks import GIT_TIME, GLYPHS, HUNK, MARK_STYLES, git_marks, git_staged, parse_diff  # noqa: F401  (viewer.X)
from .interact import EDGE, MULTI, Interact  # noqa: F401  (MULTI: used as viewer.MULTI)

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
REPLACEMENT = "�"
CHANGES = {"head": "since the last commit", "unstaged": "not staged yet"}
BAT_THEMES = {"dark": "Dracula", "light": "OneHalfLight", "auto": "ansi"}
FG_RESET = "\033[39m"
BADGE_RESET = "\033[22;39;49m"  # After a marker of a comment, which has a background.
SGR = re.compile(r"\033\[([0-9;]*)m")
HELP = (("j k", "line down, up"), ("space b", "page down, up"), ("d u", "half page down, up"),
        ("g G", "top, end"), ("h l 0", "left, right, start of the line"), ("] [", "next, previous change"),
        ("D", "diff colors"), ("c", "changes: since commit, or not staged"),
        ("/ ?", "search forward, back"), ("n N", "next, previous match"), (":", "go to a line"),
        ("gs", "go to a symbol"), ("go", "outline pane (Tab: focus)"),
        ("]] [[", "next, previous symbol"), ("za zc zo", "toggle, close, open the fold"),
        ("zM zR", "close, open all folds"),
        ("yp yP", "copy the path: absolute, relative"), ("yl yL", "copy path:line: absolute, relative"),
        ("yy", "copy the text of the line"), ("v", "select lines, y: copy"),
        ("drag", "copy (Shift: terminal)"), ("click", "a line, or a folder of the path"),
        ("Esc", "clear the search and the selection"), ("Backspace", "back (Alt+Left too)"), ("Alt+Right", "forward"),
        ("p", "keep in its own pane"), ("e", "edit at the line"), ("r", "load again"),
        ("gb gB", "blame after the line; the commit"),
        ("palette", "syntax style, background"), ("q", "quit"), ("F1 g?", "this help"))
MARKDOWN = (".md", ".markdown", ".mdx")
MARKDOWN_HELP = (("m", "the rendered Markdown"),)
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

class Viewer(Interact, outline.Navigate, pager.Pager):
    WAKE_KEYS = ((b"r", "resize"), (b"g", "git"), (b"b", "bat"), (b"o", "open"), (b"s", "symbols"), (b"l", "blame"))
    reports_focus = True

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
        self.restyle(look)
        self.crumbs = crumbs.for_path(path, home)  # The header with the path, or None when it is off.
        self.icon = self.file_icon(look)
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
        self.scan, self.scan_busy, self.scan_result, self.entries, self.scan_due = None, False, None, None, False
        self.closed = set()  # The first lines of the closed folds.
        self.hid, self.hid_starts, self.vis = [], [], None  # The hidden line ranges, and the lines that show.
        self.outline_on = bool(self.settings.get("outline"))
        self.outline_focus, self.outline_sel, self.outline_first, self.side = False, -1, 0, 0
        self.zpending, self.bracket, self.helping = False, None, False
        self.blame_on = bool(self.settings.get("blame"))  # gb: the blame of the chosen line, after its text.
        self.blame, self.blame_why = None, ""  # The commits of the lines (blame.py), or why there are none.
        self.blame_busy = self.blame_again = False
        self.blame_result = None
        self.blame_shown = 0  # The line that shows its blame.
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
        self.refold()
        self.scan_due = bool(self.lang and not self.binary and self.lines)  # The scan starts at the first idle moment.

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
            found = self.lexer.line(self.lines[k][:CAP], state, self.rich)[0]
        else:
            found = []
        if len(self.spans_cache) >= CACHE:
            self.spans_cache.clear()
        self.spans_cache[k] = found
        return found

    # Drawing -----------------------------------------------------------------

    def layout(self):
        self.rows, self.cols, _ = self.fit(*pager.terminal_size(self.fd_out))
        self.head = 1 if self.crumbs and self.rows >= crumbs.MIN_ROWS else 0
        self.height = max(1, self.rows - 1 - self.head)
        self.side = self.pane_width()
        self.text_width = max(1, self.cols - self.number_width - 2 - (self.side + 1 if self.side else 0))
        self.top = max(0, min(self.top, self.bottom()))
        self.target = None
        self.rows_cache = {}

    def restyle(self, look):
        """The codes of the colors of LOOK, in the style of the viewer: the
        syntax colors, the selection, and, in the Neovim style, the groups of
        its color scheme (self.scheme) and the finer kinds of the tokenizer."""
        palette = mode.palette(look)
        self.scheme = scheme = palette.get("ui")
        self.rich = mode.STYLE == "neovim"
        codes = mode.style_codes(look)
        self.select_codes = self.selection_codes(look)
        self.search_codes = (pager.MATCH, pager.NO_MATCH, pager.NOW, pager.NO_NOW)
        if scheme:
            self.search_codes = (cells.bg(scheme["search"]) + ui.sgr(scheme["search_fg"]), FG_RESET + "\033[49m",
                                 cells.bg(scheme["incsearch"]) + ui.sgr(scheme["incsearch_fg"]) + cells.BOLD,
                                 FG_RESET + "\033[22;49m")
        self.codes = codes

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
        scheme = self.scheme
        kind = self.marks.get(k + 1)
        gutter = codes[MARK_STYLES[kind]] + GLYPHS[kind] + cells.RESET if kind else " "
        current = k + 1 == self.line
        number_code = ((codes.get("curnr") or codes["head"]) + cells.BOLD) if current else codes["number"]
        if self.select and min(self.select, self.line) <= k + 1 <= max(self.select, self.line):
            number_code = codes["head"] + cells.BOLD + "\033[7m"  # The lines that v selected.
        text = self.lines[k]
        first, end = self.window(text)
        back = self.line_back(kind)
        folded = False
        number_back = ""
        if scheme:
            # CursorLine under the chosen line, Folded under a closed fold.
            # The changes of git keep their own background.
            if k in self.closed:
                folded = True
                back = back or cells.bg(scheme["folded"])
            elif current:
                number_back = cells.bg(scheme["cursorline"])
                back = back or number_back
        out = [gutter, number_back, number_code, f"{k + 1:>{self.number_width}}", cells.RESET]
        out += [number_back, " ", cells.RESET] if number_back else [" "]
        if folded and end >= len(text):
            label = self.fold_label(k, text, first, end)
            line = ui.sgr(scheme["folded_fg"]) + text[first:end] + label
            used = (end - first if text.isascii() else cells.width_of(text[first:end])) + cells.width_of(label)
            line = back + line + " " * max(0, self.text_width - used)
            if self.sel or self.select:
                line = self.mark_selection(line, k, text, first, end, back)
            out.append(line + cells.RESET)
            found = "".join(out)
            if len(self.rows_cache) >= CACHE:
                self.rows_cache.clear()
            self.rows_cache[k] = found
            return found
        tail, tail_width = "", 0
        if k + 1 == self.blame_shown and end >= len(text) and k not in self.closed:
            tail, tail_width = self.blame_tail(text, first, end)
        body, pos = [], first
        for start, stop, style in self.spans(k):
            if stop <= first:
                continue
            if start >= end:
                break
            start, stop = max(start, first), min(stop, end)
            if start > pos:
                body.append(text[pos:start])
            code = codes.get(style)
            if code is None:
                code = style  # bat gives the code itself.
            body.append(code + text[start:stop] + (BADGE_RESET if style in syntax.BADGES else FG_RESET))
            pos = stop
        if pos < end:
            body.append(text[pos:end])
        line = "".join(body) + tail
        if back:
            line = self.paint_back(line, back, k, text, first, end, tail_width)
        if self.query and self.finder.count:
            spans = [(max(s, first) - first, min(e, end) - first) for s, e in self.finder.on_line(k)
                     if e > first and s < end]
            now = None
            if self.hit and self.hit[0] == k:
                size = len(self.finder.needle)
                now = (max(self.hit[1], first) - first, min(self.hit[1] + size, end) - first)
            on, off, now_on, now_off = self.search_codes
            if scheme and back:
                off, now_off = FG_RESET + back, FG_RESET + "\033[22m" + back
            line = pager.mark(line, spans, now, on, off, now_on, now_off)
        if self.sel or self.select:
            line = self.mark_selection(line, k, text, first, end, back)
        out.append(line)
        if end < len(text):
            out.append(cells.RESET + codes["number"] + "\u203a")
        elif k in self.closed:
            out.append(cells.RESET + self.fold_tail(k, text, first, end))
        out.append(cells.RESET)
        found = "".join(out)
        if len(self.rows_cache) >= CACHE:
            self.rows_cache.clear()
        self.rows_cache[k] = found
        return found

    def mark_selection(self, line, k, text, first, end, back):
        """LINE with the selected part of line K (the mouse or v) shown."""
        span = self.sel_span(k, len(text))
        if span and min(span[1], end) > max(span[0], first):
            on, off = self.select_codes
            return pager.mark(line, [(max(span[0], first) - first, min(span[1], end) - first)], None, on,
                              back if back and off == "\033[49m" else off)
        return line

    def blame_line(self):
        """The line that shows its blame: the chosen line, or the line a few
        rows below the top when none is chosen or it is out of sight. 0 when
        the blame is off."""
        return self.current() if self.blame_on and self.lines else 0

    def sync_blame(self):
        """Before a frame: draw again the row that lost the blame and the row
        that gets it."""
        now = self.blame_line()
        if now != self.blame_shown:
            self.rows_cache.pop(self.blame_shown - 1, None)
            self.rows_cache.pop(now - 1, None)
            self.blame_shown = now

    def blame_text(self, line):
        """The words of the blame of LINE (from 1), or "" before git has
        answered, or when the file has no blame."""
        if self.untracked:
            return blame.NOT_COMMITTED
        return self.blame.text(line) if self.blame else ""

    def blame_tail(self, text, first, end):
        """(text with its color, width) of the blame after the line TEXT, in
        the comment color: two spaces, and as much of the words as fit."""
        words = self.blame_text(self.blame_shown)
        if not words:
            return "", 0
        used = end - first if text.isascii() else cells.width_of(text[first:end])
        room = self.text_width - used - 3
        if room < 8:
            return "", 0
        words = cells.cut(cells.CONTROL.sub(REPLACEMENT, words), room)
        return "  " + self.codes["com"] + "\033[3m" + words + "\033[23m" + FG_RESET, 2 + cells.width_of(words)

    def toggle_blame(self):
        """gb: show or hide the blame of the chosen line. The choice is kept."""
        self.blame_on = not self.blame_on
        self.settings["blame"] = self.blame_on
        self.save_settings()
        if not self.blame_on:
            self.message = "Blame off."
            return
        if self.git_result is not None and not self.in_repo:
            self.message = "Not in a git repository: there is no blame."
        elif self.untracked:
            self.message = "A file that git does not know: no line has a commit yet."
        else:
            self.message = "Blame on: gb hides it, gB shows the commit of the line."
            if self.blame is None and not self.blame_busy:
                self.start_blame()

    def start_blame(self):
        """Run git blame in a thread, after the first frame. A change while it
        runs starts it again when it is done."""
        if self.blame_busy:
            self.blame_again = True
            return
        import threading
        self.blame_busy, self.blame_again = True, False
        seen = self.seen

        def job():
            try:
                self.blame_result = (*blame.run(self.path), seen)
            except Exception:  # The viewer must keep running.
                self.blame_result = (None, "git failed", seen)
            self.blame_busy = False
            self.wake(b"l")

        threading.Thread(target=job, daemon=True).start()

    def apply_blame(self):
        """The thread of git is done: use its answer, unless the file changed
        since it started."""
        found, why, seen = self.blame_result or (None, "", None)
        self.blame_result = None
        if self.blame_again or seen != self.seen:
            self.start_blame()
            return True
        self.blame, self.blame_why = found, why
        self.rows_cache.pop(self.blame_shown - 1, None)
        return True

    def show_commit(self):
        """gB: the commit of the chosen line, with its message and the diff
        for this file, in the viewer, as a diff. q comes back."""
        line = self.current()
        found = self.blame.at(line) if self.blame else None
        if not found and not self.untracked:
            self.message = ("Turn the blame on with gb first." if not self.blame_on else
                            "Waiting for git." if self.blame_busy else "No commit for this line.")
            return
        sha = found[0] if found else "0" * 40
        text = blame.commit_text(self.path, sha)
        if not text:
            self.message = "git gave no commit for this line."
            return
        os.makedirs(self.state_dir, exist_ok=True)
        path = os.path.join(self.state_dir, f"commit-{sha[:7]}.diff")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        try:
            view = Viewer(path, self.home, self.fd_in, self.fd_out, look=self.look or "dark")
            view.crumbs, view.head = None, 0
            view.name = "uncommitted changes" if blame.is_uncommitted(sha) else f"commit {sha[:7]}"
            view.keep_place = lambda: None
            view.saved = getattr(self, "saved", None)
            self.nest(view)
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
        self.layout()

    def line_back(self, kind):
        """The background code of a line with the mark KIND, or "" when the
        changes show as the strip only."""
        if self.diff == "strip" or not self.bgs or kind not in ("add", "chg"):
            return ""
        return self.bgs["chg"] if kind == "chg" and "chg" in self.bgs else self.bgs["add"]

    def pad_back(self, line, back, text, first, end, extra=0):
        """LINE (the text from FIRST to END) with the background BACK to the
        right edge of the text. A line that the window cuts needs no padding.
        EXTRA is the width of what follows the text in LINE (the blame)."""
        if end < len(text):
            return back + line
        used = end - first if text.isascii() else cells.width_of(text[first:end])
        return back + line + " " * max(0, self.text_width - used - extra)

    def paint_back(self, line, back, k, text, first, end, extra=0):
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
        return self.pad_back(line, back, text, first, end, extra)

    def del_row(self, at, i):
        """The row of the deleted line I of the block before the line AT: the
        mark - in the gutter, no number, and the old text on a red background,
        with a stronger red on the characters that changed."""
        old, partner = self.dels[at][i]
        codes = self.codes
        out = [codes[MARK_STYLES["del"]] + "-" + cells.RESET, " " * self.number_width, " "]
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

    def mapped(self):
        """True when a row of the screen is not the line top + row: deleted
        lines of git show, or a closed fold hides lines."""
        return self.dels_on or self.vis is not None

    def next_vis(self, k):
        """The line that shows after the line K: a closed fold hides the lines
        after its first line."""
        j = k + 1
        if self.hid:
            i = bisect.bisect_right(self.hid_starts, j) - 1
            if i >= 0 and j <= self.hid[i][1]:
                return self.hid[i][1] + 1
        return j

    def snap(self, k):
        """The line K, or the first line of the closed fold that hides it."""
        if self.hid:
            i = bisect.bisect_right(self.hid_starts, k) - 1
            if i >= 0 and k <= self.hid[i][1]:
                return self.hid[i][0] - 1
        return k

    def screen_rows(self):
        """The rows of the screen, from the top: ("line", K) for a line of the
        file, and ("del", AT, I) for a deleted line of git. Deleted lines show
        before the line AT, and the ones after the last line show at the end.
        The lines that a closed fold hides do not show."""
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
            k = self.next_vis(k)

    def shown(self):
        """The number of lines of the file that the screen holds from the top,
        also the lines that a closed fold hides in between: the text of the
        screen ends at top + shown()."""
        if not self.mapped():
            return self.height
        last = self.top
        for row in self.screen_rows():
            if row[0] == "line":
                last = row[1]
        return last - self.top + 1

    def line_rows(self):
        """The number of lines of the file that have a row on the screen."""
        if not self.mapped():
            return self.height
        return sum(1 for row in self.screen_rows() if row[0] == "line")

    def page_size(self):
        return self.line_rows()

    def bottom(self):
        """The largest top. The deleted lines take rows too, so the last line
        sits PAST rows above the bottom, as the pager says, counting them. A
        closed fold hides lines, which take no row."""
        if not self.mapped():
            return super().bottom()
        total, dels, vis = len(self.lines), self.dels if self.dels_on else {}, self.vis
        count = total if vis is None else len(vis)
        if vis is None:
            if total + sum(len(block) for block in dels.values()) <= self.height:
                return 0
        elif count + sum(len(block) for k, block in dels.items() if not self.hidden_at(k)) <= self.height:
            return 0
        budget = self.height - min(self.past, self.height - 1)
        rows, at = len(dels.get(total, ())), count
        while at > 0:
            k = at - 1 if vis is None else vis[at - 1]
            need = 1 + len(dels.get(k, ()))
            if rows + need > budget:
                break
            rows += need
            at -= 1
        return at if vis is None else vis[min(at, count - 1)]

    def hidden_at(self, k):
        """True when a closed fold hides the line K."""
        if not self.hid:
            return False
        i = bisect.bisect_right(self.hid_starts, k) - 1
        return i >= 0 and k <= self.hid[i][1]

    # Folds -------------------------------------------------------------------

    def refold(self):
        """Work out which lines the closed folds hide, from the folds of the
        last scan. The first line of a fold stays."""
        folds = self.scan.folds if self.scan else {}
        total = len(self.lines)
        ranges, end = [], -1
        for start in sorted(self.closed):
            last = min(folds.get(start, -1), total - 1)
            if last <= start:
                continue
            if start <= end:
                if last > end:
                    ranges[-1] = (ranges[-1][0], last)
                    end = last
                continue
            ranges.append((start + 1, last))
            end = last
        self.hid, self.hid_starts = ranges, [a for a, _ in ranges]
        if ranges:
            vis, prev = [], 0
            for a, b in ranges:
                vis.extend(range(prev, a))
                prev = b + 1
            vis.extend(range(prev, total))
            self.vis = vis
        else:
            self.vis = None
        self.top = self.snap(self.top)
        if self.line:
            self.line = self.snap(self.line - 1) + 1
        self.target = None
        self.rows_cache = {}

    def reveal(self, line):
        """Open each closed fold that hides or holds the line LINE (from 0), so
        that a jump or a match shows."""
        folds = self.scan.folds if self.scan else {}
        opened = [s for s in self.closed if s <= line <= folds.get(s, -1) and (s < line)]
        if opened:
            self.closed.difference_update(opened)
            self.refold()

    def fold_tail(self, k, text, first, end):
        """The text after the first line of a closed fold, in color: how many
        lines it hides. Nothing when the line is cut."""
        label = self.fold_label(k, text, first, end)
        return self.codes["number"] + label if label else ""

    def fold_label(self, k, text, first, end):
        """The text after the first line of a closed fold: how many lines it
        hides. Nothing when the line is cut."""
        last = self.scan.folds.get(k) if self.scan else None
        if not last:
            return ""
        count = min(last, len(self.lines) - 1) - k
        label = "  \u22ef %d line%s" % (count, "" if count == 1 else "s")
        used = end - first if text.isascii() else cells.width_of(text[first:end])
        room = self.text_width - used
        if room < 5:
            return ""
        return cells.cut(label, room)

    def fold_command(self, key):
        """The key after z: za toggle, zc close, zo open, zM close all, zR open
        all."""
        self.need_scan()
        if not self.scan:
            self.message = "Still looking for the blocks of this file." if self.scan_busy else "This file has no folds."
            return
        folds, closed = self.scan.folds, self.closed
        if not folds:
            self.message = "This file has no folds."
            return
        line = self.current() - 1
        if key == "M":
            closed.update(folds)
            self.message = f"{len(folds)} folds closed."
        elif key == "R":
            closed.clear()
            self.message = "All folds open."
        elif key in ("a", "c", "o"):
            hiding = self.scan.fold_at(line, closed)
            if key == "o" or (key == "a" and hiding in closed):
                if hiding not in closed:
                    self.message = "No closed fold here."
                    return
                closed.discard(hiding)
            else:
                start = self.open_fold_at(line)
                if start is None:
                    self.message = "No fold here."
                    return
                closed.add(start)
                self.choose(start + 1)
        else:
            self.message = "Folds: za toggle   zc close   zo open   zM close all   zR open all"
            return
        self.refold()
        self.top = self.snap(self.top)

    def open_fold_at(self, line):
        """The first line of the innermost fold that holds LINE and is not
        closed, or None."""
        scan = self.scan
        at = bisect.bisect_right(scan.starts, line) - 1
        for _ in range(4000):
            if at < 0:
                return None
            start = scan.starts[at]
            if scan.folds[start] >= line and start not in self.closed and not self.hidden_at(start):
                return start
            at -= 1
        return None

    def scroll(self, lines):
        """Move the text by LINES rows: a closed fold counts as one line."""
        vis = self.vis
        if vis is None:
            return super().scroll(lines)
        at = bisect.bisect_left(vis, self.top)
        end = bisect.bisect_left(vis, self.bottom())
        self.top = vis[max(0, min(at + lines, end))]

    def glide(self, lines):
        vis = self.vis
        if vis is None:
            return super().glide(lines)
        start = self.top if self.target is None else self.target
        at = bisect.bisect_left(vis, start)
        end = bisect.bisect_left(vis, self.bottom())
        self.target = vis[max(0, min(at + lines, end))]

    def step(self):
        vis = self.vis
        if vis is None or not self.moving():
            return super().step()
        left = bisect.bisect_left(vis, self.target) - bisect.bisect_left(vis, self.top)
        move = max(1, int(abs(left) * pager.GLIDE + 0.5))
        at = bisect.bisect_left(vis, self.top) + (move if left > 0 else -move)
        self.top = vis[max(0, min(at, len(vis) - 1))]

    # The symbols -------------------------------------------------------------

    def symbol_entries(self):
        """The symbols of the scan as (line, name, kind, level, container)."""
        if self.entries is None and self.scan:
            syms = self.scan.symbols
            self.entries = [(s.line, s.name, s.kind, s.level, syms[s.parent].name if s.parent >= 0 else "")
                            for s in syms]
        return self.entries or []

    def open_symbols(self):
        self.need_scan()
        super().open_symbols()

    def no_symbols(self):
        if self.scan_busy and not self.scan:
            return "Still looking for the symbols of this file."
        return "This file has no symbols."

    def symbol_here(self):
        return self.current() - 1

    def go_symbol(self, line):
        self.reveal(line)
        self.jump(line + 1)

    def symbol_step(self, step):
        """]] and [[: the next or the previous symbol of the top level."""
        if not self.scan or not self.scan.tops:
            self.message = self.no_symbols()
            return
        line = self.scan.top_level(self.current() - 1, step)
        if line is None:
            self.message = "No more symbols below." if step > 0 else "No more symbols above."
            return
        self.go_symbol(line)

    def ensure_scan(self):
        """Start the scan that waits for an idle moment."""
        if self.scan_due:
            self.scan_due = False
            self.start_scan()

    def need_scan(self):
        """A key needs the symbols or the folds now (gs, go, z): when the scan
        has not run yet, run it here (about 0.13 s for 100,000 lines), and when
        the thread runs, wait for it, at most one second."""
        if self.scan_due:
            self.scan_due = False
            if not self.scan_busy and self.lang and not self.binary and self.lines:
                from . import symbols
                self.scan_result = (self.lines, symbols.scan(self.lines, self.lang))
                self.apply_scan()
        deadline = time.monotonic() + 1.0
        while self.scan_busy and time.monotonic() < deadline:
            time.sleep(0.005)
        if self.scan_result and self.scan_result[0] is self.lines and (self.scan is None or self.scan_result[1] is not self.scan):
            self.apply_scan()

    def start_scan(self):
        """Find the symbols and the folds in a thread, after the first frame."""
        if self.scan_busy or not self.lang or self.binary or not self.lines:
            return
        import threading
        self.scan_busy = True
        lines, lang = self.lines, self.lang

        def job():
            try:
                from . import symbols
                self.scan_result = (lines, symbols.scan(lines, lang, step=lambda: time.sleep(0.0003)))
            except Exception:  # The viewer must keep running.
                self.scan_result = (lines, None)
            self.scan_busy = False
            self.wake(b"s")

        threading.Thread(target=job, daemon=True).start()

    def apply_scan(self):
        lines, scan = self.scan_result or (None, None)
        if lines is not self.lines:
            self.start_scan()  # The file changed while the thread ran.
            return False
        if scan is None:
            return False
        self.scan, self.entries = scan, None
        self.closed &= set(scan.folds)
        self.refold()
        self.outline_sel = -1
        return True

    # The outline pane ---------------------------------------------------------

    def pane_width(self):
        """The columns of the outline pane (with its divider), or 0."""
        if not self.outline_on or self.cols < outline.PANE_MIN_COLS:
            return 0
        return max(22, min(40, self.cols // 4))

    def side_click(self, row, col):
        """A click in the outline pane goes to the symbol of its row. True when
        the click was in the pane."""
        if not self.side or col <= self.cols - self.side:
            return False
        y = row - 1 - self.head
        entries = self.symbol_entries()
        at = self.outline_first + y
        if 0 <= y < self.height and 0 <= at < len(entries):
            self.outline_sel = at
            self.go_symbol(entries[at][0])
        return True

    def outline_cells(self):
        """The text of the pane for each row of the screen: a list of
        strings, one for each of the HEIGHT rows."""
        entries = self.symbol_entries()
        here = self.current() - 1
        current = self.scan.current(here) if self.scan else -1
        sel = self.outline_sel if self.outline_focus else -1
        if self.outline_focus and sel < 0:
            sel = self.outline_sel = max(0, current)
        rows, self.outline_first = outline.pane_rows(entries, current, sel, self.side - 1, self.height, self.outline_first,
                                                     self.style_codes(), self.plain_glyphs())
        if not entries:
            note = "Looking for symbols..." if self.scan_busy or self.scan_due else "No symbols"
            rows[0] = " " + ui.sgr(ui.UI_DIM) + cells.cut(note, self.side - 3) + cells.RESET + " " * (self.side - 2 - len(cells.cut(note, self.side - 3)))
        line = ui.sgr(ui.UI_ACCENT if self.outline_focus else ui.UI_DIM) + "\u2502" + cells.RESET
        return [line + row + cells.RESET for row in rows]

    def outline_key(self, key):
        """A key while the outline pane has the focus."""
        entries = self.symbol_entries()
        last = len(entries) - 1
        sel = self.outline_sel
        page = max(1, self.height - 2)
        if key in ("j", "down", "\x0e"):
            sel += 1
        elif key in ("k", "up", "\x10"):
            sel -= 1
        elif key in ("d", "\x04", " ", "pgdn"):
            sel += page // 2 if key in ("d", "\x04") else page
        elif key in ("u", "\x15", "b", "pgup"):
            sel -= page // 2 if key in ("u", "\x15") else page
        elif key in ("g", "home"):
            sel = 0
        elif key in ("G", "end"):
            sel = last
        elif key in ("\r", "\n", "l", "right"):
            if 0 <= sel <= last:
                self.outline_focus = False
                self.go_symbol(entries[sel][0])
            return
        elif key in ("\t", "esc", "h", "left", "backtab"):
            self.outline_focus = False
            return
        elif key == "o":
            self.toggle_outline()
            return
        self.outline_sel = max(0, min(last, sel))

    def toggle_outline(self):
        """go: show the outline pane and give it the focus, or hide it."""
        self.outline_on = not self.outline_on
        self.outline_focus = self.outline_on
        self.outline_sel = -1
        self.settings["outline"] = self.outline_on
        self.save_settings()
        if self.outline_on and self.cols < outline.PANE_MIN_COLS:
            self.message = f"The outline needs a window of {outline.PANE_MIN_COLS} columns."
        self.layout()
        if self.outline_on:
            self.need_scan()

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
        line = self.crumbs.build(self.cols, self.icon, tuple(state))
        if self.scheme:  # The header is a bar, as the StatusLine of Neovim.
            back = cells.bg(ui.status_bg())
            return "\033[1;1H" + back + "\033[2K" + back + line.replace(cells.RESET, cells.RESET + back) + cells.RESET
        return "\033[1;1H\033[2K" + line

    def draw(self):
        self.sync_blame()
        out = ["\033[?2026h"]
        total = len(self.lines)
        head = self.head
        if self.hid:
            self.top = self.snap(self.top)
        if head:
            out.append(self.header())
        side = self.outline_cells() if self.side else None
        if self.dels_on or self.vis is not None:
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
        if side:
            col = self.cols - self.side + 1
            for y, cell in enumerate(side):
                out.append(f"\033[{y + 1 + head};{col}H" + cell)
        out.append(self.status())
        out.append(self.picker_over())
        out.append(self.help_over())
        out.append("\033[?2026l")
        self.write("".join(out))

    def frame_title(self):
        return os.path.basename(self.path)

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

    # Moves -------------------------------------------------------------------

    def jump(self, line):
        """Go to LINE (from 1), MARGIN rows below the top, choose it, and keep
        the place for Backspace."""
        self.back.append(self.top)
        self.forward = []
        self.reveal(line - 1)
        self.choose(line)
        self.top = self.snap(max(0, min(line - 1 - MARGIN, self.bottom())))
        self.top = self.back_up(line - 1)

    def back_up(self, line):
        """The top of a jump to the line LINE (from 0): MARGIN visible rows above
        it, when folds hide lines."""
        if self.vis is None:
            return self.top
        at = bisect.bisect_left(self.vis, line)
        return self.vis[max(0, min(at - MARGIN, bisect.bisect_left(self.vis, self.bottom())))]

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
        self.reveal(line)
        if record:
            self.jump(line + 1)
        else:
            self.choose(line + 1)
            self.top = max(0, min(line - MARGIN, self.bottom()))
            self.top = self.back_up(line)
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
        if self.helping:
            self.helping = False
            return True
        if self.picker:
            self.picker_key(key)
            return True
        if isinstance(key, tuple):
            self.mouse(key)
            return True
        if self.outline_focus:
            if key in ("q", "Q", "\x03"):
                return False
            self.outline_key(key)
            return True
        if key in ("q", "Q", "\x03"):
            return False
        if self.zpending:
            self.zpending = False
            self.fold_command(key)
            return True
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
            self.start_select()
            return True
        undo, self.g_undo = self.g_undo, None
        bracket, self.bracket = self.bracket, None
        if key in ("?", "s", "o", "b", "B") and undo:
            # g? is the help key of file plugins in Neovim, gs goes to a
            # symbol, and go shows the outline: g has moved to the top
            # already, so put the place back.
            self.top = undo[0]
            del self.back[undo[1]:]
            if key == "?":
                self.helping = True
            elif key == "s":
                self.open_symbols()
            elif key == "b":
                self.toggle_blame()
            elif key == "B":
                self.show_commit()
            else:
                self.toggle_outline()
            return True
        if key == "z":
            self.zpending = True
            self.message = "Folds: za toggle   zc close   zo open   zM close all   zR open all"
            return True
        if key == "\t" and self.side:
            self.outline_focus = True
            return True
        if key in ("[", "]") and bracket and bracket[0] == key:
            # [[ and ]]: the first press went to a change, so put that back.
            self.top, self.line = bracket[1][0], bracket[1][1]
            del self.back[bracket[1][2]:]
            self.message = ""
            self.symbol_step(1 if key == "]" else -1)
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
        elif key in ("]", "["):
            self.bracket = (key, (self.top, self.line, len(self.back)))
            self.next_change(1 if key == "]" else -1)
        elif key == "c":
            self.changes = "unstaged" if self.changes == "head" else "head"
            self.settings["changes"] = self.changes
            self.save_settings()
            self.message = f"The marks show the changes {CHANGES[self.changes]}."
            self.start_git()
        elif key == "m":
            return self.show_rendered()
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
            self.helping = True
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
        return self.cell_index(text, first, col - (self.number_width + 3))

    def text_at(self, k):
        return self.lines[k]

    def forget_rows(self, low, high):
        if high - low < len(self.rows_cache):
            for k in range(low, high + 1):
                self.rows_cache.pop(k, None)
        else:
            for k in [k for k in self.rows_cache if low <= k <= high]:
                del self.rows_cache[k]

    def forget_all_rows(self):
        self.rows_cache = {}

    def blocked(self, row):
        return self.on_deleted(row)

    def press_message(self, k):
        return f"Line {k + 1}.   e: edit at this line"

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
        if not self.mapped():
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

    def help_keys(self):
        """The keys of the help: a Markdown file also has m."""
        return HELP + MARKDOWN_HELP if self.path.lower().endswith(MARKDOWN) else HELP

    def help_over(self):
        """The help box at the end of a frame, or "" when it is closed."""
        if not self.helping:
            return ""
        return outline.help_box(self.help_keys(), self.cols, self.rows, self.head, self.codes["head"] + cells.BOLD,
                                ui.sgr(ui.UI_FG))

    def show_rendered(self):
        """m: show a Markdown file rendered, in the reader, at the same place.
        q or m there come back here, at the line where the person stopped. In a
        file that is not Markdown, m does nothing. Returns False to quit."""
        if self.from_reader:
            return False  # The reader started this viewer: go back to it.
        if not self.path.lower().endswith(MARKDOWN):
            self.message = "m shows a Markdown file rendered: this file is not Markdown."
            return True
        from . import reader
        view = reader.Reader(self.path, self.home, "auto", self.fd_in, self.fd_out)
        view.from_viewer = True
        view.look = self.look or view.look
        view.saved = getattr(self, "saved", None)
        self.nest(view, self.current())
        self.reload()
        if view.exit_source:
            self.top = max(0, min(view.exit_source - 1, self.bottom()))
        self.rows_cache = {}
        return True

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
        scheme = p.get("ui")
        if mode.STYLE == "lazygit":  # The colors of delta, as in lazygit.
            found = diffview.LAZYGIT["light" if mode.kind(look) == "light" else "dark"]
        elif scheme:  # DiffAdd, DiffChange, DiffDelete, and DiffText.
            found = {"add": scheme["add"], "chg": scheme["change"], "del": scheme["delete"],
                     "add_strong": scheme["text"], "del_strong": scheme["text"]}
        else:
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
        self.restyle(look)
        self.icon = self.file_icon(look)
        self.bgs = self.diff_codes(look) if self.diff != "strip" and self.marks else None
        self.spans_cache = {}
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
        if self.blame_on:
            self.blame, self.blame_why = None, ""  # The lines moved: the old answer is wrong for them.
            self.start_blame()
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
            return self.scroll_edge()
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
        self.ensure_scan()  # Nothing changed: this is the idle moment for the scan.
        if self.in_repo and not self.git_busy and self.git_stamp() != self.git_seen:
            self.start_git()
            if self.blame_on:
                self.start_blame()  # A commit changes who wrote a line.
        elif self.blame_on and self.blame is None and not self.blame_busy and not self.blame_why:
            self.start_blame()  # The first idle moment: git runs after the first frame.
        return False

    def event(self, key):
        if key == "resize":
            self.layout()
            return True
        if key == "open":
            self.open_next()
            return self.next_viewer is None
        if key == "focusin":
            # This pane got the focus: the tree follows its file.
            reveal.announce(self.home, self.path)
            return None
        if key == "focusout":
            return None
        if key == "git":
            if self.git_again:
                self.start_git()
            self.apply_marks()
            return True
        if key == "symbols":
            return self.apply_scan() or True
        if key == "blame":
            return self.apply_blame()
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
        self.write(pager.FOCUS_ON)  # Herdr sends a key when the pane gets the focus.
        try:
            while True:
                current[0].run_inside()
                if current[0].next_viewer is None:
                    break
                current[0] = current[0].next_viewer
        finally:
            self.write(pager.FOCUS_OFF)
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
        # The project tree of the tab follows the file that this viewer shows.
        reveal.announce(self.home, self.path)
        self.loop()

    g_undo = None  # The place before g, so that g? can put it back.
    way = 1  # The direction of the last search: 1 for /, -1 for ?.
    wrapped = False
    settling = 0.0  # When a change was first seen, while the viewer waits for the file to stay the same.
    settling_stamp = None
    gone = False
    from_reader = False  # The reader started this viewer: m and q go back to it.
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
