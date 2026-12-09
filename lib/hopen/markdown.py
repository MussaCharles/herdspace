"""Render a Markdown file as lines of terminal text, for hopen --read.

The renderer knows the parts of Markdown that READMEs and docs use: headings,
paragraphs with bold, italic, code, and links, lists with tasks, quotes, code
blocks, tables, rules, images, and simple HTML such as <img> and <br>. It does
not run code, and it does not download anything.

render() returns a Page: the lines, the headings for the table of contents,
the images with their places, and the plain text of each line for the search.
Each line holds its own color codes and ends with a reset, so that a pager can
draw any line alone. The colors are the Dracula colors of the setup.
"""
import html
import os
import re

from . import ui
from .cells import BOLD, CODES, CONTROL, RESET, bg, cut, width_of  # noqa: F401  (used as markdown.X)

ITALIC, UNDERLINE, STRIKE = "\033[3m", "\033[4m", "\033[9m"
# A link carries its URL in an OSC 8 code around its text: the terminal makes
# a web link clickable, and Page.add finds the place of each link.
LINK = re.compile(r"\033\]8;;([^\033\x07]*)(?:\033\\|\x07)")
LINK_END = "\033]8;;\033\\"
WEB = ("http://", "https://", "mailto:")


def unescape(text):
    """TEXT with its HTML entities decoded and no control characters."""
    return CONTROL.sub("", html.unescape(text))


PURPLE, PINK, CYAN, GREEN = "#bd93f9", "#ff79c6", "#8be9fd", "#50fa7b"
YELLOW, ORANGE, FG, DIM = "#f1fa8c", "#ffb86c", "#f8f8f2", "#6272a4"
CODE_BG = "#343746"
HEADING_COLORS = [PURPLE, PINK, CYAN, GREEN, YELLOW, ORANGE]
# The icons of the headings, as the herdspace Neovim shows them. They need a
# Nerd Font, as the prompt does.
HEADING_ICONS = ["󰲡 ", "󰲣 ", "󰲥 ", "󰲧 ", "󰲩 ", "󰲫 "]
BULLETS = ["•", "◦", "▪"]


def link_open(url):
    """The OSC 8 code that starts a link to URL, with no control characters."""
    return "\033]8;;" + CONTROL.sub("", url)[:2000].replace("\033", "") + "\033\\"


class Page:
    """The rendered file. LINES are the lines to draw. PLAIN has the same
    lines with no codes. HEADINGS holds (level, title, line). IMAGES holds
    Image objects. Each line of an image is an empty line in LINES. LINKS maps
    a line to its links: (first cell, cell after the end, URL)."""

    def __init__(self):
        self.lines, self.plain, self.headings, self.images = [], [], [], []
        self.links = {}
        self.source = []  # The line of the Markdown file (from 1) of each line, as source_map makes it.

    def source_of(self, k):
        """The line of the Markdown file (from 1) that the rendered line K (from 0) stands for."""
        if not self.source:
            return k + 1
        return self.source[max(0, min(k, len(self.source) - 1))]

    def line_of(self, source):
        """The first rendered line (from 0) that stands for the line SOURCE of the file or a later one."""
        import bisect
        last = max(0, len(self.lines) - 1)
        return min(bisect.bisect_left(self.source, source), last) if self.source else min(max(0, source - 1), last)

    def add(self, line=""):
        """Add LINE. Record the place of each link, and keep the OSC 8 code
        only for a web link: the terminal cannot open a file of the server."""
        spans, out, pos, cells, url, start = [], [], 0, 0, None, 0
        for m in LINK.finditer(line):
            text = line[pos:m.start()]
            cells += width_of(text)
            out.append(text)
            if url:
                spans.append((start, cells, url))
                out.append(LINK_END if url.startswith(WEB) else "")
            url, start = m.group(1), cells
            if url:
                out.append(m.group(0) if url.startswith(WEB) else "")
            pos = m.end()
        out.append(line[pos:])
        if url:
            spans.append((start, cells + width_of(line[pos:]), url))
            out.append(LINK_END if url.startswith(WEB) else "")
        if spans:
            self.links[len(self.lines)] = spans
            line = "".join(out)
        self.lines.append(line)
        self.plain.append(CODES.sub("", line))


