"""The symbols and the blocks of a file, with no language server: what "go to
symbol", the outline, and folding use. The code viewer and the Markdown reader
share it.

scan(lines, language) reads the lines once and returns a Scan:

- symbols: the definitions of the file in order, each a Symbol with its kind,
  its name, its level, the index of its parent in the list, and the last line
  of its body. The patterns are the table DEFS of syntax.py. The tokenizer
  says whether a line starts inside a block comment or a string, and a
  definition there does not count. Indentation, braces, or the headings (the
  table BLOCKS) give the body and so the parent of each symbol: a method shows
  under its class.
- folds: {first line: last line} of each block that has a body of at least one
  line, also a block that is not a symbol (an if or a for). A closed fold hides
  the lines after the first line, up to the last line.

All the line numbers are indexes from 0. The scan has no limit of time, so a
caller runs it in a thread, after the first frame. The module imports only
syntax and the standard library.
"""
import bisect
import re
from collections import namedtuple

from . import syntax

CAP = 5000  # The scan reads only the first CAP characters of a line.
MOST = 1000000  # A file with more lines has no symbols and no folds.
Symbol = namedtuple("Symbol", "line name kind level parent end")

# The glyph of a kind (a Nerd Font codicon), and the letter that stands for it
# when the icons are off. The color of a kind is a style of mode.SYNTAX.
KINDS = {
    "function": ("", "f", "fn"), "method": ("", "m", "fn"), "class": ("", "C", "type"),
    "struct": ("", "S", "type"), "enum": ("", "E", "type"), "interface": ("", "I", "type"),
    "module": ("", "M", "kw"), "type": ("", "T", "type"), "constant": ("", "c", "var"),
    "variable": ("", "v", "var"), "property": ("", "p", "var"), "table": ("", "t", "head"),
    "heading": ("", "#", "head"),
}
TOP = ("module",)  # A symbol of these kinds can hold methods without being a class.
HOLDERS = ("class", "struct", "interface", "module", "enum")

_COMPILED = {}
_BRACES = re.compile(r"[{}\[\]]")
_BRACES_PLAIN = re.compile(r"[{}]")
_MARKERS = re.compile(r"[\"'`#]|//|/\*|--")


class Scan:
    """The result of scan(): symbols, folds, and the sorted first lines of the
    folds."""

    def __init__(self, symbols, folds):
        self.symbols = symbols
        self.folds = folds
        self.starts = sorted(folds)
        self.lines = [s.line for s in symbols]
        self.tops = [n for n, s in enumerate(symbols) if s.parent < 0]

    def current(self, line):
        """The index of the innermost symbol that holds LINE, or -1."""
        n = bisect.bisect_right(self.lines, line) - 1
        symbols = self.symbols
        while n >= 0 and symbols[n].end < line:
            n = symbols[n].parent
        return n

    def top_level(self, line, step):
        """The line of the next (STEP 1) or the previous (STEP -1) symbol of the
        top level, from LINE, or None."""
        found = [self.symbols[n].line for n in self.tops]
        if step > 0:
            at = bisect.bisect_right(found, line)
            return found[at] if at < len(found) else None
        at = bisect.bisect_left(found, line) - 1
        return found[at] if at >= 0 else None

    def fold_at(self, line, closed=()):
        """The first line of the fold to open or close for LINE: the closed
        fold that hides or starts at LINE, else the innermost fold that holds
        it. None when no fold does."""
        folds, starts = self.folds, self.starts
        at = bisect.bisect_right(starts, line) - 1
        best = None
        for _ in range(4000):
            if at < 0:
                break
            start = starts[at]
            if folds[start] >= line:
                if start in closed:
                    best = start  # An outer closed fold hides the inner ones.
                elif best is None:
                    best = start
                    if not closed:
                        return best
            at -= 1
        return best


def compiled(language):
    """(expression, kinds) of the definitions of LANGUAGE, or None. The
    expression is one alternation, so that a line is matched once."""
    if language in _COMPILED:
        return _COMPILED[language]
    rows = syntax.DEFS.get(language)
    found = None
    if rows:
        parts, kinds = [], []
        for i, (kind, pattern) in enumerate(rows):
            parts.append("(?P<k%d>%s)" % (i, pattern.replace("(?P<n>", "(?P<n%d>" % i)))
            kinds.append(kind)
        found = (re.compile("|".join(parts)), kinds)
    _COMPILED[language] = found
    return found


def match_definition(text, language):
    """(start, end) of the name of a function or a method that the line TEXT
    defines in LANGUAGE, by the patterns of DEFS, or None."""
    regex, kinds = compiled(language)
    m = regex.match(text)
    if not m:
        return None
    for i, kind in enumerate(kinds):
        if m.group("k%d" % i) is not None and kind in ("function", "method"):
            return m.span("n%d" % i)
    return None


