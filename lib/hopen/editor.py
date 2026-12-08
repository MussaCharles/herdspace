"""The editor: open a file in it, and the command that starts the herdspace Neovim."""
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


def open_in_editor(path, line="", query="", read=True):
    """Open PATH in $VISUAL or $EDITOR, or else Neovim, in the place of this
    process. A Markdown file opens in the reader, unless READ is False. A name
    that starts with "-" gets "./" in front, so that the editor never reads it
    as an option."""
    editor = os.environ.get("VISUAL") or os.environ.get("EDITOR") or "nvim"
    if path.startswith("-"):
        path = "./" + path
    if read and is_markdown(path):
        sys.stdout.flush()
        core.exec_program(["sh", "-c", "exec " + reader_command(path, line, query)])
        return
    words = editor.split()
    if os.path.basename(words[0]) in ("code", "code-insiders", "cursor"):
        args = [*words, "--goto", f"{path}:{line}" if line else path]
    elif line:
        args = [*words, f"+{line}", path]
    else:
        args = [*words, path]
    sys.stdout.flush()
    core.exec_program(args)


def editor_command(home):
    """The editor to start, with the herdspace Neovim when the person has no
    Neovim files of their own."""
    editor = os.environ.get("EDITOR", "")
    if editor and editor != "nvim":
        return editor
    if (not os.environ.get("NVIM_APPNAME") and not os.path.isdir(os.path.join(home, ".config", "nvim"))
            and os.path.isdir(os.path.join(home, ".config", "herdspace-nvim"))):
        return "NVIM_APPNAME=herdspace-nvim nvim"
    return "nvim"