class Image:
    """An image at LINE, COLS wide and ROWS high, from the file PATH."""

    def __init__(self, path, line, cols, rows, alt):
        self.path, self.line, self.cols, self.rows, self.alt = path, line, cols, rows, alt






# Inline Markdown -----------------------------------------------------------

INLINE = re.compile(
    r"(?P<code>`+)(?P<code_text>.+?)(?P=code)"
    r"|!\[(?P<img_alt>[^\]]*)\]\((?P<img_src><[^>]*>|[^)\s]*)(?:\s+\"[^\"]*\")?\)"
    r"|\[(?P<link_text>(?:[^\[\]]|\[[^\]]*\])*)\]\((?P<link_url>[^)\s]*)(?:\s+\"[^\"]*\")?\)"
    r"|\[(?P<ref_text>[^\]]+)\]\[[^\]]*\]"
    r"|<(?P<auto>https?://[^>\s]+)>"
    r"|(?P<html><(?:img|br|a|/a|b|/b|strong|/strong|em|/em|i|/i|code|/code|kbd|/kbd|sub|/sub|sup|/sup|span|/span|p|/p|div|/div)\b[^>]*>)"
    r"|(?P<strong>\*\*|__)(?P<strong_text>.+?)(?P=strong)"
    r"|(?P<strike>~~)(?P<strike_text>.+?)~~"
    r"|\*(?P<em_text>[^\s*](?:[^*]*[^\s*])?)\*"
    r"|(?<![\w])_(?P<em2_text>[^\s_](?:[^_]*[^\s_])?)_(?![\w])"
    r"|\\(?P<escaped>[\\`*_{}\[\]()#+\-.!|<>~])",
    re.S)

ATTR = re.compile(r'(\w+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|(\S+))')


def attrs(tag):
    return {m.group(1).lower(): unescape(m.group(2) or m.group(3) or m.group(4) or "") for m in ATTR.finditer(tag)}


def inline(text, style=""):
    """Split TEXT into pieces: (text, style) for text, ("\\n", "") for a line
    break, and ("", ("img", src, alt, width)) for an image. STYLE is the code
    of the text around."""
    pieces, pos = [], 0
    tag_style = []
    for m in INLINE.finditer(text):
        if m.start() > pos:
            pieces.append((unescape(text[pos:m.start()]), style + "".join(tag_style)))
        pos = m.end()
        here = style + "".join(tag_style)
        if m.group("code"):
            pieces.append((m.group("code_text").strip(" ") if m.group("code_text").strip() else m.group("code_text"),
                           here + "\033[39m" + ui.sgr(ORANGE) + bg(CODE_BG)))
        elif m.group("img_src") is not None:
            pieces.append(("", ("img", m.group("img_src").strip("<>"), m.group("img_alt"), 0)))
        elif m.group("link_text") is not None:
            pieces += inline(m.group("link_text"), here + ui.sgr(CYAN) + UNDERLINE + link_open(m.group("link_url")))
        elif m.group("ref_text") is not None:
            pieces += inline(m.group("ref_text"), here + ui.sgr(CYAN) + UNDERLINE)
        elif m.group("auto"):
            pieces.append((m.group("auto"), here + ui.sgr(CYAN) + UNDERLINE + link_open(m.group("auto"))))
        elif m.group("html"):
            tag = m.group("html")
            name = re.match(r"</?(\w+)", tag).group(1).lower()
            if name == "img":
                a = attrs(tag)
                width = int(a["width"]) if a.get("width", "").isdigit() else 0
                pieces.append(("", ("img", a.get("src", ""), a.get("alt", ""), width)))
            elif name == "br":
                pieces.append(("\n", ""))
            elif name in ("p", "div") and tag.startswith("</"):
                pieces.append(("\n", ""))
            elif tag.startswith("</"):
                if tag_style:
                    tag_style.pop()
            elif name in ("b", "strong"):
                tag_style.append(BOLD)
            elif name in ("em", "i"):
                tag_style.append(ITALIC)
            elif name in ("code", "kbd"):
                tag_style.append(ui.sgr(ORANGE) + bg(CODE_BG))
            elif name == "a":
                tag_style.append(ui.sgr(CYAN) + UNDERLINE + link_open(attrs(tag).get("href", "")))
            elif name in ("span", "sub", "sup"):
                tag_style.append("")
        elif m.group("strong"):
            pieces += inline(m.group("strong_text"), here + BOLD)
        elif m.group("strike"):
            pieces += inline(m.group("strike_text"), here + STRIKE)
        elif m.group("em_text") is not None:
            pieces += inline(m.group("em_text"), here + ITALIC)
        elif m.group("em2_text") is not None:
            pieces += inline(m.group("em2_text"), here + ITALIC)
        elif m.group("escaped"):
            pieces.append((m.group("escaped"), here))
    if pos < len(text):
        pieces.append((unescape(text[pos:]), style + "".join(tag_style)))
    return pieces


