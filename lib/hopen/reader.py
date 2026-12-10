"""hopen --read FILE: read a Markdown file, rendered, in the terminal.

The reader shows the file with colors, a table of contents on the left, and
the images of the file. It is a viewer: it never changes the file. Press e to
open the file in the editor. The reader loads the file again when it changes,
so that you can read the file while an agent writes it.

When the output is not a terminal, the reader prints the rendered text and
exits, as cat does.
"""
import base64
import hashlib
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import time
import urllib.parse

from . import core, crumbs, editor, icons, images, markdown, mode, outline, paint, pager, panes, reveal, scrollpast, ui
from .gitmarks import GLYPHS, MARK_STYLES, git_marks
from .interact import EDGE, Interact
from .pager import MATCH, NO_MATCH, find, keys_of, mark, terminal_size  # noqa: F401  (used as reader.X)

HELP = (("j k", "line down, up"), ("space b", "page down, up"), ("d u", "half page down, up"), ("g G", "top, end"),
        ("/", "search"), ("n N", "next, previous match"), ("Esc", "clear the search"),
        ("] [", "next, previous heading"), ("gs", "go to a heading"), ("t", "show or hide the contents"),
        ("h Tab", "go to the contents"), ("< >", "contents width"),
        ("w", "text width: narrow or full"), ("+ -", "image size"), ("o", "open a link (type its label)"),
        ("yp yl yy ys", "copy path, path:line, text, source"), ("v", "select lines"),
        ("drag", "copy (Shift: terminal)"), ("m", "the Markdown source"),
        ("Alt+Left", "back (Backspace too)"), ("Alt+Right", "forward"), ("click path", "a folder of the path: show it"),
        ("e", "edit"), ("r", "load again"), ("q", "quit"), ("F1 ?", "this help"))
HINTS = "asdfghjklqwertyuiopzxcvbnm"  # The labels of the links on the screen, after o.
IMAGE_SHARE = 0.6  # An image takes at most this share of the height of the screen.
# The steps of + and -: each scales the size of the images and their height
# limit, so that a big diagram can be taller than the screen.
ZOOMS = [0.5, 0.75, 1, 1.5, 2, 3, 4]
CELL = (10, 21)  # The size of a cell in pixels when the terminal does not say it.
TEXT_WIDTH = 100  # The width of the text after w, for long lines that are easy to read.
SIDE_MIN = 14  # The narrowest contents.
SIDE_STEP = 4  # < and > change the width of the contents by this many cells.
SIDE_ROWS = 2  # The title of the contents and its line.
PLACES = 200  # The reader keeps the place of this many files.
AHEAD = 2  # The reader sends the images this many screens above and below to the terminal ahead of the scroll.
HIDE, SHOW = "«", "»"  # The arrows at the bottom that hide and show the contents, as in the sidebar of Herdr.
KEEP_DAYS = 30  # The reader removes its image copies and diagrams after this many days.
MERMAID_TIME = 60  # mmdc stops after this many seconds.
# The theme and background of mmdc for each mode of herdspace mode. In auto,
# the pane can be light or dark, so a diagram is a light card on white.
MERMAID_LOOK = {"dark": ("dark", "transparent"), "light": ("default", "transparent"), "auto": ("default", "white")}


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


FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


def heading_at(text, line, headings):
    """The index in HEADINGS of the heading that holds LINE of the source
    TEXT, or None. HEADINGS are the (level, title, line) of the rendered page.
    The headings of the source are counted outside code blocks."""
    titles, fence = [], ""
    for number, source in enumerate(text.split("\n"), 1):
        if number > line:
            break
        opened = FENCE.match(source)
        if fence:
            if opened and opened.group(1)[0] == fence[0] and len(opened.group(1)) >= len(fence):
                fence = ""
            continue
        if opened:
            fence = opened.group(1)
            continue
        match = markdown.HEADING.match(source)
        if match:
            titles.append(markdown.plain_text(markdown.inline(match.group(2) or "")).strip())
    if not titles or not headings:
        return None
    count = titles.count(titles[-1])
    for n, (_, title, _) in enumerate(headings):
        if title.strip() == titles[-1]:
            count -= 1
            if count == 0:
                return n
    return min(len(titles), len(headings)) - 1


def slug(title):
    """The anchor of a heading, as GitHub makes it: lower case, no
    punctuation, and a dash for each space."""
    title = markdown.CODES.sub("", title).strip().lower()
    return re.sub(r"[^\w\- ]", "", title).replace(" ", "-")


