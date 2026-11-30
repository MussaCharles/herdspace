"""hopen --read FILE: read a Markdown file, rendered, in the terminal.

The reader shows the file with colors, a table of contents on the left, and
the images of the file. It is a viewer: it never changes the file. Press e to
open the file in the editor. The reader loads the file again when it changes,
so that you can read the file while an agent writes it.

When the output is not a terminal, the reader prints the rendered text and
exits, as cat does.
"""
import errno
import fcntl
import os
import re
import select
import signal
import struct
import sys
import termios
import time
import tty

from . import core, editor, images, markdown, paint, ui

HELP = ("j k: line   space b: page   d u: half page   g G: top, end   / n N: search   "
        "[ ]: heading   t: contents   Tab: go to the contents   e: edit   q: quit")
IMAGE_SHARE = 0.6  # An image takes at most this share of the height of the screen.
CELL = (10, 21)  # The size of a cell in pixels when the terminal does not say it.
CSI = re.compile(r"\033\[([<?]?)([0-9;:]*)([@-~])")
MATCH = "\033[7m"
NO_MATCH = "\033[27m"


def terminal_size(fd):
    """(rows, cols, cell) of the terminal. CELL is the size of a cell in
    pixels, or None."""
    try:
        rows, cols, xpx, ypx = struct.unpack("HHHH", fcntl.ioctl(fd, termios.TIOCGWINSZ, b"\0" * 8))
    except OSError:
        return 24, 80, None
    cell = (xpx / cols, ypx / rows) if xpx and ypx and cols and rows else None
    return rows or 24, cols or 80, cell


def images_wanted(mode, answer):
    """True when the reader shows images. MODE is "on", "off", or "auto".
    ANSWER is True when the terminal answered the graphics query. Herdr 0.9.2
    and later, Ghostty, and Kitty support the images."""
    if mode != "auto":
        return mode == "on"
    if answer:
        return True
    env = os.environ
    return bool(env.get("HERDR_ENV") == "1" or env.get("KITTY_WINDOW_ID") or env.get("GHOSTTY_RESOURCES_DIR")
                or env.get("TERM", "") in ("xterm-kitty", "xterm-ghostty") or env.get("TERM_PROGRAM") == "ghostty")


def mark(line, spans):
    """LINE with the plain-text SPANS (start, end) in reverse video."""
    if not spans:
        return line
    starts = {s for s, _ in spans}
    ends = {e for _, e in spans}
    out, i, j, inside = [], 0, 0, False
    while j < len(line):
        code = markdown.CODES.match(line, j)
        if code:
            out.append(code.group(0))
            if inside:
                out.append(MATCH)
            j = code.end()
            continue
        if i in ends and inside:
            out.append(NO_MATCH)
            inside = False
        if i in starts:
            out.append(MATCH)
            inside = True
        out.append(line[j])
        i += 1
        j += 1
    if inside:
        out.append(NO_MATCH)
    return "".join(out)


def find(plain_lines, query):
    """The places of QUERY in the lines: (line, start, end). The search ignores
    case, unless the query has a capital letter."""
    if not query:
        return []
    fold = query == query.lower()
    needle = query.lower() if fold else query
    found = []
    for n, line in enumerate(plain_lines):
        hay = line.lower() if fold else line
        start = hay.find(needle)
        while start >= 0:
            found.append((n, start, start + len(needle)))
            start = hay.find(needle, start + max(1, len(needle)))
    return found