def masked(text, state, lexer):
    """TEXT with the comments and the strings replaced by spaces, for a line
    that starts in STATE."""
    chars = list(text)
    for start, end, style in lexer.line(text, state)[0]:
        if style in syntax.HIDDEN:
            chars[start:end] = " " * (end - start)
    return "".join(chars)


def scan(lines, language, step=None):
    """The Scan of LINES, a list of text, in LANGUAGE (a key of
    syntax.LANGUAGES). STEP, when given, is called every 256 lines:
    a thread uses it to give the main loop its time."""
    total = len(lines)
    if language not in syntax.LANGUAGES or total > MOST:
        return Scan([], {})
    lexer = syntax.lexer(language)
    rows = compiled(language)
    blocks = syntax.BLOCKS.get(language, "brace")
    keep = syntax.LEVELS.get(language, 0)
    comment = tuple(syntax.LANGUAGES[language]["line"])
    json_like = language == "json"
    match = rows[0].match if rows else None
    kinds = rows[1] if rows else ()
    has_state = lexer.has_state
    candidates = []  # (line, kind, name, level)
    folds = {}
    stack = []  # indent: (indent, first line); brace: the first line of each open { or [
    last = -1  # The last line that has text.
    state = None
    braces = _BRACES if json_like else _BRACES_PLAIN
    marker = _MARKERS.search
    for i in range(total):
        text = lines[i]
        if len(text) > CAP:
            text = text[:CAP]
        if step is not None and i % 256 == 255:
            step()
        before = state
        if has_state:
            state = lexer.state_after(text, state)
        stripped = text.lstrip()
        if not stripped:
            continue
        inside = before is not None
        level = 0
        if blocks == "indent":
            if inside or (comment and stripped.startswith(comment)):
                if inside:
                    last = i
                continue
            indent = len(text) - len(stripped)
            while stack and stack[-1][0] >= indent:
                first = stack.pop()[1]
                if last > first:
                    folds[first] = last
            level = len(stack)
            stack.append((indent, i))
        elif blocks == "brace":
            level = max(0, len(stack) - 1) if keep else len(stack)  # JSON: the root object is no level.
            if "{" in text or "}" in text or (json_like and ("[" in text or "]" in text)):
                shown = masked(text, before, lexer) if inside or marker(text) else text
                events = braces.findall(shown)
                allman = stripped.startswith("{") and last >= 0 and last not in stack
                opened = 0
                for n, ch in enumerate(events):
                    if ch in "{[":
                        stack.append(last if allman and not opened else i)
                        opened += 1
                    elif stack:
                        first = stack.pop()
                        if first < i:
                            end = i - 1 if any(e in "{[" for e in events[n + 1:]) else i
                            if end > first and end > folds.get(first, 0):
                                folds[first] = end
        last = i
        if match is not None and not inside:
            found = match(text)
            if found:
                n = int(found.lastgroup[1:])
                name = found.group("n%d" % n)
                if name and (not keep or level < keep):
                    candidates.append((i, kinds[n], name.strip(), level))
    if blocks == "indent":
        for _, first in stack:
            if last > first:
                folds[first] = last
    return build(lines, candidates, folds, blocks)


def build(lines, candidates, folds, blocks):
    """The Scan from the candidates: the end, the parent, and the kind of each."""
    if blocks == "heading":
        folds = {}
        heads = [(i, kind, name, section_level(kind, name, lines[i])) for i, kind, name, _ in candidates]
        for n, (i, kind, name, level) in enumerate(heads):
            end = len(lines) - 1
            for j, _, _, other in heads[n + 1:]:
                if other <= level:
                    end = j - 1
                    break
            while end > i and not lines[end].strip():
                end -= 1
            if end > i:
                folds[i] = end
        candidates = [(i, kind, name, level) for i, kind, name, level in heads]
    symbols, stack = [], []
    for i, kind, name, level in candidates:
        end = max(folds.get(i, i), i)
        while stack and symbols[stack[-1]].end < i:
            stack.pop()
        parent = stack[-1] if stack else -1
        if kind == "function" and parent >= 0 and symbols[parent].kind in HOLDERS:
            kind = "method"
        symbols.append(Symbol(i, name, kind, len(stack) if blocks != "heading" else level - 1 if level else 0,
                              parent, end))
        stack.append(len(symbols) - 1)
    return Scan(symbols, folds)


def section_level(kind, name, text):
    """The level of a heading symbol: the number of # of a Markdown heading, the
    dots of a TOML table plus one, or 1."""
    if kind == "heading":
        return len(text.lstrip()) - len(text.lstrip().lstrip("#"))
    if kind == "table":
        return name.strip("[] ").count(".") + 1
    return 1