class Reader(Interact, outline.Navigate, pager.Pager):
    HELP = HELP  # The keys of the help box (the module constant).
    WAKE_KEYS = ((b"r", "resize"), (b"d", "diagram"), (b"i", "image"), (b"g", "git"))
    reports_focus = True

    def __init__(self, path, home, image_mode="auto", fd_in=0, fd_out=1, line="", query=""):
        super().__init__(os.path.join(home or "/tmp", ".cache", "herdspace", "reader"), fd_in, fd_out)
        self.path, self.home = path, home
        self.look = mode.look(home)
        self.crumbs = crumbs.for_path(path, home)  # The header with the path, or None when it is off.
        self.folder = os.path.dirname(os.path.abspath(path))
        self.name = markdown.CONTROL.sub("", os.path.basename(path))
        self.image_mode = image_mode
        self.show_images = False
        self.cell = CELL
        self.toc = None  # None: shown when the terminal is wide enough.
        self.side_cols = self.settings.get("side") if isinstance(self.settings.get("side"), int) else 0
        self.narrow = self.settings.get("narrow") is True  # True: the text is at most TEXT_WIDTH wide.
        self.zoom = self.settings.get("zoom") if self.settings.get("zoom") in ZOOMS else 1  # + and -.
        self.resizing = False  # The left button is down on the line beside the contents.
        self.past = scrollpast.lines(home)
        self.marks, self.git_busy, self.git_result = {}, False, None  # The git changes, by line of the file.
        self.mark_codes = {}
        self.from_viewer = False  # The code viewer started this reader: m goes back to it.
        self.start_line, self.start_query = line, query
        self.focus = "text"
        self.selected = 0
        self.match = -1
        self.ahead = []  # The images to send ahead of the scroll.
        self.mtime = None
        self.text = ""
        self.term = images.Terminal(self.write, self.state_dir)
        self.drawing = set()  # The Mermaid diagrams that mmdc draws now.
        self.back, self.forward = [], []  # (path, top) of the files that a link left.
        self.hints = {}  # The label and URL of each link on the screen, after o.

    # The file and its layout ---------------------------------------------------

    def load(self):
        with open(self.path, encoding="utf-8", errors="replace") as f:
            self.text = f.read()
        self.mtime = os.stat(self.path).st_mtime_ns

    def apply_look(self, look):
        """Use the colors of a new look, and render the file again with them."""
        super().apply_look(look)
        mode.apply(look)
        if self.crumbs:
            self.crumbs.forget()
        self.layout()

    def changed(self):
        try:
            return os.stat(self.path).st_mtime_ns != self.mtime
        except OSError:
            return False

    def image_box(self, path, width, px_width):
        if not images.can_show(path):
            return None
        size = images.size_of(path)
        return images.box(size, width, max(4, int((self.rows - 1 - self.head) * IMAGE_SHARE * self.zoom)), self.cell, px_width,
                          self.zoom)

    def diagram(self, source):
        """The (picture, note) of a Mermaid diagram. mmdc draws it in the
        thread of the images, and the reader keeps the picture, so the next
        start shows it at once."""
        folder = os.path.join(self.state_dir, "diagrams")
        theme, background = MERMAID_LOOK.get(mode.current(self.home), MERMAID_LOOK["dark"])
        look = "dark" if theme == "dark" else f"{theme}-{background}"  # dark keeps the pictures of older releases.
        key = hashlib.sha256((look + "\n" + source).encode("utf-8", "replace")).hexdigest()[:24]
        picture = os.path.join(folder, key + ".png")
        if os.path.isfile(picture):
            return picture, ""
        if os.path.isfile(picture + ".failed"):
            return None, "mmdc could not draw this diagram. Press e to read its source in the editor."
        mmdc = shutil.which("mmdc")
        if not mmdc:
            return None, "Run herdspace add mermaid-cli to see this diagram as a picture."
        if key not in self.drawing:
            self.drawing.add(key)
            self.term.job(lambda: draw_diagram(mmdc, source, picture, theme, background))
        return None, "Drawing the diagram…"

    def layout(self):
        """Render the file for the size of the terminal, and keep the place."""
        old_total = len(getattr(self, "page", markdown.Page()).lines) or 1
        old_top = self.top
        self.rows, self.cols, cell = self.fit(*terminal_size(self.fd_out))
        if cell:
            self.cell = cell
        self.term.cell = self.cell
        self.head = 1 if self.crumbs and self.rows >= crumbs.MIN_ROWS else 0
        self.height = max(1, self.rows - 1 - self.head)
        for side in (self.side_width(), 0):
            self.side = side
            self.left = side + (2 if side else 0) + 2
            room = max(20, self.cols - self.left - 2)
            self.width = min(TEXT_WIDTH, room) if self.narrow else room
            self.left += (room - self.width) // 2
            self.page = markdown.render(self.text, self.width, self.folder,
                                        self.image_box if self.show_images else None, True,
                                        self.diagram if self.show_images else None)
            if self.page.headings or not side:
                break
        self.image_rows = {}
        for image in self.page.images:
            for r in range(image.rows):
                self.image_rows.setdefault(image.line + r, []).append((image.col, image, r))
        if old_total > 1:
            self.top = round(old_top * len(self.page.lines) / old_total)
        self.top = max(0, min(self.top, self.bottom()))
        self.target = None
        if self.query:
            self.matches = find(self.page.plain, self.query)

    def change_zoom(self, step):
        """Make the images one step bigger (STEP 1) or smaller (STEP -1), and
        keep the size for the next start."""
        at = ZOOMS.index(self.zoom) + step
        if not 0 <= at < len(ZOOMS):
            self.message = f"The images are at {int(self.zoom * 100)}%, the {'largest' if step > 0 else 'smallest'} size."
            return
        self.zoom = ZOOMS[at]
        self.settings["zoom"] = self.zoom
        self.save_settings()
        self.layout()
        self.message = f"Images at {int(self.zoom * 100)}%   + -: change"

    def side_width(self):
        """The width of the contents: the width that the person chose with
        < > or the mouse, or a width that fits the terminal. 0 hides them."""
        show = self.toc if self.toc is not None else self.cols >= 100
        if not show or self.cols < 60:
            return 0
        wanted = self.side_cols or min(32, max(SIDE_MIN, self.cols // 5))
        return max(SIDE_MIN, min(wanted, self.cols // 2))

    def resize_side(self, cols):
        """Set the width of the contents, keep it for the next file, and show
        the contents."""
        self.side_cols = max(SIDE_MIN, min(cols, self.cols // 2))
        self.toc = True
        self.settings["side"] = self.side_cols
        self.save_settings()
        self.layout()

    # Settings and places ---------------------------------------------------------

    def saved_place(self):
        """The heading and the line of the file where the person stopped
        reading last time, or None."""
        place = self.settings.get("places", {}).get(os.path.abspath(self.path))
        return place if isinstance(place, list) and len(place) == 2 else None

    def keep_place(self):
        heads = self.page.headings
        n = self.current_heading() if heads else -1
        title = heads[n][1] if n >= 0 else ""
        offset = self.top - (heads[n][2] - 1 if n >= 0 else 0)
        self.keep(os.path.abspath(self.path), [title, offset], PLACES)

    def go_place(self):
        """Go to the start place: the heading of --line, the first match of
        --search, or the place where the person stopped last time."""
        if self.start_query:
            self.query = self.start_query
            self.matches = find(self.page.plain, self.query)
        if self.start_line:
            n = heading_at(self.text, int(self.start_line), self.page.headings)
            if n is not None:
                self.go_line(self.page.headings[n][2])
            if self.matches:
                after = [k for k, _, _ in self.matches if k >= self.top]
                target = after[0] if after else self.matches[0][0]
                self.top = max(0, min(target - 2, self.bottom()))
            return
        if self.matches:
            self.next_match(1)
            return
        place = self.saved_place()
        if place:
            title, offset = place
            for _, head, line in self.page.headings:
                if head == title:
                    self.top = max(0, min(line - 1 + int(offset), self.bottom()))
                    return
            if not title:
                self.top = max(0, min(int(offset), self.bottom()))

    def total(self):
        return len(self.page.lines)

    # What the code viewer shares (interact.py) ----------------------------------

    BORDER = re.compile(r"^[\s─━┼┬┴├┤┌┐└┘│]+$")  # A line of box drawing characters only.

    def text_at(self, k):
        """The plain text of the rendered line K: an image line has none."""
        if k in self.image_rows or not 0 <= k < len(self.page.plain):
            return ""
        return self.page.plain[k]

    def source_line(self, k):
        return self.page.source_of(k)

    def copy_lines(self, first, last):
        """The text of the rendered lines FIRST to LAST as it shows, with no
        codes, no image lines, no lines of box drawing, and no spaces at the
        end of a line."""
        out = []
        for k in range(first, last + 1):
            if k in self.image_rows:
                continue
            text = self.page.plain[k].rstrip()
            if text and self.BORDER.match(text) and ("─" in text or "━" in text):
                continue
            out.append(text)
        while out and not out[-1]:
            out.pop()
        while out and not out[0]:
            out.pop(0)
        return "\n".join(out)

    def yank_other(self, key, first, last):
        """ys copies the Markdown source of the lines that show. Returns True when it handled KEY."""
        if key != "s":
            return False
        a, b = self.source_line(first), self.source_line(last)
        lines = self.text.replace("\r\n", "\n").split("\n")
        self.copy("\n".join(lines[a - 1:b]), f"the source of line {a}" if a == b else f"the source of lines {a}-{b}")
        self.select = 0
        return True

    def choose(self, line):
        self.line = line

    def current(self):
        """The chosen line when it is on the screen, else the first line."""
        if self.line and self.top < self.line <= self.top + self.height:
            return self.line
        return self.top + 1

    def shown(self):
        return self.height

    def press_message(self, k):
        return f"Line {k + 1}, line {self.source_line(k)} of the file.   m: the source   e: edit"

    def char_at(self, k, col):
        """The index of the character of the rendered line K under the screen column COL."""
        text = self.text_at(k)
        return self.cell_index(text, 0, col - self.left - 1)

    def point(self, row, col, clamp):
        """(line, character, edge) at the screen position, as Interact says."""
        y = row - 1 - self.head
        edge = -1 if y < 0 else 1 if y >= self.height else 0
        if edge and not clamp:
            return None
        last = min(self.top + self.height, len(self.page.lines)) - 1
        k = self.top if edge < 0 else last if edge > 0 else self.top + y
        if k > last:
            return (last, len(self.text_at(last)), 1) if clamp else None
        return k, self.char_at(k, col), edge

    def selected_codes(self):
        """The codes that show a selection, in the colors of the theme."""
        if getattr(self, "select_cache", None) is None or self.select_cache[0] != self.look:
            self.select_cache = (self.look, self.selection_codes(self.look))
        return self.select_cache[1]

    # git ----------------------------------------------------------------------

    def start_git(self):
        """Ask git for the changes of the file in a thread, after the first frame."""
        if self.git_busy:
            return
        import threading
        self.git_busy = True

        def job():
            try:
                self.git_result = git_marks(self.path)
            except Exception:  # The reader must keep running.
                self.git_result = (None, "")
            self.git_busy = False
            self.wake(b"g")

        threading.Thread(target=job, daemon=True).start()

    def apply_marks(self):
        """Show the changes of git as the strip left of the text."""
        marks = self.git_result[0] if self.git_result else None
        if marks == "untracked":
            marks = {n: "add" for n in range(1, len(self.text.split("\n")) + 1)}
        self.marks = marks or {}
        self.mark_codes = {style: ui.sgr(color) for style, color in mode.tree_colors(self.look).items()
                           if style in MARK_STYLES.values()}

    def mark_at(self, k):
        """The strip of the rendered line K: the glyph of the change of its source line, or ""."""
        if not self.marks or self.left < 2:
            return ""
        kind = self.marks.get(self.source_line(k))
        if not kind or not self.page.plain[k].strip() or k in self.image_rows:
            return ""
        return self.mark_codes.get(MARK_STYLES[kind], "") + GLYPHS[kind] + markdown.RESET

    def watch_start(self):
        super().watch_start()
        self.start_git()  # After the first frame, so that the frame never waits for git.

    # The source ---------------------------------------------------------------

    def show_source(self):
        """m: show the Markdown file as code in the code viewer, at the same
        place. q or m there come back here, at the line where the person stopped."""
        if self.from_viewer:
            return False  # The viewer started this reader: go back to it.
        from . import viewer
        here = self.source_line(self.current() - 1 if self.line and self.top < self.line <= self.top + self.height else self.top)
        try:
            view = viewer.Viewer(self.path, self.home, self.fd_in, self.fd_out, line=here, look=self.look or "dark")
        except (OSError, core.Fail) as error:
            self.message = f"Cannot show the source: {error}"
            return True
        view.from_reader = True
        view.saved = getattr(self, "saved", None)
        self.term.clear()
        self.nest(view)
        self.load()
        self.layout()
        self.top = max(0, min(self.page.line_of(view.current()) - 2, self.bottom()))
        self.line = 0
        return True

    # Drawing -------------------------------------------------------------------

    def current_heading(self):
        current = 0
        for n, (_, _, line) in enumerate(self.page.headings):
            if line <= self.top + 1:
                current = n
        return current

    def near(self):
        """The images from the screen outward: the images on the screen,
        then below it, then above it. Each is (distance, key)."""
        found = []
        bottom = self.top + self.height
        for image in self.page.images:
            end = image.line + image.rows
            if end > self.top and image.line < bottom:
                distance = 0
            elif image.line >= bottom:
                distance = image.line - bottom + 1
            else:
                distance = self.top - end + 1 + self.height // 2  # Below first: most people read down.
            found.append((distance, (image.path, image.cols, image.rows)))
        found.sort(key=lambda item: item[0])
        return found

    def unsent(self):
        """The prepared images within AHEAD screens that the terminal does not
        have yet."""
        return [key for distance, key in self.near()
                if distance <= AHEAD * self.height and key not in self.term.sent and self.term.is_ready(key)]

    def draw(self):
        if self.show_images and self.term.notify:
            self.term.want([key for _, key in self.near()])
        # While the text moves, a frame sends at most one new image, so that a
        # large image does not hold up the frame. The last frame sends the rest.
        self.sends = 1 if self.moving() else None
        out = ["\033[?2026h"]
        heads = self.page.headings
        current = self.current_heading() if heads else -1
        side_top = self.side_top(current)
        spans = {}
        for n, start, end in self.matches:
            spans.setdefault(n, []).append((start, end))
        head = self.head
        if head:
            out.append(self.header())
        for y in range(self.height):
            out.append(f"\033[{y + 1 + head};1H\033[2K")
            if self.side:
                out.append(self.side_line(y, side_top, current))
                line_color = ui.UI_ACCENT if self.focus == "toc" or self.resizing else ui.UI_DIM
                out.append(f"\033[{y + 1 + head};{self.side + 2}H" + ui.sgr(line_color) + "│" + markdown.RESET)
            k = self.top + y
            if k < len(self.page.lines):
                if self.marks:
                    strip = self.mark_at(k)
                    if strip:
                        out.append(f"\033[{y + 1 + head};{self.left}H{strip}")
                out.append(f"\033[{y + 1 + head};{self.left + 1}H")
                if k in self.image_rows:
                    out.append(self.image_line(k))
                else:
                    line = mark(self.page.lines[k], spans.get(k))
                    if self.sel or self.select:
                        span = self.sel_span(k, len(self.page.plain[k]))
                        if span:
                            line = mark(line, [span], None, *self.selected_codes())
                    out.append(line)
        if not self.side and self.page.headings and self.cols >= 60 and self.left > 1:
            out.append(f"\033[{self.height + head};1H" + ui.sgr(ui.UI_DIM) + SHOW + markdown.RESET)
        for label, (k, start, _) in self.hints.items():
            out.append(f"\033[{k - self.top + 1 + head};{self.left + 1 + start}H\033[7m" + markdown.BOLD + label + markdown.RESET)
        out.append(self.status())
        out.append(self.picker_over())
        out.append(self.help_over())
        out.append("\033[?2026l")
        self.write("".join(out))

    def header(self):
        """The header row: the path of the Markdown file."""
        icon = None
        if icons.enabled(self.home):
            glyph, family = icons.file_icon(self.name)
            icon = (glyph, icons.codes(self.look)[family])
        return "\033[1;1H\033[2K" + self.crumbs.build(self.cols, icon)

    def side_top(self, current):
        """The first heading that the contents show: the current heading, or
        the chosen one, stays in the top third."""
        heads = self.page.headings
        rows = self.height - SIDE_ROWS - 1  # The last row holds the arrow.
        if not (self.side and heads) or rows < 1:
            return 0
        focus = self.selected if self.focus == "toc" else current
        return max(0, min(focus - rows // 3, len(heads) - rows))

    def side_line(self, y, side_top, current):
        """Row Y of the contents: a title, a line, then one heading in each
        row. The current heading has a bar and the accent color. A heading
        that does not fit ends with an ellipsis."""
        heads = self.page.headings
        width = self.side
        if y == 0:
            title = "CONTENTS"
            count = f"{current + 1}/{len(heads)}" if heads else ""
            if markdown.width_of(title + count) + 2 > width:
                count = ""
            gap = max(1, width - 1 - len(title) - len(count))
            title_color = ui.UI_ACCENT if self.focus == "toc" else ui.UI_DIM
            return (" " + markdown.BOLD + ui.sgr(title_color) + title + markdown.RESET + " " * gap
                    + ui.sgr(ui.UI_DIM) + count + markdown.RESET)
        if y == 1:
            return " " + ui.sgr(ui.UI_DIM) + "─" * (width - 1) + markdown.RESET
        if y == self.height - 1:
            return " " * (width - 1) + ui.sgr(ui.UI_DIM) + HIDE + markdown.RESET
        n = side_top + y - SIDE_ROWS
        if n >= len(heads):
            return ""
        level, title, _ = heads[n]
        top_level = min(head[0] for head in heads)
        depth = min(level - top_level, 3)
        indent = "  " * depth
        room = width - 2 - len(indent)
        text = title if markdown.width_of(title) <= room else markdown.cut(title, max(0, room - 1)) + "…"
        if n == current:
            bar = ui.sgr(ui.UI_ACCENT) + "▌" + markdown.RESET
            style = markdown.BOLD + ui.sgr(ui.UI_ACCENT)
        else:
            bar = " "
            style = ui.sgr(ui.UI_FG) + (markdown.BOLD if depth == 0 else "") if depth < 2 else ui.sgr(ui.UI_DIM)
        if self.focus == "toc" and n == self.selected:
            # The auto mode has no row color: the chosen heading is reversed.
            style += markdown.bg(ui.UI_ROW) if ui.UI_ROW else "\033[7m"
            text += " " * max(0, room - markdown.width_of(text))
        return bar + indent + style + " " + text + markdown.RESET

    def image_line(self, k):
        out, pos = [], 0
        for col, image, r in sorted(self.image_rows[k], key=lambda item: item[0]):
            key = (image.path, image.cols, image.rows)
            new = key not in self.term.sent
            loading = bool(self.term.notify) and new and (not self.term.is_ready(key) or self.sends == 0)
            image_id = None if loading else self.term.image_id(*key)
            if new and image_id and self.sends:
                self.sends -= 1
            out.append(" " * max(0, col - pos))
            if image_id:
                out.append(images.rows_of(image_id, image.cols, image.rows)[r])
            elif r == 0:
                name = image.alt or os.path.basename(image.path)
                out.append(ui.sgr(ui.UI_DIM) + markdown.cut("󰋩 " + ("Loading " + name + "…" if loading else name), image.cols)
                           + markdown.RESET)
            pos = col + image.cols
        line = self.page.lines[k]
        return "".join(out) if not markdown.CODES.sub("", line).strip() else line

    def frame_title(self):
        return os.path.basename(self.path)

    def status(self):
        total = len(self.page.lines)
        shown = min(total, self.top + self.height)
        share = 100 if self.top >= self.bottom() else int(100 * shown / max(1, total))
        left = f" {self.name} "
        if self.back or self.forward:  # A click on an arrow goes back or forward.
            left = f" {'‹' if self.back else ' '} {'›' if self.forward else ' '} {self.name} "
        middle = f" {share}% "
        if self.message:
            right = self.message
        elif self.query:
            right = f"{len(self.matches)} found for /{self.query}  n N: next" if self.matches else f"No match for /{self.query}"
        else:
            right = "F1: keys   q: quit"
        return self.status_bar(left, middle, right)

    # Moves ---------------------------------------------------------------------

    g_undo = None  # The top before g, so that gs can put it back.

    def symbol_entries(self):
        """The headings of the page as symbols (outline.py)."""
        found, parents = [], []
        for level, title, line in self.page.headings:
            while parents and parents[-1][0] >= level:
                parents.pop()
            found.append((line - 1, title.strip(), "heading", len(parents), parents[-1][1] if parents else ""))
            parents.append((level, title.strip()))
        return found

    def no_symbols(self):
        return "The file has no headings."

    def go_symbol(self, line):
        self.go_line(line + 1)

    def next_heading(self, step):
        heads = [line for _, _, line in self.page.headings]
        if step > 0:
            later = [n for n in heads if n > self.top + 1]
            if later:
                self.go_line(later[0])
        else:
            earlier = [n for n in heads if n < self.top]
            self.go_line(earlier[-1] if earlier else 0)

    # Input ---------------------------------------------------------------------

    def handle(self, key):
        """Act on KEY. Returns False to quit."""
        self.message = ""
        if self.helping:
            self.helping = False
            return True
        if self.hints:
            hint = self.hints.get(key) if isinstance(key, str) else None
            self.hints = {}
            if hint:
                self.follow(hint[2])
            return True
        if self.picker:
            self.picker_key(key)
            return True
        if key in ("back", "forward", "\x7f", "\x08"):
            self.go_history("forward" if key == "forward" else "back")  # Backspace goes back.
            return True
        if not (isinstance(key, tuple) and key[0] in ("wheel", "hwheel")):
            self.target = None  # A key stops a wheel scroll where it is.
        if isinstance(key, tuple):
            self.mouse(key)
            return True
        if self.yank:
            self.yank = False
            self.yank_key(key)
            return True
        if self.select:
            self.select_key(key)
            return True
        if key in ("<", ">"):
            if not self.page.headings:
                self.message = "The file has no headings."
            else:
                self.resize_side((self.side or self.side_width() or SIDE_MIN) + (SIDE_STEP if key == ">" else -SIDE_STEP))
            return True
        if key == "o" and self.focus == "text":
            self.show_hints()
            return True
        if key in ("+", "=", "-"):
            self.change_zoom(1 if key != "-" else -1)
            return True
        if key == "w":
            self.narrow = not self.narrow
            self.settings["narrow"] = self.narrow
            self.save_settings()
            self.layout()
            self.message = f"The text is at most {TEXT_WIDTH} cells wide." if self.narrow else "The text fills the window."
            return True
        if self.focus == "toc":
            heads = self.page.headings
            moved = True
            if key in ("j", "down", "\x0e"):
                self.selected = min(len(heads) - 1, self.selected + 1)
            elif key in ("k", "up", "\x10"):
                self.selected = max(0, self.selected - 1)
            elif key in ("d", "\x04", " ", "pgdn"):
                self.selected = min(len(heads) - 1, self.selected + max(1, (self.height - SIDE_ROWS) // 2))
            elif key in ("u", "\x15", "b", "pgup"):
                self.selected = max(0, self.selected - max(1, (self.height - SIDE_ROWS) // 2))
            elif key in ("g", "home"):
                self.selected = 0
            elif key in ("G", "end"):
                self.selected = len(heads) - 1
            else:
                moved = False
            if moved:
                self.go_line(heads[self.selected][2])  # The text follows the chosen heading.
            elif key in ("\r", "\n", "l", "right"):
                self.go_line(heads[self.selected][2])
                self.focus = "text"
            elif key in ("\t", "esc", "backtab"):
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
        undo, self.g_undo = self.g_undo, None
        if undo is not None and key == "s":
            self.top = undo  # g went to the top already: gs goes to a heading.
            self.open_symbols()
            return True
        if key == "g":
            self.g_undo = self.top
        if self.move_key(key):
            pass
        elif key == "y":
            self.yank = True
            self.message = "Copy: p path   P relative path   l path:line   L relative path:line   y the text   s the Markdown source"
        elif key == "v":
            self.start_select()
        elif key == "m":
            return self.show_source()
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
            self.set_sel(None)
        elif key == "]":
            self.next_heading(1)
        elif key == "[":
            self.next_heading(-1)
        elif key == "t":
            self.toc = not bool(self.side)
            self.layout()
            if not self.side and self.toc:
                self.message = "No contents: the file has no headings, or the terminal is too narrow."
        elif key in ("\t", "backtab", "h", "left"):
            if not self.side and self.page.headings and key in ("h", "left"):
                self.toc = True
                self.layout()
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
        elif key in ("?", "f1"):
            self.helping = True
        return True

    def mouse(self, key):
        """The wheel scrolls. A click on a heading of the contents goes there.
        Drag the line beside the contents to change their width."""
        kind, *where = key
        if kind == "wheel":
            self.glide(where[0])
            return
        if kind == "hwheel":
            return
        row, col = where
        divider = self.side + 2
        if kind == "click" and self.head and row == 1:
            self.click_header(col)
            return
        status_row = row == self.rows
        row -= self.head
        if kind == "click" and status_row and (self.back or self.forward) and col in (2, 4):
            self.go_history("back" if col == 2 else "forward")
            return
        if kind == "click" and row <= self.height and col > self.left:
            url = self.link_at(self.top + row - 1, col - self.left - 1)
            if url:
                self.follow(url)
                return
        if kind == "click" and row == self.height and self.side and self.side - 2 <= col <= self.side + 1:
            self.toc, self.focus = False, "text"
            self.layout()
        elif kind == "click" and row == self.height and not self.side and col <= 2 and self.page.headings:
            self.toc = True
            self.layout()
        elif kind == "click" and self.side and abs(col - divider) <= 1:
            self.resizing = True
        elif kind == "drag" and self.resizing:
            if col - 2 != self.side:
                self.resize_side(col - 2)
        elif kind == "release" and self.resizing:
            self.resizing = False
        elif kind == "click" and 0 < row <= self.height and col > self.left:
            self.press(row + self.head, col)
        elif kind == "drag" and self.dragging:
            self.drag(row + self.head, col)
        elif kind == "release":
            self.release()
        elif kind == "click" and self.side and col < divider and self.page.headings:
            heads = self.page.headings
            n = self.side_top(self.current_heading()) + row - 1 - SIDE_ROWS
            if 0 <= n < len(heads):
                self.go_line(heads[n][2])
                self.focus, self.selected = "toc", n  # Then j and k go on from this heading.

    # Links -------------------------------------------------------------------

    def link_at(self, k, cell):
        """The URL of the link at CELL of line K, or ""."""
        for start, end, url in self.page.links.get(k, []):
            if start <= cell < end:
                return url
        return ""

    def show_hints(self):
        """Label each link on the screen. The next key opens its link."""
        found = [(k, start, url) for k in range(self.top, min(self.top + self.height, len(self.page.lines)))
                 for start, _, url in self.page.links.get(k, [])]
        if not found:
            self.message = "No link on the screen."
            return
        self.hints = dict(zip(HINTS, found))
        self.message = "Press the letter of a link. Another key cancels."

    def follow(self, url):
        """Open the link URL: a web page in the browser, a heading of this
        file, a Markdown file in this reader, or another file in the editor."""
        if url.startswith(markdown.WEB):
            self.open_web(url)
            return
        path, _, anchor = url.partition("#")
        path = urllib.parse.unquote(path)
        if not path:
            self.go_anchor(anchor)
            return
        full = os.path.normpath(path if os.path.isabs(path) else os.path.join(self.folder, path))
        if not os.path.isfile(full):
            self.message = f"No such file: {path}"
            return
        if editor.is_markdown(full):
            self.visit(full, anchor)
        else:
            self.open_other(full)

    def go_anchor(self, anchor):
        want = slug(urllib.parse.unquote(anchor))
        for _, title, line in self.page.headings:
            if slug(title) == want:
                self.go_line(line)
                return
        if anchor:
            self.message = f"No heading #{anchor} in this file."

    def visit(self, path, anchor="", top=None, record=True):
        """Open the Markdown file PATH in this reader, at ANCHOR or line TOP.
        RECORD keeps the file that it leaves for back."""
        self.keep_place()
        if record:
            self.back.append((self.path, self.top))
            self.forward = []
        self.path = path
        self.folder = os.path.dirname(os.path.abspath(path))
        self.name = markdown.CONTROL.sub("", os.path.basename(path))
        self.crumbs = crumbs.for_path(path, self.home) if self.crumbs else None
        self.query, self.matches, self.match = "", [], -1
        self.focus, self.target = "text", None
        self.page = markdown.Page()
        self.top = 0
        self.load()
        self.layout()
        if anchor:
            self.go_anchor(anchor)
        elif top is not None:
            self.top = max(0, min(top, self.bottom()))

    def go_history(self, way):
        """Go back to the file that a link left, or forward again."""
        source, other = (self.back, self.forward) if way == "back" else (self.forward, self.back)
        if not source:
            self.message = "No file to go back to." if way == "back" else "No file to go forward to."
            return
        path, top = source.pop()
        other.append((self.path, self.top))
        if not os.path.isfile(path):
            self.message = f"The file is gone: {path}"
            return
        self.visit(path, top=top, record=False)

    def open_web(self, url):
        """Open URL in the browser of this computer. Over SSH, the server has
        no browser: copy the link with OSC 52, which Herdr passes on to the
        terminal. Herdr 0.9.5 does not pass the URL of an OSC 8 link on, so a
        Cmd click works only outside Herdr."""
        local = not os.environ.get("SSH_CONNECTION")
        opener = "open" if sys.platform == "darwin" else "xdg-open"
        if local and shutil.which(opener) and (sys.platform == "darwin" or os.environ.get("DISPLAY")
                                              or os.environ.get("WAYLAND_DISPLAY")):
            try:
                subprocess.Popen([opener, url], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
                self.message = f"Opened in the browser: {url}"
                return
            except OSError:
                pass
        self.write("\033]52;c;" + base64.b64encode(url.encode()).decode() + "\a")
        if os.environ.get("HERDR_PANE_ID") or os.environ.get("HERDR_ENV"):
            self.message = f"Copied the link. Paste it in your browser: {url}"
        else:
            self.message = "Copied the link. Cmd+click it (Ctrl+click on Linux) to open it in your browser."

    def open_other(self, path):
        """Open a file that is not Markdown as quick open does: in Herdr, a code
        file opens in the viewer, in a new split."""
        if not (os.environ.get("HERDR_PANE_ID") or os.environ.get("HERDR_ACTIVE_PANE_ID")):
            self.message = f"Not a Markdown file. View it with: hopen --view {path}"
            return
        try:
            panes.open_target(panes.Place.active(), path, self.folder, "", self.home)
            self.message = f"Opened: {os.path.basename(path)}"
        except Exception:  # The reader must keep running.
            self.message = f"Could not open {path}"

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

    def start(self, enter=True):
        if enter:
            self.enter()
        answer = self.probe() if self.image_mode != "off" else False
        self.show_images = images_wanted(self.image_mode, answer)
        self.term.cell = self.cell
        if self.show_images:
            prune(self.state_dir)
            self.term.start(lambda kind: os.write(self.wake_w, kind.encode()))

    def stop(self, leave=True):
        self.term.clear()
        if leave:
            self.leave()

    def edit(self):
        self.keep_place()
        self.stop()
        sys.stdout.flush()
        core.exec_program(editor.edit_words(self.home, self.path))

    def idle_timeout(self):
        if self.dragging and self.edge:
            return EDGE
        self.ahead = self.unsent() if self.show_images and not self.pending else []
        return 0.02 if self.ahead else 1.0

    def idle(self):
        if self.dragging and self.edge:
            return self.scroll_edge()  # The pointer rests past the top or the bottom: go on scrolling.
        if self.ahead:
            self.term.image_id(*self.ahead[0])  # Send one image ahead of the scroll, then look for keys again.
            return False
        if self.changed():
            self.load()
            self.layout()
            return True
        return False

    def event(self, key):
        if key == "image":
            return True
        if key in ("resize", "diagram"):
            self.layout()
            return True
        if key == "git":
            self.apply_marks()
            return True
        if key == "focusin":
            reveal.announce(self.home, self.path)  # The tree follows the file of this pane.
            return None
        if key == "focusout":
            return None
        if not self.handle(key):
            self.keep_place()
            return False
        return True

    exit_source = 0  # The line of the file at the top of the screen when run_inside ends.

    def run_inside(self, source=0):
        """Show the file in a terminal that the caller already set up (the code
        viewer, after m). SOURCE is the line of the file to show first."""
        self.load()
        self.start(enter=False)
        try:
            self.layout()
            if source:
                self.top = max(0, min(self.page.line_of(source), self.bottom()))
            else:
                self.go_place()
            reveal.announce(self.home, self.path)
            self.loop()
        finally:
            self.exit_source = self.source_line(self.top)  # Where the code viewer goes back to.
            self.stop(leave=False)

    def run(self):
        self.load()
        previous = signal.signal(signal.SIGWINCH, lambda *_: self.wake(b"r"))
        self.start()
        self.write(pager.FOCUS_ON)
        try:
            self.layout()
            self.go_place()
            reveal.announce(self.home, self.path)
            self.loop()
        finally:
            self.write(pager.FOCUS_OFF)
            self.stop()
            signal.signal(signal.SIGWINCH, previous)
        return 0


def prune(folder, days=KEEP_DAYS):
    """Remove the PNG copies and diagrams in FOLDER that are older than DAYS.
    The reader makes them again when a file needs them."""
    end = time.time() - days * 86400
    for sub in (folder, os.path.join(folder, "diagrams")):
        try:
            names = os.listdir(sub)
        except OSError:
            continue
        for name in names:
            path = os.path.join(sub, name)
            try:
                if name.endswith((".png", ".failed")) and os.stat(path).st_mtime < end:
                    os.remove(path)
            except OSError:
                pass


def draw_diagram(mmdc, source, picture, theme="dark", background="transparent"):
    """Draw the Mermaid SOURCE to the PNG file PICTURE with mmdc, with the
    Mermaid THEME and BACKGROUND. If mmdc fails, write PICTURE.failed, so that
    the reader does not try again."""
    os.makedirs(os.path.dirname(picture), exist_ok=True)
    work = f"{picture}.{os.getpid()}"
    try:
        with open(work + ".mmd", "w", encoding="utf-8") as f:
            f.write(source)
        # The mmdc of herdspace add gives Puppeteer its settings for this machine.
        command = [mmdc, "-q", "-i", work + ".mmd", "-o", work + ".png", "-t", theme, "-b", background, "-s", "2"]
        subprocess.run(command,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=MERMAID_TIME, check=True)
        os.replace(work + ".png", picture)
    except (OSError, subprocess.SubprocessError):
        try:
            with open(picture + ".failed", "w", encoding="utf-8") as f:
                f.write("mmdc failed\n")
        except OSError:
            pass
    finally:
        for leftover in (work + ".mmd", work + ".png"):
            try:
                os.remove(leftover)
            except OSError:
                pass


def print_page(path, out=None):
    """Print the rendered file with no pager, for a pipe or a file."""
    out = out or sys.stdout.write
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    try:
        width = int(os.environ.get("COLUMNS", "")) or 80
    except ValueError:
        width = 80
    page = markdown.render(text, width, os.path.dirname(os.path.abspath(path)), None, paint.on())
    for line in page.lines:
        out(line + "\n")
    return 0


def read(path, home, image_mode="auto", line="", query=""):
    """hopen --read PATH. IMAGE_MODE is "auto", "on", or "off". LINE is a line
    of the source, and the reader starts at its heading. QUERY marks its
    matches, as / does."""
    if not os.path.isfile(path):
        raise core.Fail(f"No file {path}.")
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return print_page(path)
    if os.environ.get("HOPEN_IMAGES") in ("0", "off", "no"):
        image_mode = "off"
    return Reader(path, home, image_mode, line=line, query=query).run()
