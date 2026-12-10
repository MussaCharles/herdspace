"""The look of the menus, like a Herdr popup, and the questions: a choice, a
text, a yes or no, and a pick of folders.

A menu uses fzf if it is installed and the terminal can draw it. Else it shows
a numbered menu. The items come on stdin, so each answer comes from the
terminal, /dev/tty.
"""
import os
import re
import sys

from . import core

# The colors of the Herdr theme of the setup: Dracula, with the herdspace
# colors of [theme.custom] in config/herdr/config.toml. ui.sh has the same
# values while the move to Python goes on. mode.apply changes them for the
# light mode and the auto mode. An empty color is the color of the terminal.
UI_BG = "#282a36"
UI_ROW = "#45475a"
UI_FG = "#f8f8f2"
UI_DIM = "#6272a4"
UI_ACCENT = "#bd93f9"
UI_POINTER = "#ff79c6"
# The letters that match the search: white, bold, and underlined. No group
# uses white, so the hits stand out in each row.
UI_MATCH = "#ffffff"
UI_MARK = "#50fa7b"
# The background of the status lines. None: UI_ROW. The Neovim style sets it (StatusLine).
UI_STATUS = None
# The lazygit look (mode.py) draws a rounded frame around each screen (pager.py).
# FRAME turns it on, and UI_FOCUS is the color of the border of the pane with the focus.
FRAME = False
UI_FOCUS = "#50fa7b"

GROUP_COLORS = {
    "Projects": "#50fa7b",
    "Workspace and tabs": "#8be9fd",
    "Layout": "#f1fa8c",
    "Agents": "#ff79c6",
    "Files": "#ffb86c",
    "Git": "#ff5555",
    "Sessions": "#bd93f9",
    "Herdr": "#4e82ef",
    "herdspace": "#a78bfa",
    "Network": "#a4ffff",
    "Docker": "#38bdf8",
    "System": "#94e2a8",
}
RESET = "\033[0m"


def ui_color():
    """True when the menus can use color: not with NO_COLOR."""
    return not os.environ.get("NO_COLOR")


