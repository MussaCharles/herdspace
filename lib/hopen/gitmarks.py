"""The git changes of a file as marks: which lines are added, changed, or
have a removal above them, from "git diff -U0". The viewer and the reader
both use it: it runs in a thread after the first frame, so a frame never
waits for git. This module imports only re and os at the start, and
subprocess, diffview, and mode only in the thread.
"""
import os
import re

from . import diffview

GIT_TIME = 10  # git stops after this many seconds.
GLYPHS = {"add": "▎", "chg": "▎", "del": "▁"}
MARK_STYLES = {"add": "mark_add", "chg": "mark_change", "del": "mark_delete"}
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", re.M)


# The marks ------------------------------------------------------------------

def parse_diff(out):
    """{line: "add" | "chg" | "del"} from the output of git diff -U0. "del" is
    on the line above the removed lines, or on line 1 for a removal at the
    top."""
    marks = {}
    for m in HUNK.finditer(out):
        old_n = int(m.group(2)) if m.group(2) is not None else 1
        start = int(m.group(3))
        new_n = int(m.group(4)) if m.group(4) is not None else 1
        if new_n == 0:
            marks.setdefault(max(start, 1), "del")
        else:
            kind = "add" if old_n == 0 else "chg"
            for n in range(start, start + new_n):
                marks[n] = kind
    return marks


def git_marks(path, changes="head"):
    """(marks, git_dir) of the file PATH. MARKS is a dict as parse_diff
    returns it, "untracked" for a new file that git does not know, or None
    outside a repository. CHANGES is "head" (the changes since the last
    commit) or "unstaged" (the changes that are not staged yet). GIT_DIR is
    the absolute path of the .git folder, or ""."""
    import subprocess  # Only in the thread of git, after the first frame.
    folder, name = os.path.split(os.path.abspath(path))
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", LC_ALL="C", GIT_TERMINAL_PROMPT="0")

    def git(*args):
        try:
            return subprocess.run(["git", "-C", folder, *args], capture_output=True, text=True, errors="replace",
                                  env=env, stdin=subprocess.DEVNULL, timeout=GIT_TIME)
        except (OSError, subprocess.SubprocessError):
            return None

    top = git("rev-parse", "--absolute-git-dir")
    if not top or top.returncode != 0:
        return None, ""
    git_dir = top.stdout.strip()
    new = git("ls-files", "--others", "--exclude-standard", "-z", "--", name)
    if new and new.returncode == 0 and new.stdout:
        return "untracked", git_dir
    args = ["diff", "--no-color", "--no-ext-diff", "--no-textconv", "-U0"]
    if changes == "head":
        head = git("rev-parse", "--verify", "-q", "HEAD")
        # A repository with no commit yet: the changes since the index.
        args += ["HEAD"] if head and head.returncode == 0 else ["--cached"]
    out = git(*args, "--", name)
    if not out or out.returncode != 0:
        return {}, git_dir
    marks = diffview.Marks(parse_diff(out.stdout))
    marks.hunks = diffview.parse_hunks(out.stdout)
    return marks, git_dir


def git_staged(path):
    """True when the file PATH has staged changes. One more git command, in
    the thread of git, after the first frame."""
    import subprocess
    folder, name = os.path.split(os.path.abspath(path))
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", LC_ALL="C", GIT_TERMINAL_PROMPT="0")
    try:
        done = subprocess.run(["git", "-C", folder, "diff", "--cached", "--quiet", "--no-ext-diff", "--", name],
                              capture_output=True, env=env, stdin=subprocess.DEVNULL, timeout=GIT_TIME)
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 1