def end(line):
    """The code that closes a link, when LINE has one."""
    return LINK_END if "\033]8;;" in line else ""


def wrap(pieces, width, first="", rest="", base=""):
    """Wrap text PIECES to WIDTH cells. FIRST starts the first line and REST
    the next lines: an indent or a list mark. BASE is the color of the block.
    Returns the lines."""
    words = []  # (text, style, space_before)
    space = False
    for text, style in pieces:
        if text == "\n":
            words.append(("\n", "", False))
            space = False
            continue
        for i, part in enumerate(re.split(r"([ \t\n]+)", text)):
            if i % 2:
                space = True
            elif part:
                words.append((part, style, space))
                space = False
    lines, line, used = [], first, width_of(first)
    start = used
    previous = None
    for text, style, space_before in words:
        if text == "\n":
            lines.append(line + end(line) + RESET)
            line, used = rest, width_of(rest)
            start = used
            previous = None
            continue
        size = width_of(text)
        gap = 1 if space_before and used > start else 0
        if used + gap + size > width and used > start:
            lines.append(line + end(line) + RESET)
            line, used, gap = rest, width_of(rest), 0
            start = used
            previous = None
        while used + size > width and size > 1:
            room = max(1, width - used)
            head = cut(text, room) or text[0]
            line += end(line) + RESET + base + style + head
            previous = None
            lines.append(line + end(line) + RESET)
            text = text[len(head):]
            size = width_of(text)
            line, used = rest, width_of(rest)
            start = used
        if gap and style == previous:
            line += " " + text
        else:
            line += end(line) + RESET + base + (" " if gap else "") + style + text
        previous = style
        used += gap + size
    if used > start or not lines:
        lines.append(line + end(line) + RESET)
    return lines


def plain_text(pieces):
    return "".join(text for text, style in pieces if isinstance(style, str))


# Blocks ---------------------------------------------------------------------

FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})\s*([^`\s]*)")
HEADING = re.compile(r"^ {0,3}(#{1,6})(?:\s+(.*?))?\s*#*\s*$")
RULE = re.compile(r"^ {0,3}([-*_])(?:\s*\1){2,}\s*$")
ITEM = re.compile(r"^(\s*)([-*+]|\d{1,9}[.)])(\s+|$)(.*)")
TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{1,}:?\s*(\|\s*:?-{1,}:?\s*)*\|?\s*$")
QUOTE = re.compile(r"^\s{0,3}> ?(.*)")
HTML_BLOCK = re.compile(r"^\s{0,3}<(/?)([a-zA-Z][a-zA-Z0-9]*|!--)")
TASK = re.compile(r"^\[([ xX])\]\s+")


def split_row(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    cells, cell, code = [], "", False
    i = 0
    while i < len(line):
        char = line[i]
        if char == "\\" and i + 1 < len(line) and line[i + 1] == "|":
            cell += "|"
            i += 2
            continue
        if char == "`":
            code = not code
        if char == "|" and not code:
            cells.append(cell.strip())
            cell = ""
        else:
            cell += char
        i += 1
    cells.append(cell.strip())
    return cells


class Renderer:
    """Turns the blocks of a file into the lines of a Page."""

    def __init__(self, width, folder, image_box, color=True, diagram=None):
        self.width, self.folder, self.image_box, self.color = width, folder, image_box, color
        self.diagram = diagram
        self.page = Page()
        self.depth = 0
        self.nest = 0  # How deep blocks() runs: only the top level records the source lines.
        self.segments = []  # (first rendered line, line after the last, first source line, number of source lines).
        self.base = 0  # The lines that the front matter took.

    def add(self, line=""):
        self.page.add(line if self.color else CODES.sub("", line))

    def blank(self):
        if self.page.lines and self.page.plain[-1].strip():
            self.add()

    def lines_of(self, text):
        return text.replace("\r\n", "\n").replace("\t", "    ").split("\n")

    def render(self, text):
        lines = self.lines_of(CONTROL.sub("", text.replace("\r\n", "\n").replace("\t", "    ")))
        if lines and lines[0].strip() == "---":
            end = next((i for i in range(1, len(lines)) if lines[i].strip() in ("---", "...")), None)
            if end:
                lines = lines[end + 1:]
                self.base = end + 1
        self.blocks(lines, 0, self.width)
        self.add()
        while self.page.lines and not self.page.plain[-1].strip():
            self.page.lines.pop()
            self.page.plain.pop()
        self.page.source = self.source_map()
        return self.page

    def source_map(self):
        """The source line of each rendered line. A block of the file has
        the rendered lines from where it started, and its source lines are
        spread over them: a paragraph that wraps to more lines than it has in
        the file, or fewer, still maps each rendered line to a source line of
        the paragraph. Lines before the first block map to the first line."""
        total = len(self.page.lines)
        source = [self.base + 1] * total
        for first, end, start, span in self.segments:
            size = min(end, total) - first
            for j in range(size):
                source[first + j] = self.base + start + 1 + (j * span) // size if size > 0 else start + 1
        for k in range(1, total):  # Never go back: a blank line after a block stays with it.
            source[k] = max(source[k], source[k - 1])
        return source

    def blocks(self, lines, indent, width):
        """Render LINES as blocks, each line with INDENT spaces in front."""
        pad = " " * indent
        i = 0
        top = self.nest == 0
        self.nest += 1
        seg = None  # (first rendered line, first source line) of the block that runs now.

        def close(at):
            if top and seg is not None and len(self.page.lines) > seg[0] and at > seg[1]:
                self.segments.append((seg[0], len(self.page.lines), seg[1], at - seg[1]))

        while i < len(lines):
            if top and (seg is None or seg[1] != i):
                close(i)
                seg = (len(self.page.lines), i)
            line = lines[i]
            if not line.strip():
                i += 1
                continue
            fence = FENCE.match(line)
            if fence:
                mark, lang = fence.group(2), fence.group(3)
                body = []
                i += 1
                while i < len(lines) and not lines[i].strip().startswith(mark[0] * len(mark)):
                    body.append(lines[i][len(fence.group(1)):] if lines[i].startswith(fence.group(1)) else lines[i])
                    i += 1
                i += 1
                if (lang or "").strip().lower() == "mermaid" and self.diagram:
                    self.mermaid(body, pad, width)
                else:
                    self.code(body, lang, pad, width)
                continue
            heading = HEADING.match(line)
            if heading:
                self.heading(len(heading.group(1)), heading.group(2) or "", pad, width)
                i += 1
                continue
            if RULE.match(line):
                self.blank()
                self.add(pad + ui.sgr(DIM) + "─" * width + RESET)
                self.add()
                i += 1
                continue
            if QUOTE.match(line):
                body = []
                while i < len(lines) and lines[i].strip() and (QUOTE.match(lines[i]) or not self.starts_block(lines[i])):
                    q = QUOTE.match(lines[i])
                    body.append(q.group(1) if q else lines[i])
                    i += 1
                self.quote(body, pad, width)
                continue
            item = ITEM.match(line)
            if item and (item.group(4) or item.group(3)):
                i = self.list_block(lines, i, indent, width)
                if not self.depth:
                    self.add()
                continue
            if "|" in line and i + 1 < len(lines) and TABLE_SEP.match(lines[i + 1]) and "-" in lines[i + 1]:
                rows = [split_row(line)]
                aligns = [("r" if c.endswith(":") and not c.startswith(":") else "c" if c.startswith(":") and c.endswith(":") else "l")
                          for c in split_row(lines[i + 1])]
                i += 2
                while i < len(lines) and lines[i].strip() and "|" in lines[i]:
                    rows.append(split_row(lines[i]))
                    i += 1
                self.table(rows, aligns, pad, width)
                continue
            if HTML_BLOCK.match(line):
                body = []
                while i < len(lines) and lines[i].strip():
                    body.append(lines[i])
                    i += 1
                self.html_block("\n".join(body), pad, width)
                continue
            # A paragraph: the lines up to a blank line or another block.
            body = [line.strip()]
            i += 1
            while i < len(lines) and lines[i].strip() and not self.starts_block(lines[i]):
                if re.match(r"^\s{0,3}(=+|-+)\s*$", lines[i]):
                    break
                body.append(lines[i].strip())
                i += 1
            if i < len(lines) and re.match(r"^\s{0,3}(=+|-+)\s*$", lines[i] or "") and lines[i].strip():
                self.heading(1 if "=" in lines[i] else 2, " ".join(body), pad, width)
                i += 1
                continue
            self.paragraph(body, pad, width)
        close(len(lines))
        self.nest -= 1

    def starts_block(self, line):
        if FENCE.match(line) or HEADING.match(line) or RULE.match(line) or QUOTE.match(line):
            return True
        item = ITEM.match(line)
        if item and item.group(4):
            return True
        return bool(HTML_BLOCK.match(line) and not re.match(r"^\s*<(a|b|i|em|strong|code|kbd|span|img|br)\b", line))

    def joined(self, body):
        """Join the lines of a paragraph. Two spaces or a backslash at the end
        of a line make a line break."""
        text = ""
        for n, line in enumerate(body):
            if n:
                text += "\n" if re.search(r"(  |\\)$", body[n - 1]) else " "
            text += line.rstrip("\\").rstrip() if n < len(body) - 1 else line
        return text.replace("\n", "<br>")

    def paragraph(self, body, pad, width, first="", rest="", base=""):
        self.blank()
        self.flow(inline(self.joined(body), base), pad, width, first, rest, base)
        self.add()

    def flow(self, pieces, pad, width, first="", rest="", base=""):
        """Wrap PIECES, and put each image on its own lines."""
        text = []
        lead = first
        for piece in pieces:
            if isinstance(piece[1], tuple):
                if plain_text(text).strip():
                    for line in wrap(text, width, pad + lead, pad + rest, base):
                        self.add(line)
                    lead = rest
                text = []
                self.image(piece[1], pad + (lead if lead.strip() == "" else rest), width - width_of(rest))
                lead = rest
            else:
                text.append(piece)
        if plain_text(text).strip() or not pieces:
            for line in wrap(text, width, pad + lead, pad + rest, base):
                self.add(line)

    def heading(self, level, text, pad, width):
        self.blank()
        color = HEADING_COLORS[level - 1]
        title = plain_text(inline(text)).strip()
        self.page.headings.append((level, title, len(self.page.lines)))
        icon = HEADING_ICONS[level - 1] if self.color else "#" * level + " "
        for line in wrap(inline(text, BOLD + ui.sgr(color)), width, pad + BOLD + ui.sgr(color) + icon,
                         pad + " " * width_of(icon), BOLD + ui.sgr(color)):
            self.add(line)
        if level <= 2:
            self.add(pad + ui.sgr(color if level == 1 else DIM) + ("━" if level == 1 else "─") * width + RESET)
        self.add()

    def code(self, body, lang, pad, width):
        self.blank()
        while body and not body[-1].strip():
            body.pop()
        box = bg(CODE_BG)
        label = (lang or "").strip()
        if label:
            self.add(pad + box + ui.sgr(DIM) + " " + label + " " * max(0, width - width_of(label) - 1) + RESET)
        for line in body or [""]:
            line = line.rstrip()
            while True:
                part = cut(line, width - 2) if width_of(line) > width - 2 else line
                self.add(pad + box + ui.sgr(FG) + " " + part + " " * max(0, width - 1 - width_of(part)) + RESET)
                line = line[len(part):]
                if not line or not part:
                    break
        self.add()

    def mermaid(self, body, pad, width):
        """A Mermaid diagram: its picture, when DIAGRAM gives one, or else its
        source as code, with the note that DIAGRAM gives."""
        picture, note = self.diagram("\n".join(body))
        if picture:
            self.blank()
            self.image(("img", picture, "Mermaid diagram", 0), pad, width)
            self.add()
            return
        self.code(body, "mermaid", pad, width)
        if note:
            self.page.lines.pop()
            self.page.plain.pop()
            self.add(pad + ui.sgr(DIM) + cut(note, width) + RESET)
            self.add()

    def quote(self, body, pad, width):
        self.blank()
        start = len(self.page.lines)
        inner = Renderer(width - 2, self.folder, self.image_box, self.color, self.diagram)
        inner.blocks(body, 0, width - 2)
        lines = inner.page.lines
        while lines and not CODES.sub("", lines[-1]).strip():
            lines.pop()
        shift = width_of(pad + "▎ ")
        for k, line in enumerate(lines):
            self.add(pad + ui.sgr(DIM) + "▎ " + RESET + ui.sgr(DIM) + ITALIC + line + RESET)
            if k in inner.page.links:  # The inner page knows each link, also a link to a file.
                self.page.links[len(self.page.lines) - 1] = [(a + shift, b + shift, url)
                                                             for a, b, url in inner.page.links[k]]
        for image in inner.page.images:
            image.line += start
            self.page.images.append(image)
        self.add()

    def list_block(self, lines, i, indent, width):
        """Render a list from line I. Returns the next line after the list."""
        if not self.depth:
            self.blank()
        first = ITEM.match(lines[i])
        base = len(first.group(1))
        ordered = first.group(2)[0].isdigit()
        number = None
        while i < len(lines):
            item = ITEM.match(lines[i])
            if not lines[i].strip():
                # A blank line ends the list unless an item or an indented line follows.
                nxt = next((j for j in range(i + 1, len(lines)) if lines[j].strip()), None)
                if nxt is None:
                    return nxt or len(lines)
                ni = ITEM.match(lines[nxt])
                lead = len(lines[nxt]) - len(lines[nxt].lstrip())
                if (ni and len(ni.group(1)) >= base and ni.group(2)[0].isdigit() == ordered) or lead > base + 1:
                    i += 1
                    continue
                return i
            if not item or len(item.group(1)) < base:
                if item is None and len(lines[i]) - len(lines[i].lstrip()) > base:
                    i += 1
                    continue
                return i
            if len(item.group(1)) > base + 1 or item.group(2)[0].isdigit() != ordered:
                return i
            mark = item.group(2)
            content_col = len(item.group(1)) + len(mark) + len(item.group(3) or " ")
            body = [item.group(4)]
            i += 1
            while i < len(lines):
                line = lines[i]
                if not line.strip():
                    nxt = next((j for j in range(i + 1, len(lines)) if lines[j].strip()), None)
                    if nxt is not None and len(lines[nxt]) - len(lines[nxt].lstrip()) >= content_col:
                        body.append("")
                        i += 1
                        continue
                    break
                lead = len(line) - len(line.lstrip())
                if ITEM.match(line) and lead < content_col:
                    break
                if lead < content_col and self.starts_block(line):
                    break
                body.append(line[content_col:] if lead >= content_col else line.strip())
                i += 1
            depth = indent // 2
            if mark[0].isdigit():
                number = int(mark[:-1]) if number is None else number + 1
                bullet = ui.sgr(ORANGE) + f"{number}." + RESET
            else:
                bullet = ui.sgr(PINK) + BULLETS[(depth // 2) % len(BULLETS)] + RESET
            task = TASK.match(body[0])
            if task:
                done = task.group(1).lower() == "x"
                bullet = (ui.sgr(GREEN) + "󰄵" if done else ui.sgr(DIM) + "󰄱") + RESET if self.color else ("[x]" if done else "[ ]")
                body[0] = body[0][task.end():]
            self.item(body, bullet, indent, width)
        return i

    def item(self, body, bullet, indent, width):
        pad = " " * indent
        mark = bullet + " "
        mark_w = width_of(mark)
        text = []
        rest = []
        for n, line in enumerate(body):
            if not line.strip() or (n and (self.starts_block(line) or ITEM.match(line))):
                rest = body[n:]
                break
            text.append(line.strip())
        else:
            rest = []
        if text:
            self.flow(inline(self.joined(text)), pad, width - indent, mark, " " * mark_w)
        else:
            self.add(pad + mark)
        if rest:
            self.depth += 1
            self.blocks(rest, indent + mark_w, width - mark_w)
            self.depth -= 1
            # Keep the items of a list together: no blank line after an item.
            if self.page.lines and not self.page.plain[-1].strip():
                self.page.lines.pop()
                self.page.plain.pop()

    def table(self, rows, aligns, pad, width):
        self.blank()
        ncol = max(len(r) for r in rows)
        rows = [r + [""] * (ncol - len(r)) for r in rows]
        aligns = (aligns + ["l"] * ncol)[:ncol]
        cells = [[inline(c) for c in r] for r in rows]
        widths = [max(width_of(plain_text(cells[r][c])) for r in range(len(rows))) for c in range(ncol)]
        room = width - 3 * (ncol - 1)
        while sum(widths) > room and max(widths) > 4:
            big = widths.index(max(widths))
            widths[big] -= 1
        sep = ui.sgr(DIM) + " │ " + RESET
        for r, row in enumerate(cells):
            wrapped = [self.cell_lines(row[c], widths[c], BOLD + ui.sgr(PURPLE) if r == 0 else "") for c in range(ncol)]
            height = max(len(w) for w in wrapped)
            for k in range(height):
                parts = []
                for c in range(ncol):
                    text = wrapped[c][k] if k < len(wrapped[c]) else ""
                    gap = widths[c] - width_of(text)
                    if aligns[c] == "r":
                        text = " " * gap + text
                    elif aligns[c] == "c":
                        text = " " * (gap // 2) + text + " " * (gap - gap // 2)
                    else:
                        text = text + " " * gap
                    parts.append(text)
                self.add(pad + sep.join(parts) + RESET)
            if r == 0:
                self.add(pad + ui.sgr(DIM) + "─┼─".join("─" * w for w in widths) + RESET)
        self.add()

    def cell_lines(self, pieces, cell_width, base):
        pieces = [(t, s) if isinstance(s, str) else ("[" + (s[2] or "image") + "]", ui.sgr(DIM)) for t, s in pieces]
        return [line.rstrip() for line in wrap(pieces, max(1, cell_width), "", "", base)] or [""]

    def html_block(self, text, pad, width):
        """Simple HTML: the images, the line breaks, and the text. Comments and
        other tags are left out. A table row of images becomes a row of images
        side by side, with the caption of each under it, as on GitHub."""
        text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
        for n, part in enumerate(re.split(r"(<tr\b[^>]*>.*?</tr>)", text, flags=re.I | re.S)):
            cells = re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", part, flags=re.I | re.S) if n % 2 else []
            if cells and all(re.search(r"<img\b", c, re.I) for c in cells):
                self.grid_row(cells, pad, width)
            else:
                self.html_text(part, pad, width)

    def grid_row(self, cells, pad, width):
        gap = 2
        count = len(cells)
        cell_w = max(8, (width - gap * (count - 1)) // count)
        columns, start = [], len(self.page.lines)
        found = []
        for cell in cells:
            img = attrs(re.search(r"<img\b[^>]*>", cell, re.I).group(0))
            src = img.get("src", "")
            path = "" if re.match(r"^[a-z]+:", src, re.I) else os.path.normpath(os.path.join(self.folder, src))
            box = self.image_box(path, cell_w, 0) if path and os.path.isfile(path) else None
            found.append((path, box, img.get("alt", "")))
        height = max((box[1] for _, box, _ in found if box), default=0)
        for c, (cell, (path, box, alt)) in enumerate(zip(cells, found)):
            lines = [""] * height
            if box:
                image = Image(path, start, box[0], box[1], alt)
                image.col = width_of(pad) + c * (cell_w + gap)
                self.page.images.append(image)
            else:
                lines = [ui.sgr(DIM) + "󰋩 " + cut(alt or os.path.basename(path) or "image", cell_w - 2) + RESET] + lines
            caption = re.sub(r"<img\b[^>]*>", "", cell, flags=re.I)
            pieces = inline(re.sub(r"\s+", " ", caption).strip(), ui.sgr(DIM))
            while pieces and pieces[0][0] in ("\n", ""):
                pieces.pop(0)
            if plain_text(pieces).strip():
                for line in wrap(pieces, cell_w, "", "", ui.sgr(DIM)):
                    lines.append(" " * ((cell_w - width_of(line)) // 2) + line)
            columns.append(lines)
        for k in range(max(len(col) for col in columns)):
            row = []
            for col in columns:
                text = col[k] if k < len(col) else ""
                row.append(text + " " * max(0, cell_w - width_of(text)))
            self.add(pad + (" " * gap).join(row).rstrip() + RESET)
        self.add()

    def html_text(self, text, pad, width):
        text = re.sub(r"</?(table|thead|tbody|tr|picture|source|details)\b[^>]*>", "\n", text, flags=re.I)
        text = re.sub(r"<(td|th)\b[^>]*>", "\n", text, flags=re.I)
        text = re.sub(r"</(td|th)>", "\n", text, flags=re.I)
        text = re.sub(r"<summary\b[^>]*>(.*?)</summary>", r"\n**\1**\n", text, flags=re.I | re.S)
        heading = re.compile(r"<h([1-6])\b[^>]*>(.*?)</h\1>", re.I | re.S)
        parts = heading.split(text)
        for n in range(0, len(parts), 3):
            chunk = parts[n]
            for para in re.split(r"\n\s*\n|\n", chunk):
                para = para.strip()
                if not para or re.fullmatch(r"(</?\w+[^>]*>\s*)+", para) and "<img" not in para.lower() and "<br" not in para.lower():
                    continue
                self.blank()
                self.flow(inline(para), pad, width)
            if n + 2 < len(parts):
                self.heading(int(parts[n + 1]), re.sub(r"<[^>]+>", "", parts[n + 2]).strip(), pad, width)
        self.add()

    def image(self, info, pad, width):
        _, src, alt, px_width = info
        path = ""
        if src and not re.match(r"^[a-z]+:", src, re.I):
            path = os.path.normpath(os.path.join(self.folder, unescape(src).split("#")[0].split("?")[0]))
        box = self.image_box(path, width, px_width) if path and os.path.isfile(path) else None
        indent = width_of(pad)
        if box:
            cols, rows = box
            self.page.images.append(Image(path, len(self.page.lines), cols, rows, alt))
            self.page.images[-1].col = indent
            for _ in range(rows):
                self.add()
        else:
            name = alt or os.path.basename(src) or "image"
            self.add(pad + ui.sgr(DIM) + "󰋩 " + RESET + ui.sgr(DIM) + cut(name, width - 2) + RESET
                     if self.color else pad + cut("[image: " + name + "]", width))


def render(text, width, folder=".", image_box=None, color=True, diagram=None):
    """Render the Markdown TEXT for WIDTH cells. IMAGE_BOX(path, width, px)
    gives the (cols, rows) of an image that the terminal can show, or None.
    With COLOR False, the lines have no codes. DIAGRAM(source) gives the
    (picture, note) of a Mermaid diagram: the path of its PNG file, or None
    and a line to show under its source."""
    width = max(20, width)
    return Renderer(width, folder, image_box or (lambda path, width, px: None), color, diagram).render(text)
