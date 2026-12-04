"""Proof of concept for issue 440: a fast read-only code viewer, standard
library only. NOT wired into hopen or the release.

Parts: a small regex tokenizer for the common languages (highlight), the git
change marks of a file (git_marks), and a pager in the style of reader.py
(Viewer). Run it from the repository:

    python3 lib/hopen/viewer.py FILE            # the pager
    python3 lib/hopen/viewer.py --bench FILE    # timings, no terminal needed
    python3 lib/hopen/viewer.py --bench --bat FILE   # same, with bat output

Keys: j k, space b, d u, g G, ] [ (next, previous change), : (go to line),
/ n N (search), q.
"""
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import termios
import time
import tty

# The colors of the dark palette of mode.py (Dracula). A real build reads
# mode.PALETTES[mode.current(home)] instead.
COLORS = {"kw": "#ff79c6", "str": "#f1fa8c", "num": "#bd93f9", "com": "#6272a4", "fn": "#50fa7b",
          "type": "#8be9fd", "var": "#ffb86c", "head": "#bd93f9"}
GUTTER = {"add": "#50fa7b", "chg": "#f1fa8c", "del": "#ff5555"}
RESET = "\033[0m"


def sgr(color):
    h = color.lstrip("#")
    return "\033[38;2;%d;%d;%dm" % (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


PAINT = {name: sgr(color) for name, color in COLORS.items()}

# ---------------------------------------------------------------------------
# The tokenizer. One master regex for each language, one pass for each line.
# State between lines: None, or (closer, style) for a block comment or a
# string that goes over many lines.

C_KEYS = ("if else for while do switch case default break continue return goto sizeof typedef struct enum union "
          "const static extern void int char long short float double unsigned signed class public private "
          "protected new delete this namespace using template typename try catch throw nullptr true false")
SPECS = {
    "python": dict(
        line=("#",), multi=(('"""', '"""', "str"), ("'''", "'''", "str")), quotes="\"'",
        keys="and as assert async await break class continue def del elif else except finally for from global "
             "if import in is lambda nonlocal not or pass raise return try while with yield match case "
             "True False None self cls"),
    "js": dict(
        line=("//",), multi=(("/*", "*/", "com"), ("`", "`", "str")), quotes="\"'",
        keys="abstract async await break case catch class const continue debugger default delete do else enum "
             "export extends finally for from function if implements import in instanceof interface let new of "
             "private protected public readonly return static super switch this throw try type typeof var void "
             "while with yield true false null undefined as"),
    "go": dict(
        line=("//",), multi=(("/*", "*/", "com"), ("`", "`", "str")), quotes="\"'",
        keys="break case chan const continue default defer else fallthrough for func go goto if import "
             "interface map package range return select struct switch type var true false nil"),
    "rust": dict(
        line=("//",), multi=(("/*", "*/", "com"),), quotes="\"",
        keys="as async await break const continue crate dyn else enum extern fn for if impl in let loop match "
             "mod move mut pub ref return self Self static struct super trait type unsafe use where while "
             "true false"),
    "swift": dict(
        line=("//",), multi=(("/*", "*/", "com"), ('"""', '"""', "str")), quotes="\"",
        keys="actor associatedtype async await break case catch class continue default defer deinit do else "
             "enum extension fallthrough false fileprivate for func guard if import in init inout internal is "
             "let nil open operator private protocol public repeat rethrows return self Self static struct "
             "subscript super switch throw throws true try typealias var where while"),
    "c": dict(line=("//",), multi=(("/*", "*/", "com"),), quotes="\"'", keys=C_KEYS),
    "shell": dict(
        line=("#",), multi=(), quotes="\"'", var=True,
        keys="if then else elif fi for while until do done case esac in function select return exit local "
             "export readonly declare set unset shift break continue true false"),
    "json": dict(line=(), multi=(), quotes="\"", keys="true false null", key=True),
    "yaml": dict(line=("#",), multi=(), quotes="\"'", keys="true false null yes no", key=True),
    "toml": dict(line=("#",), multi=(('"""', '"""', "str"), ("'''", "'''", "str")), quotes="\"'",
                 keys="true false", key=True, head=True),
}
EXT = {
    "py": "python", "pyi": "python", "js": "js", "mjs": "js", "cjs": "js", "jsx": "js", "ts": "js", "tsx": "js",
    "go": "go", "rs": "rust", "swift": "swift", "c": "c", "h": "c", "cc": "c", "cpp": "c", "hpp": "c",
    "java": "c", "sh": "shell", "bash": "shell", "zsh": "shell", "json": "json", "yaml": "yaml",
    "yml": "yaml", "toml": "toml",
}


def language_of(path, first_line=""):
    ext = os.path.splitext(path)[1].lstrip(".").lower()
    if ext in EXT:
        return EXT[ext]
    if first_line.startswith("#!"):
        for word, lang in (("python", "python"), ("node", "js"), ("sh", "shell")):
            if word in first_line:
                return lang
    return None


_COMPILED = {}


def compile_spec(lang):
    """(regex, words, openers) for LANG. Groups: ml (multi-line opener), c
    (line comment), s (string), n (number), h (toml table), v (shell
    variable), k (key), w (word)."""
    if lang in _COMPILED:
        return _COMPILED[lang]
    spec = SPECS[lang]
    parts = []
    openers = {}
    if spec["multi"]:
        for opener, closer, style in spec["multi"]:
            openers[opener] = (closer, style)
        parts.append("(?P<ml>" + "|".join(re.escape(o) for o in sorted(openers, key=len, reverse=True)) + ")")
    if spec["line"]:
        parts.append("(?P<c>" + "|".join(re.escape(p) for p in spec["line"]) + r".*)")
    if spec.get("head"):
        parts.append(r"(?P<h>^\s*\[\[?[^\]\n]*\]\]?)")
    if spec.get("key"):
        parts.append(r"(?P<k>(?:\"(?:\\.|[^\"\\])*\"|'[^']*'|[\w.-]+)(?=\s*[:=](?:\s|$|\{|\[)))")
    quotes = spec["quotes"]
    parts.append("(?P<s>" + "|".join(f"{q}(?:\\\\.|[^{q}\\\\])*{q}?" for q in quotes) + ")")
    parts.append(r"(?P<n>\b0[xXbBoO][0-9a-fA-F_]+\b|\b\d[\d_]*(?:\.\d+)?(?:[eE][+-]?\d+)?\b)")
    if spec.get("var"):
        parts.append(r"(?P<v>\$(?:\{[^}]*\}|\w+|[@#?$!*0-9]))")
    parts.append(r"(?P<w>[A-Za-z_][A-Za-z0-9_]*)")
    result = (re.compile("|".join(parts)), frozenset(spec["keys"].split()), openers)
    _COMPILED[lang] = result
    return result


def highlight(lines, lang):
    """The lines as strings with terminal color codes. LINES have no newline
    and no tabs. The only state between lines is a block comment or a string
    that is still open."""
    regex, words, openers = compile_spec(lang)
    out = []
    state = None  # (closer, style name)
    paint = PAINT
    for line in lines:
        if not line:
            out.append(line)
            continue
        parts = []
        pos = 0
        if state:
            closer, style = state
            end = line.find(closer)
            if end < 0:
                out.append(paint[style] + line + RESET)
                continue
            end += len(closer)
            parts.append(paint[style] + line[:end] + RESET)
            pos, state = end, None
        while True:
            m = regex.search(line, pos)
            if not m:
                break
            kind = m.lastgroup
            start, end = m.span()
            if start > pos:
                parts.append(line[pos:start])
            text = m.group()
            if kind == "w":
                if text in words:
                    parts.append(paint["kw"] + text + RESET)
                elif line.startswith("(", end):
                    parts.append(paint["fn"] + text + RESET)
                elif text[0].isupper():
                    parts.append(paint["type"] + text + RESET)
                else:
                    parts.append(text)
            elif kind == "ml":
                closer, style = openers[text]
                close_at = line.find(closer, end)
                if close_at < 0:
                    parts.append(paint[style] + line[start:] + RESET)
                    state = (closer, style)
                    end = len(line)
                else:
                    end = close_at + len(closer)
                    parts.append(paint[style] + line[start:end] + RESET)
            else:
                style = {"c": "com", "s": "str", "n": "num", "h": "head", "v": "var", "k": "fn"}[kind]
                parts.append(paint[style] + text + RESET)
            pos = end
        if pos < len(line):
            parts.append(line[pos:])
        out.append("".join(parts))
    return out


# ---------------------------------------------------------------------------
# bat as the highlighter (option b): one run for each file.

def bat_highlight(path):
    out = subprocess.run(["bat", "--color=always", "--style=plain", "--paging=never", "--tabs=4", path],
                         capture_output=True, text=True, errors="replace").stdout
    return out.split("\n")[:-1] if out.endswith("\n") else out.split("\n")


# ---------------------------------------------------------------------------
# The git changes of the file.

HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def git_marks(path):
    """{line number: "add" | "chg" | "del"} from git diff -U0 against HEAD.
    "del" is on the line above the removed lines (line 1 for a removal at the
    top). An untracked file has no marks. A folder with no repository, or a
    file with no change, gives {}."""
    folder, name = os.path.split(os.path.abspath(path))
    try:
        out = subprocess.run(["git", "-C", folder, "diff", "--no-color", "-U0", "HEAD", "--", name],
                             capture_output=True, text=True, errors="replace", timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return {}
    marks = {}
    for line in out.splitlines():
        m = HUNK.match(line)
        if not m:
            continue
        old_n = int(m.group(2)) if m.group(2) is not None else 1
        start = int(m.group(3))
        new_n = int(m.group(4)) if m.group(4) is not None else 1
        if new_n == 0:
            marks[max(start, 1)] = "del"
        else:
            kind = "add" if old_n == 0 else "chg"
            for n in range(start, start + new_n):
                marks[n] = kind
    return marks


# ---------------------------------------------------------------------------
# The pager.

CSI = re.compile(r"\033\[[0-9;]*m")


def clip(text, width):
    """TEXT cut to WIDTH visible cells; the color codes stay whole."""
    out, seen, pos = [], 0, 0
    for m in CSI.finditer(text):
        chunk = text[pos:m.start()]
        if seen + len(chunk) >= width:
            out.append(chunk[:width - seen])
            return "".join(out) + RESET
        out.append(chunk)
        seen += len(chunk)
        out.append(m.group())
        pos = m.end()
    out.append(text[pos:pos + max(0, width - seen)])
    return "".join(out)


def load(path, use_bat=False):
    """(plain lines, colored lines, marks)."""
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    plain = text.expandtabs(4).split("\n")
    if plain and plain[-1] == "":
        plain.pop()
    lang = language_of(path, plain[0] if plain else "")
    if use_bat:
        colored = bat_highlight(path)
    elif lang:
        colored = highlight(plain, lang)
    else:
        colored = plain
    return plain, colored, git_marks(path)


class Viewer:
    def __init__(self, path, use_bat=False):
        self.path = path
        self.plain, self.lines, self.marks = load(path, use_bat)
        self.top = 0
        self.rows, self.cols = shutil.get_terminal_size((80, 24))
        self.width = len(str(len(self.lines))) + 1
        self.changes = sorted(self.marks)
        self.message = ""
        self.query = ""

    def frame(self):
        """One screen as one string, in one synchronized update."""
        h = self.rows - 1
        out = ["\033[?2026h\033[H"]
        for y in range(h):
            k = self.top + y
            out.append("\033[2K")
            if k < len(self.lines):
                mark = self.marks.get(k + 1)
                if mark == "del":
                    g = sgr(GUTTER["del"]) + "▁" + RESET
                elif mark:
                    g = sgr(GUTTER[mark]) + "▎" + RESET
                else:
                    g = " "
                num = f"{k + 1:>{self.width}}"
                out.append(f"{g}{PAINT['com']}{num}{RESET} " + clip(self.lines[k], self.cols - self.width - 3))
            out.append("\r\n" if y < h - 1 else "")
        total = len(self.lines)
        pct = 100 if total <= h else min(100, (self.top + h) * 100 // total)
        status = f" {os.path.basename(self.path)}  {self.top + 1}/{total}  {pct}%  {len(self.changes)} changes {self.message}"
        out.append(f"\033[{self.rows};1H\033[7m" + status[:self.cols].ljust(self.cols) + RESET + "\033[?2026l")
        return "".join(out)

    def go(self, top):
        self.top = max(0, min(top, max(0, len(self.lines) - (self.rows - 1))))

    def next_change(self, step):
        """Jump to the first line of the next or previous block of changes."""
        here = self.top + 4  # the line that the jump put 3 rows below the top
        starts = [n for n in self.changes if n - 1 not in self.marks]
        found = [n for n in starts if n > here] if step > 0 else [n for n in starts if n < here][::-1]
        if not found:
            self.message = "no more changes"
            return
        self.message = ""
        self.go(found[0] - 4)

    def search(self, step):
        if not self.query:
            return
        n = len(self.plain)
        for i in range(1, n + 1):
            k = (self.top + i * step) % n
            if self.query in self.plain[k]:
                self.go(k - 3)
                return
        self.message = "not found"

    def ask(self, prompt):
        text = ""
        while True:
            sys.stdout.write(f"\033[{self.rows};1H\033[2K{prompt}{text}")
            sys.stdout.flush()
            ch = os.read(0, 1).decode("utf-8", "replace")
            if ch in ("\r", "\n"):
                return text
            if ch in ("\033", "\x03"):
                return ""
            if ch == "\x7f":
                text = text[:-1]
            else:
                text += ch

    def key(self, ch):
        h = self.rows - 1
        self.message = ""
        if ch == "q":
            return False
        if ch in ("j", "\x0e"):
            self.go(self.top + 1)
        elif ch in ("k", "\x10"):
            self.go(self.top - 1)
        elif ch == " ":
            self.go(self.top + h)
        elif ch == "b":
            self.go(self.top - h)
        elif ch == "d":
            self.go(self.top + h // 2)
        elif ch == "u":
            self.go(self.top - h // 2)
        elif ch == "g":
            self.go(0)
        elif ch == "G":
            self.go(len(self.lines))
        elif ch == "]":
            self.next_change(1)
        elif ch == "[":
            self.next_change(-1)
        elif ch == ":":
            n = self.ask(":")
            if n.isdigit():
                self.go(int(n) - 1)
        elif ch == "/":
            self.query = self.ask("/")
            self.search(1)
        elif ch == "n":
            self.search(1)
        elif ch == "N":
            self.search(-1)
        return True

    def wheel_or_arrow(self, data):
        """Mouse wheel (SGR 1006) and arrow keys; returns the lines to scroll."""
        if data in ("\033[A", "\033OA"):
            return -1
        if data in ("\033[B", "\033OB"):
            return 1
        if data in ("\033[6~",):
            return self.rows - 1
        if data in ("\033[5~",):
            return -(self.rows - 1)
        m = re.match(r"\033\[<(\d+);\d+;\d+M", data)
        if m and m.group(1) == "64":
            return -3
        if m and m.group(1) == "65":
            return 3
        return 0

    def run(self):
        saved = termios.tcgetattr(0)
        tty.setraw(0)
        w = sys.stdout.write
        w("\033[?1049h\033[?25l\033[?1000h\033[?1006h\033[2J")
        signal.signal(signal.SIGWINCH, lambda *_: None)
        try:
            while True:
                self.rows, self.cols = shutil.get_terminal_size((80, 24))
                w(self.frame())
                sys.stdout.flush()
                select.select([0], [], [])
                data = os.read(0, 4096).decode("utf-8", "replace")
                # Wheel events that came together are one scroll, one frame.
                delta = 0
                for chunk in re.findall(r"\033\[<\d+;\d+;\d+[Mm]|\033\[[0-9;]*[A-Za-z~]|\033O.|[^\033]", data):
                    step = self.wheel_or_arrow(chunk)
                    if step:
                        delta += step
                    elif not self.key(chunk):
                        return
                if delta:
                    self.go(self.top + delta)
        finally:
            w("\033[?1000l\033[?1006l\033[?25h\033[?1049l")
            sys.stdout.flush()
            termios.tcsetattr(0, termios.TCSADRAIN, saved)


# ---------------------------------------------------------------------------
# The benchmark.

def bench(path, use_bat):
    import resource
    t0 = time.perf_counter()
    plain, colored, marks = load(path, use_bat)
    t_load = time.perf_counter() - t0
    v = Viewer.__new__(Viewer)
    v.path, v.plain, v.lines, v.marks = path, plain, colored, marks
    v.top, v.rows, v.cols, v.message, v.query = 0, 50, 120, "", ""
    v.width = len(str(len(colored))) + 1
    v.changes = sorted(marks)
    t1 = time.perf_counter()
    first = v.frame()
    t_first = time.perf_counter() - t0
    t2 = time.perf_counter()
    frames = 0
    for top in range(0, len(colored), 3):  # a wheel scroll: 3 lines for each frame
        v.top = top
        v.frame()
        frames += 1
    t_scroll = time.perf_counter() - t2
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rss_mb = rss / 1048576 if sys.platform == "darwin" else rss / 1024
    print(f"lines={len(colored)} marks={len(marks)} load+highlight+git={t_load * 1000:.0f}ms "
          f"first_frame_total={t_first * 1000:.0f}ms frames={frames} "
          f"per_frame={t_scroll / max(frames, 1) * 1000:.3f}ms scroll_all={t_scroll * 1000:.0f}ms "
          f"rss={rss_mb:.0f}MB frame_bytes={len(first)}")


def main(argv):
    use_bat = "--bat" in argv
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    if "--bench" in argv:
        bench(args[0], use_bat)
        return 0
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        plain, colored, _ = load(args[0], use_bat)
        sys.stdout.write("\n".join(colored) + "\n")
        return 0
    Viewer(args[0], use_bat).run()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
