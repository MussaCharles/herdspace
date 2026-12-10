"""The pager that the Markdown reader (hopen --read) and the code viewer
(hopen --view) share: the terminal, the keys and the mouse, the scroll and the
smooth wheel scroll, the search, the question on the status line, the status
line, and the saved settings.

A pager shows lines from self.top. A subclass says how many lines there are
(total), draws a frame (draw), and acts on its own keys (handle). The loop
draws at most one frame in FRAME seconds, so that many wheel events or keys
make one frame.

This module imports only cells and ui of hopen, so that the code viewer
starts fast.
"""
import errno
import fcntl
import json
import os
import re
import select
import signal
import struct
import termios
import time
import tty

from . import cells, ui

CSI = re.compile(r"\033\[([<?]?)([0-9;:]*)([@-~])")
BACKGROUND = re.compile(r"\033\]11;rgb:([0-9a-fA-F]{1,4})/([0-9a-fA-F]{1,4})/([0-9a-fA-F]{1,4})")
FRAME = 1 / 60  # The pager draws at most one frame in this many seconds.
GLIDE = 0.5  # In each frame, a wheel scroll moves this share of the rows that are left, and at least one row.
WHEEL = 3  # The rows of one step of the wheel.
MATCH = "\033[7m"
NO_MATCH = "\033[27m"
NOW = "\033[7;1;4m"  # The match that n and N went to: reverse, bold, and underlined.
NO_NOW = "\033[27;22;24m"
# The terminal modes of the pager: the other screen, no cursor, and the mouse
# with clicks, drags, and the wheel (SGR 1006).
ENTER = "\033[?1049h\033[?25l\033[?1000h\033[?1002h\033[?1006h\033[2J"
FOCUS_ON, FOCUS_OFF = "\033[?1004h", "\033[?1004l"  # Focus reporting: the terminal sends ESC [ I and ESC [ O.
LEAVE = "\033[?1002l\033[?1000l\033[?1006l\033[?25h\033[?1049l"


FRAME_MIN = (8, 24)  # The rows and columns that a pane needs for the frame of the lazygit look.
POSITION = re.compile(r"\033\[(\d+);(\d+)H")
SYNC_END = "\033[?2026l"


def terminal_size(fd):
    """(rows, cols, cell) of the terminal. CELL is the size of a cell in
    pixels, or None."""
    try:
        rows, cols, xpx, ypx = struct.unpack("HHHH", fcntl.ioctl(fd, termios.TIOCGWINSZ, b"\0" * 8))
    except OSError:
        return 24, 80, None
    cell = (xpx / cols, ypx / rows) if xpx and ypx and cols and rows else None
    return rows or 24, cols or 80, cell


def mark(line, spans, current=None, on=MATCH, off=NO_MATCH, now=NOW, no_now=NO_NOW):
    """LINE with the plain-text SPANS (start, end) in reverse video, or in the
    codes ON and OFF. The span CURRENT, one of SPANS, is also bold and
    underlined, or in the codes NOW and NO_NOW."""
    if not spans:
        return line
    starts = {s: (now if (s, e) == current else on) for s, e in spans}
    ends = {e for _, e in spans}
    out, i, j, inside = [], 0, 0, ""
    while j < len(line):
        code = cells.CODES.match(line, j)
        if code:
            out.append(code.group(0))
            if inside:
                out.append(inside)
            j = code.end()
            continue
        if i in ends and inside:
            out.append(no_now if inside == now else off)
            inside = ""
        if i in starts:
            out.append(starts[i])
            inside = starts[i]
        out.append(line[j])
        i += 1
        j += 1
    if inside:
        out.append(no_now if inside == now else off)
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
        if needle not in hay:
            continue
        start = hay.find(needle)
        while start >= 0:
            found.append((n, start, start + len(needle)))
            start = hay.find(needle, start + max(1, len(needle)))
    return found


