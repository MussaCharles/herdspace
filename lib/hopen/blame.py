"""The inline blame of the code viewer: who changed the chosen line, and when.

git runs once in a thread after the first frame (run), and again after a
change on disk or in git. The output of "git blame --porcelain" has one group
for each line of the file: a header "SHA ORIGINAL-LINE FINAL-LINE [COUNT]",
the facts of the commit (author, author-time, summary, ...) the first time
that the commit shows, and the line of text after a tab. parse() keeps, for
each line, the index of its commit, so that a file of 5,000 lines and 1,000
commits takes a few milliseconds.

This module imports only os and re. subprocess comes in the thread.
"""
import os
import re
import time

GIT_TIME = 20  # Seconds that a git command may take.
HEADER = re.compile(r"^([0-9a-f]{40}|[0-9a-f]{64}) \d+ (\d+)")
NOT_COMMITTED = "Not committed yet"
SHOW_LINES = 3000  # The popup of gB shows at most this many lines of the commit.


class Blame:
    """The commits of the lines of one file."""

    def __init__(self, lines, commits):
        self.lines = lines  # The sha of each line, from index 0.
        self.commits = commits  # sha: (author, time, summary).

    def at(self, line):
        """(sha, author, time, summary) of LINE (from 1), or None when the
        file has no such line."""
        if not 1 <= line <= len(self.lines):
            return None
        sha = self.lines[line - 1]
        author, stamp, summary = self.commits.get(sha, ("", 0, ""))
        return sha, author, stamp, summary

    def text(self, line, now=None):
        """The text after the line LINE: "Jane Doe, 3 days ago · Fix the
        timeout", or "Not committed yet". "" when there is nothing to say."""
        found = self.at(line)
        if not found:
            return ""
        sha, author, stamp, summary = found
        if is_uncommitted(sha):
            return NOT_COMMITTED
        when = ago((time.time() if now is None else now) - stamp)
        return f"{author}, {when}" + (f" · {summary}" if summary else "")


def is_uncommitted(sha):
    """True for the sha of git for a line that no commit holds yet (zeros)."""
    return not sha.strip("0")


def ago(seconds):
    """A time that passed, as people say it: "5 minutes ago", "3 days ago"."""
    seconds = max(0, int(seconds))
    if seconds < 60:
        return "just now"
    for size, name in ((365 * 86400, "year"), (30 * 86400, "month"), (7 * 86400, "week"), (86400, "day"),
                       (3600, "hour"), (60, "minute")):
        if seconds >= size:
            n = seconds // size
            return f"{n} {name}{'' if n == 1 else 's'} ago"
    return "just now"


def parse(output):
    """The Blame of the output of "git blame --porcelain"."""
    lines, commits = [], {}
    sha = ""
    facts = None
    for text in output.split("\n"):
        if not text:
            continue
        if text[0] == "\t":
            lines.append(sha)
            continue
        m = HEADER.match(text)
        if m:
            sha = m.group(1)
            if sha not in commits:
                facts = commits[sha] = ["", 0, ""]
            else:
                facts = None
            continue
        if facts is None:
            continue
        if text.startswith("author "):
            facts[0] = text[7:]
        elif text.startswith("author-time "):
            try:
                facts[1] = int(text[12:])
            except ValueError:
                pass
        elif text.startswith("summary "):
            facts[2] = text[8:]
    return Blame(lines, {sha: tuple(facts) for sha, facts in commits.items()})


def environment():
    return dict(os.environ, GIT_OPTIONAL_LOCKS="0", LC_ALL="C", GIT_TERMINAL_PROMPT="0")


def run(path):
    """(Blame, reason) of the file PATH. BLAME is None when git cannot say:
    REASON is then "not in git" (no repository), "not tracked" (a file that
    git does not know), or "git failed"."""
    import subprocess  # Only in the thread of git, after the first frame.
    folder, name = os.path.split(os.path.abspath(path))
    try:
        done = subprocess.run(["git", "-C", folder, "blame", "--porcelain", "--", name], capture_output=True,
                              text=True, errors="replace", env=environment(), stdin=subprocess.DEVNULL,
                              timeout=GIT_TIME)
    except (OSError, subprocess.SubprocessError):
        return None, "git failed"
    if done.returncode == 0:
        return parse(done.stdout), ""
    error = done.stderr.lower()
    if "not a git repository" in error:
        return None, "not in git"
    if "no such path" in error or "no such ref" in error or "does not exist" in error:
        return None, "not tracked"
    return None, "git failed"


def commit_text(path, sha):
    """The text of the popup of gB: the message of the commit SHA and its diff
    for the file PATH, cut to SHOW_LINES lines. For a line that no commit
    holds, the changes of the file since the last commit. "" when git fails."""
    import subprocess
    folder, name = os.path.split(os.path.abspath(path))
    if is_uncommitted(sha):
        args = ["diff", "--no-color", "--no-ext-diff", "HEAD", "--", name]
    else:
        args = ["show", "--no-color", "--no-ext-diff", "--stat", "--patch", sha, "--", name]
    try:
        done = subprocess.run(["git", "-C", folder, *args], capture_output=True, text=True, errors="replace",
                              env=environment(), stdin=subprocess.DEVNULL, timeout=GIT_TIME)
    except (OSError, subprocess.SubprocessError):
        return ""
    if done.returncode != 0:
        return ""
    lines = done.stdout.split("\n")
    if len(lines) > SHOW_LINES:
        lines = lines[:SHOW_LINES] + [f"... {len(lines) - SHOW_LINES} more lines"]
    return "\n".join(lines)
