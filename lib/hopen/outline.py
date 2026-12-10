"""Go to symbol, and the outline pane: what the code viewer and the Markdown
reader share to move by the symbols of a file (symbols.py).

A screen mixes Navigate into its Pager and gives the hooks:

- symbol_entries(): the symbols as (line, name, kind, level, container), with
  line from 0 in the lines of the screen. The viewer gets them from its scan,
  and the reader from the headings of the page.
- go_symbol(line): show that line.

Navigate then handles the picker that gs opens: a list that filters while you
type. The outline pane (the viewer only) uses pane_rows() to draw a column of
symbols with the current one marked.

This module imports only cells and ui at the start, and mode and icons only
when a list opens, so that the code viewer starts fast.
"""
from . import cells, ui

PICK_ROWS = 14  # The picker shows at most this many symbols.
PICK_WIDTH = 72
PANE_MIN_COLS = 70  # The outline pane needs a window at least this wide.
GLYPHS = {}
_KINDS = None


def kinds():
    """symbols.KINDS, loaded when first needed."""
    global _KINDS
    if _KINDS is None:
        from . import symbols
        _KINDS = symbols.KINDS
    return _KINDS


def rank(needle, text):
    """How well the letters of NEEDLE match TEXT: lower is better, None for no
    match. A match of the whole word at the start comes first, then a
    substring, then the letters in order. The case is ignored."""
    hay, want = text.lower(), needle.lower()
    at = hay.find(want)
    if at >= 0:
        return (0 if at == 0 else 1, at, len(text))
    pos = -1
    start = None
    for char in want:
        pos = hay.find(char, pos + 1)
        if pos < 0:
            return None
        if start is None:
            start = pos
    return (2, pos - start, len(text))


def choose(entries, needle):
    """The indexes of ENTRIES that match NEEDLE, best first, then in the order
    of the file. An empty NEEDLE gives all of them."""
    if not needle:
        return list(range(len(entries)))
    found = []
    for n, entry in enumerate(entries):
        score = rank(needle, entry[1])
        if score is not None:
            found.append((score, entry[0], n))
    found.sort()
    return [n for _, _, n in found]


def glyph_of(kind, plain):
    """(text, style) that stands for KIND: a Nerd Font glyph, or a letter when
    the icons are off (PLAIN)."""
    glyph, letter, style = kinds().get(kind, ("", "?", "var"))
    return (letter if plain else glyph), style