def sgr(color):
    """The terminal code for the text color COLOR, for example #ff79c6. An
    empty COLOR is the text color of the terminal."""
    if not color:
        return "\033[39m"
    h = color.lstrip("#")
    return "\033[38;2;%d;%d;%dm" % (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def status_bg():
    """The background color of a status line."""
    return UI_ROW if UI_STATUS is None else UI_STATUS


def group_color(group):
    """The color of a group of the palette, so that each group is easy to find."""
    return GROUP_COLORS.get(group, UI_FG)


def has_fzf():
    """fzf draws nothing with no TERM, or with TERM=dumb."""
    import shutil  # Here, so that the code viewer, which needs no menu, starts fast.
    term = os.environ.get("TERM", "")
    return bool(shutil.which("fzf")) and term not in ("", "dumb")


def fzf_command(label, *args):
    """The fzf command of a menu like a Herdr popup: the colors of the theme,
    and a rounded frame with LABEL at the top. With NO_COLOR, no color."""
    if ui_color():
        def c(color):
            return color or "-1"  # -1: the color of the terminal.
        colors = ",".join([
            f"bg:{c(UI_BG)}", f"bg+:{c(UI_ROW)}", f"fg:{c(UI_FG)}", f"fg+:{c(UI_FG)}",
            f"hl:{c(UI_MATCH)}:bold:underline", f"hl+:{c(UI_MATCH)}:bold:underline", f"prompt:{c(UI_ACCENT)}",
            f"pointer:{c(UI_POINTER)}", f"marker:{c(UI_MARK)}", f"header:{c(UI_DIM)}", f"info:{c(UI_DIM)}",
            f"border:{c(UI_DIM)}", f"label:{c(UI_ACCENT)}", f"spinner:{c(UI_ACCENT)}", f"gutter:{c(UI_BG)}",
            f"preview-bg:{c(UI_BG)}", f"preview-border:{c(UI_DIM)}",
        ])
        return ["fzf", "--border", "rounded", "--border-label", f" {label} ", "--padding", "0,1",
                "--color", colors, *args]
    return ["fzf", "--no-color", "--border", "rounded", "--border-label", f" {label} ", "--padding", "0,1", *args]


def run_fzf(label, items, *args):
    """Run fzf on the text ITEMS, and return what it prints. Esc returns ""."""
    import subprocess
    result = core.run(fzf_command(label, *args), input=items + "\n", stdout=subprocess.PIPE, text=True)
    return result.stdout


def dim_folders(lines):
    """Show the folder of each path dim and the file name bright, as VS Code
    does. With NO_COLOR, change nothing."""
    if not ui_color():
        return list(lines)
    return [re.sub(r"^(.*/)([^/]*)$", lambda m: sgr(UI_DIM) + m.group(1) + RESET + m.group(2), line) for line in lines]


def _tty_line():
    # The items came on stdin, so the answer comes from the terminal.
    try:
        with open("/dev/tty", encoding="utf-8", errors="replace") as tty:
            return tty.readline().rstrip("\n")
    except OSError:
        return ""


class NoItem(Exception):
    """An answer that names no item. The message says which. PICKED holds the
    items before the bad word, which bash printed before its error."""

    def __init__(self, text, picked=()):
        super().__init__(text)
        self.picked = list(picked)


def choose(prompt, items, read=_tty_line, ansi=False):
    """Show a menu of ITEMS, the text of "key<TAB>text" lines, and return the
    chosen key, or "" if the person cancels. An unknown answer raises NoItem.
    With ANSI, fzf shows the colors of the text."""
    if has_fzf():
        extra = ["--ansi"] if ansi else []
        out = run_fzf(prompt, items, *extra, "--delimiter", "\t", "--with-nth", "2..", "--prompt", f"{prompt} > ",
                      "--header", "Esc cancels.", "--height", "40%", "--reverse", "--no-multi")
        return "\n".join(line.split("\t")[0] for line in out.split("\n") if line)
    lines = items.split("\n")
    for number, line in enumerate(lines, 1):
        text = line.split("\t", 1)[1].strip("\t") if "\t" in line else ""
        print("  %2d) %s" % (number, text), file=sys.stderr)
    print(f"  {prompt}? Type a number or a name: ", end="", file=sys.stderr, flush=True)
    answer = read()
    if answer == "":
        return ""
    keys = [line.split("\t")[0] for line in lines]
    if answer.isdigit():
        name = keys[int(answer) - 1] if 0 < int(answer) <= len(keys) else ""
    else:
        name = answer if answer in keys else ""
    if not name:
        raise NoItem(f"No item {answer}.")
    return name


def ask_text(prompt, read=_tty_line):
    """Read one line from the terminal."""
    print(f"  {prompt}: ", end="", file=sys.stderr, flush=True)
    return read()


def pick_folders(items, read=_tty_line):
    """Let the person mark one or more folders of ITEMS, one on each line, and
    return them. With no fzf, ask for the numbers of the folders. A number
    that is not a number raises NoItem."""
    if has_fzf():
        out = run_fzf("Folders with the ignored files", items, "--multi", "--prompt", "Folders > ", "--header",
                      "Tab marks a folder. Enter searches the marked folders, with the ignored files. Esc cancels.",
                      "--height", "60%", "--reverse")
        return [line for line in out.split("\n") if line]
    lines = items.split("\n")
    for number, line in enumerate(lines, 1):
        print("  %2d) %s" % (number, line), file=sys.stderr)
    print("  Folders? Type the numbers, with a space between them: ", end="", file=sys.stderr, flush=True)
    picked = []
    for word in read().split():
        if not word.isdigit():
            raise NoItem(f"No folder {word}.", picked)
        if 0 < int(word) <= len(lines):
            picked.append(lines[int(word) - 1])
    return picked


def confirm(text, read=_tty_line):
    """Ask a yes or no question. The default is no."""
    print(f"  {text} [y/N] ", end="", file=sys.stderr, flush=True)
    return read() in ("y", "Y", "yes")


def run_fzf_from(label, command, cwd, transform, *args):
    """Run fzf on the output of COMMAND in the folder CWD, one line at a time,
    each line changed by TRANSFORM, so that fzf shows the first lines of a
    long list at once. Return what fzf prints."""
    import subprocess
    import threading

    source = core.popen(command, cwd=cwd, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL,
                        text=True, errors="surrogateescape")
    if source is None:
        return run_fzf(label, "", *args)
    menu = subprocess.Popen(fzf_command(label, *args), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            text=True, errors="surrogateescape")

    def feed():
        try:
            for line in source.stdout:
                menu.stdin.write(transform(line.rstrip("\n")) + "\n")
        except (BrokenPipeError, OSError):
            pass
        finally:
            try:
                menu.stdin.close()
            except OSError:
                pass

    thread = threading.Thread(target=feed, daemon=True)
    thread.start()
    out = menu.stdout.read()
    menu.wait()
    source.kill()
    source.wait()
    return out


def read_key(fd):
    """Read one key from the terminal FD, and return "enter", "esc", or "".
    An arrow key also starts with Esc, so Esc counts only when no other byte
    follows it at once."""
    import select
    import termios
    import tty
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        while True:
            byte = os.read(fd, 1)
            if not byte:
                return ""
            if byte in (b"\r", b"\n"):
                return "enter"
            if byte == b"\x1b":
                if not select.select([fd], [], [], 0.05)[0]:
                    return "esc"
                while select.select([fd], [], [], 0.05)[0]:
                    os.read(fd, 16)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def wait_close_or_back(back=True):
    """In a popup, wait for Enter (close) or Esc (back to the palette), and
    return "close" or "back". With no terminal, read a line and close. With
    BACK False, the screen is not part of the palette: any key closes it."""
    hint = "Enter closes. Esc goes back to the palette." if back else "Press a key to close."
    if ui_color() and sys.stdout.isatty():
        hint = sgr(UI_DIM) + hint + RESET
    print("\n  " + hint, end="", flush=True)
    try:
        fd = os.open("/dev/tty", os.O_RDONLY)
    except OSError:
        try:
            sys.stdin.readline()
        except OSError:
            pass
        return "close"
    try:
        return "back" if read_key(fd) == "esc" and back else "close"
    except Exception:
        return "close"
    finally:
        os.close(fd)


SPINNER = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


class Spinner:
    """Show a spinner on standard error while a slow step runs. It starts only
    after DELAY seconds, so a fast step shows nothing, and it clears its line
    before the result prints. With no terminal, it shows nothing."""

    def __init__(self, text="Working", delay=0.3, stream=None):
        import threading
        self.text, self.delay = text, delay
        self.stream = stream or sys.stderr
        self.done = threading.Event()
        self.thread = None
        self.shown = False

    def spin(self):
        if self.done.wait(self.delay):
            return
        count = 0
        while not self.done.is_set():
            self.stream.write(f"\r  {SPINNER[count % len(SPINNER)]} {self.text}...")
            self.stream.flush()
            self.shown = True
            count += 1
            self.done.wait(0.1)

    def __enter__(self):
        import threading
        try:
            live = self.stream.isatty()
        except (AttributeError, ValueError):
            live = False
        if live:
            self.thread = threading.Thread(target=self.spin, daemon=True)
            self.thread.start()
        return self

    def __exit__(self, *exc):
        self.done.set()
        if self.thread:
            self.thread.join()
            if self.shown:
                self.stream.write("\r\033[2K")
                self.stream.flush()
        return False
