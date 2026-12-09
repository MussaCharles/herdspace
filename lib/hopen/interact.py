"""What the code viewer and the Markdown reader share: copying to the
clipboard, the copy keys, the selection of lines with v, and the selection
with the mouse that copies when the button goes up.

A screen mixes Interact into its Pager and gives the hooks that this module
calls. It says which text a line has (text_at), which line of the file a line
of the screen stands for (source_line), where the text is on the screen
(point and char_at), and how to draw the selection again (forget_rows). The
viewer shows the file as it is, so a line of the screen is a line of the
file. The reader shows rendered Markdown, so a line of the screen has a source
line from the map of the page. Because the code is here once, a new copy
feature or a fix works in both.

This module imports only the standard library, time, cells, and clipboard.
"""
import os
import time

from . import cells, clipboard

MULTI = 0.5  # Clicks at one place within this many seconds make a double or a triple click.
EDGE = 0.05  # While a drag stays past the top or the bottom, the text scrolls one line each this many seconds.
SELECT_KEYS = ("j", "down", "k", "up", " ", "pgdn", "b", "pgup", "d", "u", "g", "G", "home", "end")
COPY_HELP = "Copy: p path, P relative path, l path:line, L relative path:line, y the text of the line"


class Interact:
    yank = False  # y was pressed: the next key says what to copy.
    select = 0  # The line where v started a selection, or 0.
    line = 0  # The chosen line: a click or a jump chooses it, from 1.
    sel = None  # The selection of the mouse: ((line, character), (line, character)), from 0, or None.
    press_at = (0, 0)  # The place of the last press of the left button.
    dragging = False  # The left button is down, and the pointer selects.
    edge = 0  # While a drag stays above (-1) or below (1) the text, the text scrolls.
    last_click = None  # (time, line, character, count) of the last press, for the double and the triple click.

    # The hooks. A screen that uses Interact changes the ones that it needs. ------

    def text_at(self, k):
        """The plain text of line K (from 0), as it shows."""
        raise NotImplementedError

    def source_line(self, k):
        """The line of the file (from 1) that line K (from 0) stands for."""
        return k + 1

    def copy_lines(self, first, last):
        """The text that y copies for the lines FIRST to LAST (from 0, the last one included)."""
        return "\n".join(self.text_at(k) for k in range(first, last + 1))

    def yank_other(self, key, first, last):
        """The copy keys that a screen adds (the lines FIRST to LAST, from 0). Returns True when it handled KEY."""
        return False

    def selection_codes(self, look):
        """(on, off): the codes that show selected text, with the selection
        color of the theme. The auto mode has none: it uses reverse video."""
        from . import mode, pager
        found = mode.palette(look)
        color = found["ui"]["visual"] if found.get("ui") else found.get("row")
        return (cells.bg(color), "\033[49m") if color else (pager.MATCH, pager.NO_MATCH)

    def forget_rows(self, low, high):
        """Draw the lines LOW to HIGH (from 0) again: a screen that keeps its rows drops them."""

    def forget_all_rows(self):
        """Draw every line again."""

    def blocked(self, row):
        """True when a click on the screen row ROW is not on a line of the text."""
        return False

    def press_message(self, k):
        """The message for a click on line K (from 0)."""
        return f"Line {self.source_line(k)}."

    def choose(self, line):
        """Choose LINE (from 1)."""
        self.line = line

    def side_click(self, row, col):
        """A click at the screen position (ROW, COL): True when a pane beside
        the text handled it, so that the text does not."""
        return False

    # Copy --------------------------------------------------------------------

    def shown_path(self, relative):
        """The path of the file for a copy: absolute, or relative to the folder
        where the program runs (the project, when the tree opened it). A file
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

    def source_range(self):
        """The text of the lines of the file for the selected lines: "7", or "7-9"."""
        first, last = self.lines_range()
        a, b = self.source_line(first - 1), self.source_line(last - 1)
        return str(a) if a == b else f"{a}-{b}"

    def yank_key(self, key):
        """The key after y: what to copy."""
        first, last = self.lines_range()
        at = self.source_range()
        if key in ("p", "P"):
            path = self.shown_path(key == "P")
            self.copy(path, f"the path {path}")
        elif key in ("l", "L"):
            ref = f"{self.shown_path(key == 'L')}:{at}"
            self.copy(ref, ref)
        elif key == "y":
            self.copy(self.copy_lines(first - 1, last - 1), f"line {at}" if first == last else f"lines {at}")
            self.select = 0
            self.forget_all_rows()
        elif self.yank_other(key, first - 1, last - 1):
            pass
        elif key != "esc":
            self.message = COPY_HELP

    def start_select(self):
        """v: select lines from the chosen line."""
        self.choose(self.current())
        self.select = self.line
        self.message = "Select lines with j and k. y copies the text, Esc stops."
        self.forget_all_rows()

    def select_key(self, key):
        """A key while v has selected lines: j and k, the page keys, and the
        wheel move the end of the selection. y copies, v and Esc end it."""
        if key in ("v", "esc"):
            self.select = 0
        elif key in SELECT_KEYS:
            page = self.shown()
            step = {"j": 1, "down": 1, "k": -1, "up": -1, " ": page - 2, "pgdn": page - 2,
                    "b": 2 - page, "pgup": 2 - page, "d": page // 2, "u": -(page // 2)}
            if key in ("g", "home"):
                end = 1
            elif key in ("G", "end"):
                end = self.total()
            else:
                end = self.line + step[key]
            self.choose(max(1, min(end, self.total())))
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
        self.forget_all_rows()
        if self.select:
            first, last = self.lines_range()
            self.message = f"Selected {last - first + 1} lines.   y: copy the text   l: copy path:lines   Esc: stop"

    # The mouse selection ------------------------------------------------------

    def set_sel(self, sel):
        """Change the selection of the mouse, and draw the lines of the old and
        the new one again."""
        old, self.sel = self.sel, sel
        if old and sel:
            lines = [old[1][0], sel[1][0], sel[0][0]]
        else:
            lines = [point[0] for point in (old or sel or ())]
        if lines:
            self.forget_rows(min(lines), max(lines))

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
        first, last = self.text_at(l1), self.text_at(l2)
        if l1 == l2:
            text = first[c1:c2 + 1]
        else:
            text = "\n".join([first[c1:]] + [self.text_at(k) for k in range(l1 + 1, l2)] + [last[:c2 + 1]])
        count = l2 - l1 + 1
        if count > 1:
            return text, f"{count} lines"
        return text, "1 character" if len(text) == 1 else f"{len(text)} characters"

    def press(self, row, col):
        """The left button went down. A click in the header opens a folder, a
        click in the text chooses a line and starts a drag. A second click at
        the same place selects a word, and a third one a line."""
        if self.head and row == 1:
            self.click_header(col)
            return
        if self.side_click(row, col):
            return
        found = None if self.blocked(row) else self.point(row, col, False)
        self.set_sel(None)
        self.dragging = False
        if not found:
            return
        k, ci, _ = found
        self.choose(k + 1)
        if self.select:
            self.forget_all_rows()
        self.message = self.press_message(k)
        self.dragging, self.press_at = True, (k, ci)
        when, last, count = time.monotonic(), self.last_click, 1
        if last and last[1:3] == (k, ci) and when - last[0] < MULTI:
            count = last[3] % 3 + 1
        self.last_click = (when, k, ci, count)
        text = self.text_at(k)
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

    def scroll_edge(self):
        """While a drag rests past the top or the bottom: scroll one line, and
        move the end of the selection with it. Returns True when the text moved."""
        before = self.top
        self.scroll(self.edge)
        if self.top != before and self.sel:
            shown = min(self.top + self.shown(), self.total()) - 1
            k = self.top if self.edge < 0 else shown
            self.set_sel((self.sel[0], (k, len(self.text_at(k)) if self.edge > 0 else 0)))
        return self.top != before

    @staticmethod
    def cell_index(text, first, cell):
        """The index of the character of TEXT that is CELL cells after the
        character FIRST (a column left of the text gives FIRST, one past the end gives
        the length of TEXT)."""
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