class Picker:
    """The list of the symbols that gs opens: a filter line and the rows that
    match it."""

    def __init__(self, entries, current, plain):
        self.entries = entries
        self.plain = plain
        self.text = ""
        self.found = choose(entries, "")
        self.index = 0
        if current >= 0:
            for n, entry in enumerate(entries):
                if entry[0] >= current:
                    self.index = n
                    break
            else:
                self.index = len(entries) - 1
            self.index = max(0, self.index)
        self.first = 0

    def key(self, key):
        """Act on KEY. Returns ("go", line), "close", or None."""
        if key in ("esc", "\x03", "\x07"):
            return "close"
        if key in ("\r", "\n"):
            if not self.found:
                return "close"
            return ("go", self.entries[self.found[self.index]][0])
        if key in ("down", "\x0e", "\x0a"):
            self.move(1)
        elif key in ("up", "\x10", "\x0b"):
            self.move(-1)
        elif key == "pgdn":
            self.move(PICK_ROWS - 1)
        elif key == "pgup":
            self.move(1 - PICK_ROWS)
        elif key in ("\x7f", "\b"):
            self.change(self.text[:-1])
        elif key == "\x15":
            self.change("")
        elif isinstance(key, str) and len(key) == 1 and key.isprintable():
            self.change(self.text + key)
        return None

    def move(self, step):
        if self.found:
            self.index = max(0, min(len(self.found) - 1, self.index + step))

    def change(self, text):
        self.text = text
        self.found = choose(self.entries, text)
        self.index = 0
        self.first = 0

    def draw(self, cols, rows, head, codes):
        """The picker as terminal text, over the screen. HEAD is the number of
        rows of the header, CODES the syntax color codes."""
        width = max(20, min(PICK_WIDTH, cols - 4))
        left = max(1, (cols - width) // 2 + 1)
        room = max(1, min(PICK_ROWS, rows - head - 6))
        if self.index < self.first:
            self.first = self.index
        elif self.index >= self.first + room:
            self.first = self.index - room + 1
        back = cells.bg(ui.UI_ROW) + ui.sgr(ui.UI_FG)
        dim = ui.sgr(ui.UI_DIM)
        top = head + 2
        out = []
        count = f" {len(self.found)}/{len(self.entries)}"
        title = "Go to symbol: " + self.text
        room_text = max(0, width - 2 - cells.width_of(count))
        shown = cells.cut(title, room_text)
        out.append(f"\033[{top};{left}H" + back + cells.BOLD + " " + shown
                   + " " * max(0, room_text - cells.width_of(shown) + 1) + dim + cells.RESET + back + dim + count + " " + cells.RESET)
        cursor_col = left + 1 + cells.width_of(shown)
        if not self.found:
            out.append(f"\033[{top + 1};{left}H" + back + dim + " No symbol matches." + " " * (width - 19) + cells.RESET)
            return "".join(out) + f"\033[{top};{cursor_col}H\033[?25h"
        for y in range(room):
            at = self.first + y
            if at >= len(self.found):
                break
            line, name, kind, level, container = self.entries[self.found[at]]
            glyph, style = glyph_of(kind, self.plain)
            number = f" {line + 1}"
            room_name = width - 5 - cells.width_of(number)
            label = cells.cut(name, room_name)
            tail = ""
            spare = room_name - cells.width_of(label) - 2
            if container and spare > 3:
                tail = "  " + cells.cut(container, spare - 2)
            pad = " " * max(0, room_name - cells.width_of(label) - cells.width_of(tail))
            marker = "\033[7m" if at == self.index else ""
            out.append(f"\033[{top + 1 + y};{left}H" + back + marker + " " + codes.get(style, "") + glyph + cells.RESET + back + marker
                       + " " + label + dim + tail + cells.RESET + back + marker + pad + dim + number + " " + cells.RESET)
        return "".join(out) + f"\033[{top};{cursor_col}H\033[?25h"


class Navigate:
    """The symbols of a screen: gs, the picker, and the top level moves."""

    picker = None  # The Picker while it is open.
    kind_codes = None

    # The hooks. --------------------------------------------------------------

    def symbol_entries(self):
        """The symbols as (line, name, kind, level, container)."""
        return []

    def go_symbol(self, line):
        """Show the line LINE (from 0)."""
        raise NotImplementedError

    def symbol_here(self):
        """The line (from 0) where the person is: the symbol before it is the
        current one."""
        return self.top

    # What they share. --------------------------------------------------------

    def plain_glyphs(self):
        from . import icons
        return not icons.enabled(self.home)

    def style_codes(self):
        """The color code of each syntax style of the look."""
        if self.kind_codes is None:
            from . import mode
            self.kind_codes = {style: ui.sgr(color) for style, color in mode.syntax_colors(self.look or "dark").items()}
        return self.kind_codes

    def open_symbols(self):
        """gs: open the picker."""
        entries = self.symbol_entries()
        if not entries:
            self.message = self.no_symbols()
            return
        self.picker = Picker(entries, self.symbol_here(), self.plain_glyphs())

    def no_symbols(self):
        return "No symbols found in this file."

    def picker_key(self, key):
        """A key while the picker is open. Always handled."""
        if isinstance(key, tuple):
            return
        done = self.picker.key(key)
        if done is None:
            return
        self.picker = None
        self.write("\033[?25l")
        if isinstance(done, tuple):
            self.go_symbol(done[1])

    def picker_over(self):
        """The picker as text for the end of a frame, or ""."""
        if not self.picker:
            return ""
        return self.picker.draw(self.cols, self.rows, self.head, self.style_codes())


def pane_rows(entries, current, selected, width, height, first, codes, plain, level_step=2):
    """The rows of the outline pane: a list of (text, plain width) of WIDTH
    cells for each of HEIGHT rows, from the entry FIRST. CURRENT is the index
    of the current symbol and SELECTED the one of the pane cursor (or -1).
    Returns (rows, first) with FIRST moved so that the marked entry shows."""
    mark = selected if selected >= 0 else current
    if mark >= 0:
        if mark < first:
            first = mark
        elif mark >= first + height:
            first = mark - height + 1
    first = max(0, min(first, max(0, len(entries) - height)))
    rows = []
    for y in range(height):
        at = first + y
        if at >= len(entries):
            rows.append(" " * width)
            continue
        line, name, kind, level, _ = entries[at]
        glyph, style = glyph_of(kind, plain)
        indent = " " * min(level * level_step, max(0, width // 2))
        label = cells.cut(name, max(0, width - 3 - len(indent)))
        used = len(indent) + 2 + cells.width_of(label)
        pad = " " * max(0, width - 1 - used)
        text = indent + codes.get(style, "") + glyph + cells.RESET + " " + label + pad
        if at == selected:
            text = "\033[7m" + text + cells.RESET
        elif at == current:
            text = cells.BOLD + text + cells.RESET
        rows.append(" " + text)
    return rows, first


def help_layout(count, cols, rows, head):
    """How the help box lays out COUNT keys in a window of COLS by ROWS, with
    HEAD rows above it. Returns (columns, rows in a column, pages). A window
    of 80 columns or more has two columns, and a narrower one has one. A window
    that is too short for every key has more than one page."""
    columns = 2 if cols >= 80 else 1
    fit = max(1, rows - head - 4)
    per = max(1, min(-(-count // columns), fit))
    pages = max(1, -(-count // (per * columns)))
    return columns, per, pages


def help_box(keys, cols, rows, head, codes_key, codes_text, page=0):
    """The help as terminal text: a box over the screen with one line for each
    of KEYS, a list of (keys, what they do). It has two columns in a window of
    80 columns or more. When the keys do not fit, it has pages, and PAGE (from
    0) is the one to show. CODES_KEY and CODES_TEXT are the color codes of the
    two parts."""
    columns, per, pages = help_layout(len(keys), cols, rows, head)
    wide = columns == 2
    width = min(cols - 2, 100 if cols >= 96 else (cols - 2 if wide else 52))
    page = max(0, min(page, pages - 1))
    shown = keys[page * per * columns:(page + 1) * per * columns]
    left = max(1, (cols - width) // 2 + 1)
    back = cells.bg(ui.UI_ROW) + ui.sgr(ui.UI_FG)
    inner = width - 2
    column = inner // 2 if wide else inner
    keep = max(11, min(max(cells.width_of(k) for k, _ in keys) if keys else 0, column // 2))  # The width of the key column.
    title = "Keys" if pages == 1 else f"Keys, page {page + 1} of {pages}"
    out = [f"\033[{head + 2};{left}H" + back + cells.BOLD + " " + title.ljust(inner) + " " + cells.RESET]
    for y in range(per):
        line = ""
        for part in (0, 1) if wide else (0,):
            at = y + part * per
            if at < len(shown):
                key, what = shown[at]
                text = cells.cut(what, max(0, column - keep - 2))
                cell = (codes_key + cells.cut(key, keep) + " " * max(0, keep - cells.width_of(key)) + cells.RESET + back
                        + " " + codes_text + text + cells.RESET + back)
                line += cell + " " * max(0, column - keep - 1 - cells.width_of(text))
            else:
                line += " " * column
        line += " " * max(0, inner - cells.width_of(line))
        out.append(f"\033[{head + 3 + y};{left}H" + back + " " + line + " " + cells.RESET)
    note = "Any key closes this help." if pages == 1 else "Space: next page  b: back  other key: close"
    note = cells.cut(" " + note, width)
    out.append(f"\033[{head + 3 + per};{left}H" + back + ui.sgr(ui.UI_DIM) + note + " " * max(0, width - cells.width_of(note))
               + cells.RESET)
    return "".join(out)