def keys_of(data):
    """Split the bytes that the terminal sent into keys. A key is a character,
    or a name such as "up", "pgdn", or ("wheel", 1), or ("click", row, col).
    Answers of the terminal are left out."""
    text = data.decode("utf-8", "replace")
    keys, i = [], 0
    names = {"A": "up", "B": "down", "C": "right", "D": "left", "H": "home", "F": "end"}
    tilde = {"1": "home", "4": "end", "5": "pgup", "6": "pgdn", "7": "home", "8": "end"}
    while i < len(text):
        char = text[i]
        if char != "\033":
            keys.append(char)
            i += 1
            continue
        if text.startswith("\033_", i) or text.startswith("\033P", i) or text.startswith("\033]", i):
            end = text.find("\033\\", i + 2)
            bell = text.find("\a", i + 2)
            stops = [e + 2 for e in (end,) if e >= 0] + [b + 1 for b in (bell,) if b >= 0]
            i = min(stops) if stops else len(text)
            continue
        if text.startswith("\033O", i) and i + 2 < len(text):
            keys.append(names.get(text[i + 2], ""))
            i += 3
            continue
        csi = CSI.match(text, i)
        if csi:
            lead, params, final = csi.groups()
            i = csi.end()
            if lead == "<" and final in "Mm":
                button, col, row = (int(p) for p in params.split(";")[:3])
                if button == 64:
                    keys.append(("wheel", -3))
                elif button == 65:
                    keys.append(("wheel", 3))
                elif button == 0 and final == "M":
                    keys.append(("click", row, col))
            elif lead == "" and final in names:
                keys.append(names[final])
            elif lead == "" and final == "~":
                keys.append(tilde.get(params.split(";")[0], ""))
            elif lead == "" and final == "Z":
                keys.append("backtab")
            continue
        keys.append("esc")
        i += 1
    return [key for key in keys if key]


