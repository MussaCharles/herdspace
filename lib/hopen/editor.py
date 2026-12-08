"""Open a file: in the viewer or the reader to read it, or in the editor of the
person to change it. The editor is $VISUAL, then $EDITOR, then nano or vi."""
import os
import re
import shlex
import shutil
import sys

from . import core


MARKDOWN = re.compile(r"\.(md|markdown|mdown|mkd)$", re.I)


def is_markdown(path):
    """True when PATH is a Markdown file, which opens in the reader of hopen,
    not in the editor. HOPEN_MARKDOWN=editor keeps the editor for them."""
    return bool(MARKDOWN.search(path)) and os.environ.get("HOPEN_MARKDOWN", "") != "editor"


def is_viewable(path):
    """True when PATH opens in the code viewer of hopen, not in the editor: a
    text file that is not Markdown. HOPEN_CODE=editor keeps the editor for
    them. A file with a NUL byte near its start is not text."""
    if os.environ.get("HOPEN_CODE", "") == "editor" or MARKDOWN.search(path):
        return False
    try:
        with open(path, "rb") as f:
            return b"\0" not in f.read(8192)
    except OSError:
        return False


def hopen_path():
    return os.environ.get("HOPEN_SELF") or shutil.which("hopen") or "hopen"


def reader_command(path, line="", query=""):
    """The shell command that reads PATH in the reader of hopen, at the
    heading of the source LINE, with the matches of QUERY marked."""
    words = [hopen_path(), "--read", path]
    if line and str(line).isdigit():
        words += ["--line", str(line)]
    if query:
        words += ["--search", query]
    return shlex.join(words)


def viewer_command(path, line="", query="", preview=False):
    """The shell command that shows PATH in the code viewer of hopen, at the
    LINE, with the matches of QUERY marked. With PREVIEW, the project tree
    shows its next files in this viewer (see previews.py)."""
    words = [hopen_path(), "--view", path]
    if preview:
        words.append("--preview")
    if line and str(line).isdigit():
        words += ["--line", str(line)]
    if query:
        words += ["--search", query]
    return shlex.join(words)


# The editors that take a line, and the form that each one wants.
PLUS_LINE = {"nvim", "vim", "vi", "view", "ex", "gvim", "nano", "emacs", "emacsclient", "kak", "pico", "joe"}
GOTO_LINE = {"code", "code-insiders", "codium", "cursor", "windsurf"}
COLON_LINE = {"hx", "helix", "micro", "zed", "subl"}
# The folder that a Neovim of an older herdspace setup keeps. NVIM_APPNAME picks it.
OLD_NVIM = "herdspace-nvim"
SAVED = os.path.join(".config", "herdspace", "editor-command")


def saved_editor(home):
    """The editor that "herdspace editor COMMAND" saved, or "". """
    try:
        with open(os.path.join(home, SAVED), encoding="utf-8", errors="replace") as f:
            return f.readline().strip()
    except OSError:
        return ""


def choice(home):
    """The editor of the person and where it comes from: HOPEN_EDITOR (herdspace
    only), the editor that "herdspace editor" saved, $VISUAL, $EDITOR, then nano,
    or vi when there is no nano. Returns (command, source)."""
    env = os.environ
    for source, value in (("HOPEN_EDITOR", env.get("HOPEN_EDITOR", "")), ("herdspace editor", saved_editor(home)),
                          ("VISUAL", env.get("VISUAL", "")), ("EDITOR", env.get("EDITOR", ""))):
        if value.strip():
            return value.strip(), source
    for name in ("nano", "vi"):
        if shutil.which(name):
            return name, "default"
    return "vi", "default"


def split_command(command):
    """The words of an editor command. "code --wait" is two words, and
    "NVIM_APPNAME=x nvim" starts with a variable, which env sets."""
    try:
        words = shlex.split(command)
    except ValueError:
        words = command.split()
    if words and re.match(r"[A-Za-z_][A-Za-z0-9_]*=", words[0]):
        words.insert(0, "env")
    return words or ["vi"]


def editor_words(home):
    """The words of the editor to start. An older herdspace setup has a Neovim
    with its own folder: nvim starts it, when the person has no Neovim files."""
    words = split_command(choice(home)[0])
    program = next((w for w in words if "=" not in w and w != "env"), "")
    if (os.path.basename(program) == "nvim" and not os.environ.get("NVIM_APPNAME")
            and not os.path.isdir(os.path.join(home, ".config", "nvim"))
            and os.path.isdir(os.path.join(home, ".config", OLD_NVIM))):
        if words[0] != "env":
            words.insert(0, "env")
        words.insert(1, f"NVIM_APPNAME={OLD_NVIM}")
    return words


def editor_name(words):
    """The program of an editor command: its name with no folder."""
    return os.path.basename(next((w for w in words if "=" not in w and w != "env"), ""))


def edit_words(home, path, line=""):
    """The words that open PATH in the editor, at LINE when the editor takes a
    line. A name that starts with "-" gets "./" in front, so that the editor
    never reads it as an option."""
    words = editor_words(home)
    name = editor_name(words)
    line = str(line) if line and str(line).isdigit() else ""
    if path.startswith("-"):
        path = "./" + path
    if line and name in GOTO_LINE:
        return [*words, "--goto", f"{path}:{line}"]
    if line and name in COLON_LINE:
        return [*words, f"{path}:{line}"]
    if line and name in PLUS_LINE:
        return [*words, f"+{line}", path]
    return [*words, path]


def edit_command(home, path, line=""):
    """The shell command that opens PATH in the editor, at LINE."""
    return shlex.join(edit_words(home, path, line))


def edit_file(path, line=""):
    """Open PATH in the editor, in the place of this process."""
    sys.stdout.flush()
    core.exec_program(edit_words(os.environ.get("HOME", ""), path, line))


def open_file(path, line="", query="", read=True):
    """Open PATH in the place of this process. A Markdown file opens in the
    reader, and another text file in the viewer, unless READ is False: then
    the file opens in the editor."""
    if path.startswith("-"):
        path = "./" + path
    if read and is_markdown(path):
        sys.stdout.flush()
        core.exec_program(["sh", "-c", "exec " + reader_command(path, line, query)])
        return
    if read and is_viewable(path):
        sys.stdout.flush()
        core.exec_program(["sh", "-c", "exec " + viewer_command(path, line, query)])
        return
    edit_file(path, line)


def editor_command(home):
    """The editor to start, as a shell command, with no file."""
    return shlex.join(editor_words(home))
