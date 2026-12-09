"""How many lines the viewer and the folder view scroll past the end, so that
the last line does not sit on the status line (like scrollBeyondLastLine of
VS Code). The empty rows under the last line have no numbers and no git marks.
A file that is shorter than the screen does not scroll.

The setting: HOPEN_SCROLL_PAST=N in the environment wins. Else the file
scroll-past of the hopen configuration folder holds N, which "hopen
--scroll-past N" writes. The default is 3, and 0 turns it off.

This module imports only os (and mode when it reads a file), so that the
viewer starts fast.
"""
import os

DEFAULT = 3
MOST = 20
FILE = "scroll-past"  # In the hopen configuration folder.


def parse(value):
    """The number in VALUE (0 to MOST), or None when it is not one."""
    try:
        number = int(str(value).strip())
    except ValueError:
        return None
    return number if 0 <= number <= MOST else None


def config_file(home):
    """The file that holds the setting."""
    from . import mode
    return mode.config_file(home, FILE)


def saved(home):
    """The saved number, or the default."""
    try:
        with open(config_file(home), encoding="utf-8", errors="replace") as handle:
            number = parse(handle.read())
    except OSError:
        return DEFAULT
    return DEFAULT if number is None else number


def lines(home, env=None):
    """The number that counts: HOPEN_SCROLL_PAST, or the saved number."""
    env = os.environ if env is None else env
    number = parse(env.get("HOPEN_SCROLL_PAST", ""))
    return saved(home) if number is None else number


def save(home, number):
    """Save the number NUMBER."""
    path = config_file(home)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(f"{number}\n")


def show(home, value=""):
    """hopen --scroll-past [N]: show the setting, or save a new one.
    Returns the text to print and the exit code."""
    if value:
        number = parse(value)
        if number is None:
            return f"Usage: hopen --scroll-past [0-{MOST}]", 2
        save(home, number)
    text = f"  Scroll past the end: {lines(home)} lines."
    if parse(os.environ.get("HOPEN_SCROLL_PAST", "")) is not None:
        text += "\n  HOPEN_SCROLL_PAST is set in the environment, and it wins over the saved number."
    return text, 0