def keys_of(data):
    """Split the bytes that the terminal sent into keys. A key is a character,
    or a name such as "up", "pgdn", or ("wheel", 3), ("hwheel", 3), or a mouse
    key: ("click", row, col), ("drag", row, col), or ("release", row, col).
    The answer of the terminal about its background color is the key
    ("bg", "#rrggbb"). Other answers of the terminal are left out."""
    text = data.decode("utf-8", "replace")
    keys, i = [], 0
    names = {"A": "up", "B": "down", "C": "right", "D": "left", "H": "home", "F": "end"}
    tilde = {"1": "home", "4": "end", "5": "pgup", "6": "pgdn", "7": "home", "8": "end", "11": "f1"}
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
            reply = BACKGROUND.match(text, i)
            if reply:
                # Each part has 1 to 4 hex digits: scale it to 8 bits.
                keys.append(("bg", "#" + "".join("%02x" % (int(h, 16) * 255 // (16 ** len(h) - 1))
                                                 for h in reply.groups())))
            i = min(stops) if stops else len(text)
            continue
        if text.startswith("\033O", i) and i + 2 < len(text):
            keys.append({"P": "f1"}.get(text[i + 2]) or names.get(text[i + 2], ""))
            i += 3
            continue
        csi = CSI.match(text, i)
        if csi:
            lead, params, final = csi.groups()
            i = csi.end()
            if lead == "<" and final in "Mm":
                button, col, row = (int(p) for p in params.split(";")[:3])
                if button == 64:
                    keys.append(("wheel", -WHEEL))
                elif button == 65:
                    keys.append(("wheel", WHEEL))
                elif button in (66, 68):  # The wheel to the left, or Shift with the wheel up.
                    keys.append(("hwheel", -WHEEL))
                elif button in (67, 69):
                    keys.append(("hwheel", WHEEL))
                elif button == 0 and final == "M":
                    keys.append(("click", row, col))
                elif button == 32 and final == "M":
                    keys.append(("drag", row, col))
                elif button == 0 and final == "m":
                    keys.append(("release", row, col))
                elif button == 128 and final == "M":
                    keys.append("back")  # The back button on the side of a mouse.
                elif button == 129 and final == "M":
                    keys.append("forward")
            elif lead == "" and final in "CD" and params.endswith(";3"):
                keys.append("back" if final == "D" else "forward")  # Alt+Left, Alt+Right.
            elif lead == "" and final in names:
                keys.append(names[final])
            elif lead == "" and final == "~":
                keys.append(tilde.get(params.split(";")[0], ""))
            elif lead == "" and final == "Z":
                keys.append("backtab")
            elif lead == "" and params == "" and final in "IO":
                keys.append("focusin" if final == "I" else "focusout")  # Only a screen that asked for mode 1004.
            continue
        if text.startswith("\033b", i) or text.startswith("\033f", i):
            keys.append("back" if text[i + 1] == "b" else "forward")  # Alt+Left, Alt+Right on a Mac.
            i += 2
            continue
        keys.append("esc")
        i += 1
    return [key for key in keys if key]


class Pager:
    """The shared part of the reader and the viewer. A subclass sets
    self.rows, self.cols, and self.height (the rows of the text) in its
    layout, and defines total(), draw(), and handle(key)."""

    head = 0  # The rows of the header at the top (crumbs.py): 0 or 1. The text starts below them.
    crumbs = None  # The header of the path, or None.
    past = 0  # Empty rows that can show under the last line (scrollpast.py).
    helping = False  # True while the box of the keys shows. Space and b change its page, and any other key closes it.
    help_page = 0  # The page of the help box that shows, from 0.
    HELP = ()  # The keys of the help box: a tuple of (keys, what they do).

    def __init__(self, state_dir, fd_in=0, fd_out=1, pipe=None):
        self.state_dir = state_dir
        self.fd_in, self.fd_out = fd_in, fd_out
        self.rows, self.cols, self.height = 24, 80, 23
        self.top = 0
        self.target = None  # The line that a wheel scroll moves to, one frame at a time.
        self.query, self.matches = "", []
        self.message = ""
        self.pending = []
        # PIPE is the wake pipe of an earlier pager that this one replaces in the same terminal.
        self.wake_r, self.wake_w = pipe or os.pipe()
        self.settings = self.load_settings()
        self.watch = None

    # Output ----------------------------------------------------------------

    @property
    def canvas(self):
        """(background code, text color code) that this screen paints over
        every cell (the Neovim style, or the setting of the background), or
        ("", "") for the colors of the terminal."""
        if not self.look:
            return "", ""
        from . import mode
        return mode.canvas(self.look)

    # The frame of the lazygit look ---------------------------------------------
    #
    # In the lazygit look (ui.FRAME), a screen draws a rounded border around
    # itself, with its title in the top border and its place in the bottom
    # border. The border takes one row and one column on each side, so a
    # screen measures itself with measure(), which takes them away, and write()
    # moves each cursor position by one row and one column and draws the border
    # again after the text. The screen does not know about the frame. The
    # border is green and bold while the pane has the focus (the terminal
    # reports it, mode 1004), and dim else. A pane that is too small has none.

    framed = True  # False for a screen that is a menu, not a pane.
    frame = False  # True while this screen draws the frame.
    focused = True  # The pane has the focus. A pane starts with it.
    reports_focus = False  # The screen handles the keys focusin and focusout itself.
    side_cache = None

    def fit(self, rows, cols, cell=None):
        """(rows, cols, cell) for the text of this screen, from the size of the
        terminal: less the frame, when the lazygit look is on."""
        self.frame = ui.FRAME and self.framed and rows >= FRAME_MIN[0] and cols >= FRAME_MIN[1]
        return (rows - 2, cols - 2, cell) if self.frame else (rows, cols, cell)

    def frame_title(self):
        """The title in the top border."""
        return ""

    def frame_hint(self):
        """The text at the right of the bottom border: the place, for example
        "3 of 40"."""
        total = self.total()
        return f"{min(self.top + 1, total)} of {total}" if total else ""

    def border(self):
        """The codes that draw the border, and put the cursor back."""
        rows, cols = self.rows + 2, self.cols + 2
        color = (cells.BOLD + ui.sgr(ui.UI_FOCUS)) if self.focused else ui.sgr(ui.UI_DIM)
        title = cells.cut(cells.CONTROL.sub("?", self.frame_title()), max(1, cols - 8))
        title = f" {title} " if title else ""
        hint = cells.cut(cells.CONTROL.sub("?", self.frame_hint()), max(1, cols - 8))
        hint = f" {hint} " if hint else ""
        top = "\u256d\u2500" + title + "\u2500" * max(0, cols - 3 - cells.width_of(title)) + "\u256e"
        bottom = ("\u2570" + "\u2500" * max(0, cols - 3 - cells.width_of(hint)) + hint + "\u2500\u256f")
        key = (rows, cols)
        if not self.side_cache or self.side_cache[0] != key:
            self.side_cache = (key, "".join(f"\033[{r};1H\u2502\033[{r};{cols}H\u2502" for r in range(2, rows)))
        return ("\0337" + color + "\033[1;1H" + top + f"\033[{rows};1H" + bottom + self.side_cache[1]
                + cells.RESET + "\0338")

    def framed_text(self, text):
        """TEXT for the screen, in the frame: each cursor position moves by one
        row and one column, and the border is drawn again at the end, before the
        end of a synchronized update."""
        if not POSITION.search(text):
            return text
        text = POSITION.sub(lambda m: "\033[%d;%dH" % (int(m.group(1)) + 1, int(m.group(2)) + 1), text)
        border = self.border()
        code, fore = self.canvas
        if code:
            border = cells.paint(border, code, fore)
        if text.endswith(SYNC_END):
            return text[:-len(SYNC_END)] + border + SYNC_END
        return text + border

    def inside(self, keys):
        """The keys with the mouse places of the pane: a click, a drag, or a
        release on the border is dropped, and a place inside goes one row and
        one column up and left."""
        out = []
        for key in keys:
            if isinstance(key, tuple) and key[0] in ("click", "drag", "release"):
                row, col = key[1] - 1, key[2] - 1
                if not (1 <= row <= self.rows and 1 <= col <= self.cols):
                    continue
                key = (key[0], row, col)
            out.append(key)
        return out

    def write(self, text):
        """Write TEXT to the terminal. With a painted background, each reset,
        each erase, and each end of a background color goes back to the
        background of the screen, so that no cell keeps the color of the
        terminal."""
        code, fore = self.canvas
        if code:
            text = cells.paint(text, code, fore)
        if self.frame:
            text = self.framed_text(text)
        self.send(text)

    def send(self, text):
        """Write TEXT to the terminal as it is."""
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

    def help_keys(self):
        """The keys that the help box lists."""
        return self.HELP

    def help_over(self):
        """The help box at the end of a frame, or "" when it is closed."""
        if not self.helping:
            return ""
        from . import outline
        return outline.help_box(self.help_keys(), self.cols, self.rows, self.head,
                                cells.BOLD + ui.sgr(ui.UI_ACCENT), ui.sgr(ui.UI_FG), self.help_page)

    def help_key(self, key):
        """A key while the help box shows. When the keys fill more than one
        page, Space, PageDown, and the right arrow show the next page, and b,
        PageUp, and the left arrow the page before. Any other key closes the box.
        Returns True: the key is used."""
        from . import outline
        pages = outline.help_layout(len(self.help_keys()), self.cols, self.rows, self.head)[2]
        if pages > 1 and key in (" ", "pgdn", "right"):
            self.help_page = (self.help_page + 1) % pages
        elif pages > 1 and key in ("b", "pgup", "left"):
            self.help_page = (self.help_page - 1) % pages
        else:
            self.helping, self.help_page = False, 0
        return True

    def status_bar(self, left, middle, right):
        """The status line: LEFT in the accent color, MIDDLE dim, and RIGHT at
        the right end, cut to fit."""
        right = cells.cut(right, max(0, self.cols - cells.width_of(left) - len(middle) - 2))
        gap = max(0, self.cols - cells.width_of(left + middle + right) - 1)
        return (f"\033[{self.rows};1H\033[2K" + cells.bg(ui.status_bg()) + cells.BOLD + ui.sgr(ui.UI_ACCENT) + left
                + cells.RESET + cells.bg(ui.status_bg()) + ui.sgr(ui.UI_DIM) + middle + " " * gap
                + ui.sgr(ui.UI_FG) + right + " " + cells.RESET)

    def click_header(self, col):
        """A click at column COL of the header: a folder part shows that
        folder in the folder view."""
        path = self.crumbs.folder_at(col) if self.crumbs else ""
        if path:
            self.show_folder(path)

    def show_folder(self, path):
        """Show the folder PATH in the folder view, in this terminal. The
        person comes back here with q."""
        from . import folder
        try:
            view = folder.FolderView(path, self.home, self.fd_in, self.fd_out, look=self.look or "dark")
        except OSError as error:
            self.message = f"Cannot read {os.path.basename(path)}: {error.strerror}."
            return
        view.saved = getattr(self, "saved", None)
        self.nest(view)
        self.layout()

    def nest(self, view, *args):
        """Run VIEW (another Pager) in this terminal until it returns. A resize
        goes to VIEW while it runs."""
        previous = signal.signal(signal.SIGWINCH, lambda *_: view.wake(b"r"))
        try:
            view.run_inside(*args)
        finally:
            signal.signal(signal.SIGWINCH, previous)
            view.close()

    # Settings ----------------------------------------------------------------

    def load_settings(self):
        try:
            with open(os.path.join(self.state_dir, "settings.json"), encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def save_settings(self):
        try:
            os.makedirs(self.state_dir, exist_ok=True)
            path = os.path.join(self.state_dir, "settings.json")
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(self.settings, f)
            os.replace(path + ".tmp", path)
        except OSError:
            pass

    def keep(self, key, value, most):
        """Keep VALUE for KEY in the dict "places" of the settings, as the
        newest of at most MOST entries, and save the settings."""
        places = self.settings.get("places")
        places = places if isinstance(places, dict) else {}
        places.pop(key, None)
        places[key] = value
        while len(places) > most:
            places.pop(next(iter(places)))
        self.settings["places"] = places
        self.save_settings()

    # Moves ---------------------------------------------------------------------

    def total(self):
        """The number of lines."""
        raise NotImplementedError

    def shown(self):
        """The number of lines of text that the screen holds from the top. A
        subclass that draws more rows than lines (the deleted lines of git)
        gives fewer."""
        return self.height

    def page_size(self):
        """The lines that a page key moves: the lines that have a row."""
        return self.shown()

    def bottom(self):
        """The largest top. PAST empty rows show under the last line, but a
        text that fits the screen does not scroll."""
        fit = self.total() - self.height
        return fit + min(self.past, self.height - 1) if fit > 0 and self.height > 1 else max(0, fit)

    def scroll(self, lines):
        self.top = max(0, min(self.top + lines, self.bottom()))

    def glide(self, lines):
        """Start a wheel scroll of LINES. The text moves in the next frames."""
        start = self.top if self.target is None else self.target
        self.target = max(0, min(start + lines, self.bottom()))

    def moving(self):
        return self.target is not None and self.target != self.top

    def step(self):
        """Move the text one frame toward the target of the wheel: a large
        share of the rows that are left, so that a fast scroll keeps up, and
        then smaller steps, so that it stops softly."""
        if not self.moving():
            self.target = None
            return
        left = self.target - self.top
        move = max(1, int(abs(left) * GLIDE + 0.5))
        self.top += move if left > 0 else -move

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

    def move_key(self, key):
        """Act on a key that moves the text: j k, space b, d u, g G, and the
        arrows. Returns False for another key."""
        page = max(1, self.page_size() - 2)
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
        else:
            return False
        return True

    def ask(self, prompt, change=None):
        """Read a line of text on the status line. None on Esc. CHANGE(text),
        when given, runs after each change of the text, and then the screen is
        drawn again, so that a search can show its matches while you type."""
        text, shown = "", None
        while True:
            if change and text != shown:
                shown = text
                change(text)
                self.draw()
            self.write(f"\033[{self.rows};1H\033[2K" + cells.bg(ui.status_bg()) + ui.sgr(ui.UI_FG) + prompt + text
                       + " " * max(0, self.cols - len(prompt) - cells.width_of(text)) + cells.RESET
                       + f"\033[{self.rows};{len(prompt) + cells.width_of(text) + 1}H\033[?25h")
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

    def wake(self, mark):
        """Wake the loop from another thread or a signal. MARK is one byte that
        read_keys turns into a key with the name of WAKE_KEYS."""
        try:
            os.write(self.wake_w, mark)
        except OSError:
            pass

    WAKE_KEYS = ((b"r", "resize"),)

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
                woke = os.read(self.wake_r, 4096)
                return [name for mark, name in self.WAKE_KEYS if mark in woke]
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
            keys = keys_of(data)
            return self.inside(keys) if self.frame else keys

    # The terminal and the loop -------------------------------------------------

    def enter(self):
        """Raw keys, the other screen, no cursor, and the mouse."""
        self.saved = termios.tcgetattr(self.fd_in)
        tty.setraw(self.fd_in)
        self.write(ENTER + (FOCUS_ON if ui.FRAME and self.framed else ""))

    def leave(self):
        self.send(cells.RESET + (FOCUS_OFF if ui.FRAME and self.framed else "") + LEAVE)  # The colors of the terminal come back.
        termios.tcsetattr(self.fd_in, termios.TCSADRAIN, self.saved)

    def close(self):
        """Close the pipe that wakes the loop, when the pager ends and the
        process goes on, as when the folder list shows a file."""
        for fd in (self.wake_r, self.wake_w):
            try:
                os.close(fd)
            except OSError:
                pass

    def idle_timeout(self):
        """The seconds to wait for a key when no frame is due."""
        return 1.0

    def idle(self):
        """Work while no key comes, for example a check if the file changed.
        Returns True when the screen needs a new frame."""
        return False

    def event(self, key):
        """Act on KEY. Returns False to quit, None when the key needs no new
        frame, else True."""
        return self.handle(key)

    # The look ------------------------------------------------------------------

    home = ""  # A subclass that follows the theme sets home and look.
    look = ""

    def apply_look(self, look):
        """Use the colors of the look LOOK, and forget what was drawn with the
        old ones. A subclass that has colors of its own does this."""
        self.look = look

    def watch_start(self):
        """After the first frame: start to watch for a new look. The screen
        has no look to watch (look is empty) in the tests and in a pager that
        does not follow the theme."""
        if not self.look:
            return
        from . import mode
        self.watch = mode.Watch(self.home, self.look)
        self.watch.start(self.write, time.monotonic())

    def watch_poll(self):
        """While idle: True when the look changed and the screen needs a frame."""
        if self.watch is None:
            return False
        found = self.watch.poll(self.write, time.monotonic())
        if found is None:
            return False
        self.apply_look(found)
        return True

    def watch_reply(self, color):
        """The terminal told its background COLOR. True when the look changed."""
        if self.watch is None:
            return False
        found = self.watch.reply(color)
        if found is None:
            return False
        self.apply_look(found)
        return True

    def loop(self):
        """Read keys and draw frames until a key quits."""
        self.draw()
        self.watch_start()
        last, dirty = time.monotonic(), False
        while True:
            due = self.moving() or dirty
            if due:
                timeout = max(0.0, last + FRAME - time.monotonic())
            else:
                timeout = self.idle_timeout()
            key = self.next_key(timeout)
            if key is None:
                if due:
                    # Draw a frame at a steady rate. The keys that came since
                    # the last frame are all in it.
                    self.step()
                    self.draw()
                    last, dirty = time.monotonic(), False
                else:
                    # Both checks run, also when the first one found a change.
                    changed, looked = self.idle(), self.watch_poll()
                    if changed or looked:
                        self.draw()
                        last = time.monotonic()
                continue
            if isinstance(key, tuple) and key[0] == "bg":
                if self.watch_reply(key[1]):
                    dirty = True
                continue
            if key in ("focusin", "focusout"):
                if self.frame and (key == "focusin") != self.focused:
                    self.focused = key == "focusin"
                    dirty = True
                if not self.reports_focus:
                    continue
            result = self.event(key)
            if result is False:
                return
            if result is not None:
                dirty = True
