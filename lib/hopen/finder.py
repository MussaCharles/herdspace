"""Search in the lines of a file, fast, for the code viewer.

The old way made a list of every match of every line. A search for a short
word in a file of 100,000 lines made a list of a million entries. This finder
keeps the whole text in one string, and asks Python to find one match at a
time (str.find and str.rfind run in C), so a search costs about the time of
one scan, and a jump to the next match costs almost nothing. The count of
matches is str.count. Only the lines on the screen need their matches, for the
marks.

The search ignores case, unless the query has a capital letter (smart case).
An offset is a place in the whole text, where the lines are joined with "\n".

This module imports only the standard library.
"""
import bisect
import re


class Finder:
    def __init__(self, lines):
        self.lines = lines
        self.text = None  # The lines joined with "\n", made at the first search.
        self.low = None  # The same text in lower case, made once, with the same length (or "" when it is not).
        self.needle = ""
        self.fold = False
        self.hay = ""  # The text to search: TEXT, or its lower case version.
        self.found = None  # Every offset, only for a text that changes length in lower case.
        self.count = 0

    def prepare(self):
        if self.text is None:
            self.text = "\n".join(self.lines)

    def set(self, query):
        """Search for QUERY. Returns the number of matches."""
        self.needle, self.found = query, None
        self.fold = bool(query) and query == query.lower()
        if not query:
            self.hay, self.count = "", 0
            return 0
        self.prepare()
        if self.fold:
            self.needle = query.lower()
            if self.low is None:
                low = self.text.lower()
                self.low = low if len(low) == len(self.text) else ""
            self.hay = self.low
            if not self.low:
                # A few characters change their length in lower case, so the
                # offsets would not fit. Search with a pattern instead.
                self.hay = self.text
                self.found = [m.start() for m in re.finditer(re.escape(query), self.text, re.I)]
        else:
            self.hay = self.text
        if self.found is not None:
            self.count = len(self.found)
        else:
            self.count = self.hay.count(self.needle)
        return self.count

    def offset(self, line, col=0):
        """The offset of the column COL of the line LINE (from 0)."""
        return sum(map(len, self.lines[:line])) + line + col

    def place(self, offset):
        """(line, column) of OFFSET, both from 0."""
        line = self.text.count("\n", 0, offset)
        return line, offset - (self.text.rfind("\n", 0, offset) + 1)

    def after(self, offset):
        """The offset of the first match that starts at OFFSET or later, or
        -1."""
        if self.found is not None:
            i = bisect.bisect_left(self.found, offset)
            return self.found[i] if i < len(self.found) else -1
        return self.hay.find(self.needle, offset)

    def before(self, offset):
        """The offset of the last match that starts before OFFSET, or -1."""
        if self.found is not None:
            i = bisect.bisect_left(self.found, offset)
            return self.found[i - 1] if i else -1
        if offset <= 0:
            return -1
        # A match that starts before OFFSET may end after it: let it.
        return self.hay.rfind(self.needle, 0, offset - 1 + len(self.needle))

    def number(self, offset):
        """The number of the match at OFFSET, from 1."""
        if self.found is not None:
            return bisect.bisect_left(self.found, offset) + 1
        return self.hay.count(self.needle, 0, offset) + 1

    def on_line(self, k):
        """The matches in the line K (from 0): [(start, end)] in the line."""
        if not self.needle:
            return []
        text = self.lines[k]
        if self.found is not None:
            return [(m.start(), m.end()) for m in re.finditer(re.escape(self.needle), text, re.I)]
        hay = text.lower() if self.fold else text
        if self.needle not in hay or len(hay) != len(text):
            return []
        out, start, size = [], hay.find(self.needle), max(1, len(self.needle))
        while start >= 0:
            out.append((start, start + len(self.needle)))
            start = hay.find(self.needle, start + size)
        return out