class Reader:
    def __init__(self, path, home, image_mode="auto", fd_in=0, fd_out=1):
        self.path, self.home = path, home
        self.folder = os.path.dirname(os.path.abspath(path))
        self.name = markdown.CONTROL.sub("", os.path.basename(path))
        self.fd_in, self.fd_out = fd_in, fd_out
        self.image_mode = image_mode
        self.show_images = False
        self.cell = CELL
        self.top = 0
        self.toc = None  # None: shown when the terminal is wide enough.
        self.focus = "text"
        self.selected = 0
        self.query, self.matches, self.match = "", [], -1
        self.message = ""
        self.mtime = None
        self.text = ""
        self.term = images.Terminal(self.write, os.path.join(home or "/tmp", ".cache", "herdspace", "reader"))
        self.wake_r, self.wake_w = os.pipe()
        self.pending = []

    # Output ----------------------------------------------------------------

    def write(self, text):
        data = text.encode("utf-8", "replace")
        while data:
            try:
                data = data[os.write(self.fd_out, data):]
            except InterruptedError:
                continue
            except OSError as error:
                if error.errno == errno.EAGAIN:
                    select.select([], [self.fd_out], [], 1)
                    continue
                raise

    # The file and its layout ---------------------------------------------------

    def load(self):
        with open(self.path, encoding="utf-8", errors="replace") as f:
            self.text = f.read()
        self.mtime = os.stat(self.path).st_mtime_ns

    def changed(self):
        try:
            return os.stat(self.path).st_mtime_ns != self.mtime
        except OSError:
            return False

    def image_box(self, path, width, px_width):
        if not images.can_show(path):
            return None
        size = images.size_of(path)
        return images.box(size, width, max(4, int((self.rows - 1) * IMAGE_SHARE)), self.cell, px_width)

    def layout(self):
        """Render the file for the size of the terminal, and keep the place."""
        old_total = len(getattr(self, "page", markdown.Page()).lines) or 1
        old_top = self.top
        self.rows, self.cols, cell = terminal_size(self.fd_out)
        if cell:
            self.cell = cell
        self.height = max(1, self.rows - 1)
        for side in (self.side_width(), 0):
            self.side = side
            self.left = side + (2 if side else 0) + 2
            self.width = max(20, min(100, self.cols - self.left - 2))
            self.page = markdown.render(self.text, self.width, self.folder,
                                        self.image_box if self.show_images else None, True)
            if self.page.headings or not side:
                break
        self.image_rows = {}
        for image in self.page.images:
            for r in range(image.rows):
                self.image_rows.setdefault(image.line + r, []).append((image.col, image, r))
        if old_total > 1:
            self.top = round(old_top * len(self.page.lines) / old_total)
        self.top = max(0, min(self.top, self.bottom()))
        if self.query:
            self.matches = find(self.page.plain, self.query)

    def side_width(self):
        show = self.toc if self.toc is not None else self.cols >= 110
        return min(36, self.cols // 3) if show and self.cols >= 60 else 0

    def bottom(self):
        return max(0, len(self.page.lines) - self.height)

    # Drawing -------------------------------------------------------------------

    def current_heading(self):
        current = 0
        for n, (_, _, line) in enumerate(self.page.headings):
            if line <= self.top + 1:
                current = n
        return current

    def draw(self):
        out = ["\033[?2026h"]
        heads = self.page.headings
        current = self.current_heading() if heads else -1
        side_top = 0
        if self.side and heads:
            focus = self.selected if self.focus == "toc" else current
            side_top = max(0, min(focus - self.height // 3, len(heads) - self.height))
        spans = {}
        for n, start, end in self.matches:
            spans.setdefault(n, []).append((start, end))
        for y in range(self.height):
            out.append(f"\033[{y + 1};1H\033[2K")
            if self.side:
                out.append(self.side_line(side_top + y, current))
                out.append(f"\033[{y + 1};{self.side + 2}H" + ui.sgr(ui.UI_DIM) + "│" + markdown.RESET)
            k = self.top + y
            if k < len(self.page.lines):
                out.append(f"\033[{y + 1};{self.left + 1}H")
                if k in self.image_rows:
                    out.append(self.image_line(k))
                else:
                    out.append(mark(self.page.lines[k], spans.get(k)))
        out.append(self.status())
        out.append("\033[?2026l")
        self.write("".join(out))

    def side_line(self, n, current):
        heads = self.page.headings
        if n >= len(heads):
            return ""
        level, title, _ = heads[n]
        indent = "  " * (min(level, 4) - 1)
        text = markdown.cut(indent + title, self.side - 1)
        style = ""
        if n == current:
            style = markdown.BOLD + ui.sgr(ui.UI_ACCENT)
        elif level > 2:
            style = ui.sgr(ui.UI_DIM)
        if self.focus == "toc" and n == self.selected:
            style += markdown.bg(ui.UI_ROW)
            text += " " * (self.side - 1 - markdown.width_of(text))
        return " " + style + text + markdown.RESET

    def image_line(self, k):
        out, pos = [], 0
        for col, image, r in sorted(self.image_rows[k], key=lambda item: item[0]):
            image_id = self.term.image_id(image.path, image.cols, image.rows)
            out.append(" " * max(0, col - pos))
            if image_id:
                out.append(images.rows_of(image_id, image.cols, image.rows)[r])
            elif r == 0:
                out.append(ui.sgr(ui.UI_DIM) + markdown.cut("󰋩 " + (image.alt or os.path.basename(image.path)), image.cols)
                           + markdown.RESET)
            pos = col + image.cols
        line = self.page.lines[k]
        return "".join(out) if not markdown.CODES.sub("", line).strip() else line

    def status(self):
        total = len(self.page.lines)
        shown = min(total, self.top + self.height)
        share = 100 if self.top >= self.bottom() else int(100 * shown / max(1, total))
        left = f" {self.name} "
        middle = f" {share}% "
        if self.message:
            right = self.message
        elif self.query:
            right = f"{len(self.matches)} found for /{self.query}  n N: next" if self.matches else f"No match for /{self.query}"
        else:
            right = "?: keys   q: quit"
        right = markdown.cut(right, max(0, self.cols - len(left) - len(middle) - 2))
        gap = max(0, self.cols - markdown.width_of(left + middle + right) - 1)
        return (f"\033[{self.rows};1H\033[2K" + markdown.bg(ui.UI_ROW) + markdown.BOLD + ui.sgr(ui.UI_ACCENT) + left
                + markdown.RESET + markdown.bg(ui.UI_ROW) + ui.sgr(ui.UI_DIM) + middle + " " * gap
                + ui.sgr(ui.UI_FG) + right + " " + markdown.RESET)

    # Moves ---------------------------------------------------------------------

    def scroll(self, lines):
        self.top = max(0, min(self.top + lines, self.bottom()))

    def go_line(self, line):
        self.top = max(0, min(line - 1, self.bottom()))

    def next_match(self, step):
        if not self.matches:
            return
        lines = [n for n, _, _ in self.matches]
        if step > 0:
            later = [n for n in lines if n > self.top + 2]
            target = later[0] if later else lines[0]
        else:
            earlier = [n for n in lines if n < self.top + 2]
            target = earlier[-1] if earlier else lines[-1]
        self.top = max(0, min(target - 2, self.bottom()))

    def next_heading(self, step):
        heads = [line for _, _, line in self.page.headings]
        if step > 0:
            later = [n for n in heads if n > self.top + 1]
            if later:
                self.go_line(later[0])
        else:
            earlier = [n for n in heads if n < self.top]
            self.go_line(earlier[-1] if earlier else 0)

    def ask(self, prompt):
        """Read a line of text on the status line. None on Esc."""
        text = ""
        while True:
            self.write(f"\033[{self.rows};1H\033[2K" + markdown.bg(ui.UI_ROW) + ui.sgr(ui.UI_FG) + prompt + text
                       + " " * max(0, self.cols - len(prompt) - markdown.width_of(text)) + markdown.RESET
                       + f"\033[{self.rows};{len(prompt) + markdown.width_of(text) + 1}H\033[?25h")
            key = self.next_key(None)
            if key in ("\r", "\n"):
                self.write("\033[?25l")
                return text
            if key in ("esc", "\x03", "\x07"):
                self.write("\033[?25l")
                return None
            if key in ("\x7f", "\b"):
                text = text[:-1]
            elif isinstance(key, str) and len(key) == 1 and key.isprintable():
                text += key

    # Input ---------------------------------------------------------------------

    def next_key(self, timeout):
        """The next key: a key that waits, or a key from the terminal. None
        after TIMEOUT seconds with no key."""
        if not self.pending:
            self.pending = self.read_keys(timeout)
        return self.pending.pop(0) if self.pending else None

    def read_keys(self, timeout):
        while True:
            try:
                ready = select.select([self.fd_in, self.wake_r], [], [], timeout)[0]
            except InterruptedError:
                continue
            if self.wake_r in ready:
                os.read(self.wake_r, 64)
                return ["resize"]
            if not ready:
                return []
            data = os.read(self.fd_in, 4096)
            if not data:
                return ["q"]
            time.sleep(0.002)
            while select.select([self.fd_in], [], [], 0)[0]:
                more = os.read(self.fd_in, 4096)
                if not more:
                    break
                data += more
            return keys_of(data)

    def handle(self, key):
        """Act on KEY. Returns False to quit."""
        page = max(1, self.height - 2)
        self.message = ""
        if self.focus == "toc":
            heads = self.page.headings
            if key in ("j", "down", "\x0e"):
                self.selected = min(len(heads) - 1, self.selected + 1)
            elif key in ("k", "up", "\x10"):
                self.selected = max(0, self.selected - 1)
            elif key in ("g", "home"):
                self.selected = 0
            elif key in ("G", "end"):
                self.selected = len(heads) - 1
            elif key in ("\r", "\n", "l", "right"):
                self.go_line(heads[self.selected][2])
                self.focus = "text"
            elif key in ("\t", "esc", "h", "left", "backtab"):
                self.focus = "text"
            elif key == "t":
                self.focus = "text"
                self.toc = False
                self.layout()
            elif key in ("q", "Q", "\x03"):
                return False
            return True
        if key in ("q", "Q", "\x03"):
            return False
        if key in ("j", "down", "\r", "\n", "\x0e", "\x05"):
            self.scroll(1)
        elif key in ("k", "up", "\x10", "\x19"):
            self.scroll(-1)
        elif key in (" ", "f", "pgdn", "\x06"):
            self.scroll(page)
        elif key in ("b", "pgup", "\x02"):
            self.scroll(-page)
        elif key in ("d", "\x04"):
            self.scroll(page // 2)
        elif key in ("u", "\x15"):
            self.scroll(-(page // 2))
        elif key in ("g", "home"):
            self.top = 0
        elif key in ("G", "end"):
            self.top = self.bottom()
        elif key == "/":
            query = self.ask("/")
            if query is not None:
                self.query = query
                self.matches = find(self.page.plain, query)
                self.next_match(1)
        elif key == "n":
            self.next_match(1)
        elif key == "N":
            self.next_match(-1)
        elif key == "esc":
            self.query, self.matches = "", []
        elif key == "]":
            self.next_heading(1)
        elif key == "[":
            self.next_heading(-1)
        elif key == "t":
            self.toc = not bool(self.side)
            self.layout()
            if not self.side and self.toc:
                self.message = "No contents: the file has no headings, or the terminal is too narrow."
        elif key in ("\t", "backtab"):
            if self.side and self.page.headings:
                self.focus = "toc"
                self.selected = self.current_heading()
            elif not self.page.headings:
                self.message = "The file has no headings."
        elif key == "r":
            self.load()
            self.layout()
            self.message = "Loaded again."
        elif key == "e":
            self.edit()
        elif key == "?":
            self.message = HELP
        elif isinstance(key, tuple) and key[0] == "wheel":
            self.scroll(key[1])
        elif isinstance(key, tuple) and key[0] == "click":
            _, row, col = key
            if self.side and col <= self.side + 1 and self.page.headings:
                heads = self.page.headings
                current = self.current_heading()
                side_top = max(0, min(current - self.height // 3, len(heads) - self.height))
                n = side_top + row - 1
                if 0 <= n < len(heads):
                    self.go_line(heads[n][2])
        return True

    # Start and end -------------------------------------------------------------

    def probe(self):
        """Ask the terminal if it shows images, and the size of a cell."""
        self.write("\033_Gi=31,s=1,v=1,a=q,t=d,f=24;AAAA\033\\\033[16t\033[c")
        data, end = b"", time.time() + 0.4
        while time.time() < end:
            if select.select([self.fd_in], [], [], 0.05)[0]:
                data += os.read(self.fd_in, 4096)
                if re.search(rb"\033\[\?[0-9;]*c", data):
                    break
        cell = re.search(rb"\033\[6;(\d+);(\d+)t", data)
        if cell and int(cell.group(1)) and int(cell.group(2)):
            self.cell = (int(cell.group(2)), int(cell.group(1)))
        return b"Gi=31;OK" in data

    def start(self):
        self.saved = termios.tcgetattr(self.fd_in)
        tty.setraw(self.fd_in)
        self.write("\033[?1049h\033[?25l\033[?1000h\033[?1006h\033[2J")
        answer = self.probe() if self.image_mode != "off" else False
        self.show_images = images_wanted(self.image_mode, answer)

    def stop(self):
        self.term.clear()
        self.write("\033[?1000l\033[?1006l\033[?25h\033[?1049l")
        termios.tcsetattr(self.fd_in, termios.TCSADRAIN, self.saved)

    def edit(self):
        self.stop()
        sys.stdout.flush()
        core.exec_program(["sh", "-c", f'{editor.editor_command(self.home)} -- "$1"', "sh", self.path])

    def run(self):
        self.load()
        previous = signal.signal(signal.SIGWINCH, lambda *_: os.write(self.wake_w, b"r"))
        self.start()
        try:
            self.layout()
            self.draw()
            while True:
                key = self.next_key(1.0)
                if key is None:
                    if self.changed():
                        self.load()
                        self.layout()
                        self.draw()
                    continue
                if key == "resize":
                    self.layout()
                elif not self.handle(key):
                    break
                if not self.pending:
                    self.draw()
        finally:
            self.stop()
            signal.signal(signal.SIGWINCH, previous)
        return 0


def print_page(path, out=None):
    """Print the rendered file with no pager, for a pipe or a file."""
    out = out or sys.stdout.write
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    try:
        width = int(os.environ.get("COLUMNS", "")) or 80
    except ValueError:
        width = 80
    page = markdown.render(text, min(width, 100), os.path.dirname(os.path.abspath(path)), None, paint.on())
    for line in page.lines:
        out(line + "\n")
    return 0


def read(path, home, image_mode="auto"):
    """hopen --read PATH. IMAGE_MODE is "auto", "on", or "off"."""
    if not os.path.isfile(path):
        raise core.Fail(f"No file {path}.")
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return print_page(path)
    if os.environ.get("HOPEN_IMAGES") in ("0", "off", "no"):
        image_mode = "off"
    return Reader(path, home, image_mode).run()
