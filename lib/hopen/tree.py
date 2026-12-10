"""hopen --tree-here: a read-only project tree, for a pane beside the agent.

The tree shows the git repository of a folder, from its top. Files and
folders get the color of their git status (added, modified, untracked,
deleted, conflict, ignored), and the status letter shows at the right edge, so
the tree does not depend on color alone. A changed file also shows its added
and removed lines when its name leaves room. The key b shows only the files
that the branch changed against the default branch.

It is built to draw at once, also in a large repository:

- The first frame has no git. It reads only the folder at the top and the
  folders on the way to the start folder, with os.scandir. A folder is read
  when it opens, never before.
- git runs in a background thread: status, the line counts, and which of the
  entries of the open folders .gitignore names (git check-ignore, so it never
  walks the repository). The colors show when git is done.
- The screen is built from the rows that show. A refresh reads again only the
  open folders that changed, and waits until a burst of changes has stopped, so
  that a burst makes one refresh.

The tree never creates, renames, moves, or deletes a file.
"""
import os
import shlex
import signal
import time

from . import cells, clipboard, core, folder, icons, mode, pager, previews, reveal, ui

CHECK = 0.5  # The tree looks for a change after this many idle seconds.
SETTLE = 0.3  # A refresh waits until nothing changed for this long...
LONGEST = 2.0  # ...but never longer than this after the first change.
GIT_TIME = 20  # git stops after this many seconds.
MAX_NAMES = 20000  # The most names that one check for ignored entries takes.
UP = "▾ "
CLOSED = "▸ "
CONFLICTS = {"DD", "AU", "UD", "UA", "DU", "AA", "UU"}
LETTERS = {"add": "A", "mod": "M", "new": "?", "del": "D", "conflict": "U", "ignored": "!"}
STYLES = {"add": "t_add", "mod": "t_mod", "new": "t_new", "del": "t_del", "conflict": "t_conflict",
          "ignored": "t_ignored"}
COMPARING = "Comparing with the default branch."
NO_BASE = "There is no default branch (or no commit) to compare with."
HELP = (("j k", "move down, up"), ("space", "page down"), ("Ctrl+D u", "half page down, up"), ("g G", "top, end"),
        ("l →", "open a folder"), ("h ←", "close a folder"), ("Enter", "open a folder, or show a file"),
        ("click", "open a file or a folder, or close an open folder"), ("p", "keep a file in its own pane"), ("o", "open a file and choose where"),
        ("d", "git diff of the file, at the right"), ("b", "changes against the default branch"),
        ("/", "find a file (quick open, in a wider pane)"), ("yp yP", "copy the path, the path from the top"),
        ("r", "load again"), ("q", "close"), ("F1 ? g?", "this help"))
USAGE = "Usage: hopen --tree-here [FOLDER]"


# git ------------------------------------------------------------------------

def kind_of(code):
    """The kind of a two-letter status code of git: add, mod, new, del,
    conflict, or ignored."""
    if code in CONFLICTS:
        return "conflict"
    if code == "??":
        return "new"
    if code == "!!":
        return "ignored"
    if "D" in code:
        return "del"
    if "A" in code:
        return "add"
    return "mod"


def parse_status(out):
    """{path: code} from git status --porcelain=v1 -z. A path is relative to
    the top of the repository. An untracked folder comes with a "/" at its end,
    and keeps it."""
    found, items, i = {}, out.split("\0"), 0
    while i < len(items):
        item = items[i]
        i += 1
        if len(item) < 4:
            continue
        code, path = item[:2], item[3:]
        if code[0] in "RC":
            i += 1  # A rename has the old path in the next item.
        found[path] = code
    return found


def parse_numstat(out):
    """{path: (added, removed)} from git diff --numstat -z. A binary file has
    no counts: it counts as (0, 0), so that it still shows as changed."""
    found, items, i = {}, out.split("\0"), 0
    while i < len(items):
        item = items[i]
        i += 1
        parts = item.split("\t", 2)
        if len(parts) != 3:
            continue
        add, gone, path = parts
        if path == "":  # A rename: the old path and the new path follow.
            path = items[i + 1] if i + 1 < len(items) else ""
            i += 2
        if path:
            found[path] = (int(add) if add.isdigit() else 0, int(gone) if gone.isdigit() else 0)
    return found


def parse_name_status(out):
    """{path: code} from git diff --name-status -z, with the code of a rename
    or a copy turned into M."""
    found, items, i = {}, out.split("\0"), 0
    while i < len(items):
        code = items[i]
        i += 1
        if not code:
            continue
        if code[0] in "RC":
            path = items[i + 1] if i + 1 < len(items) else ""
            i += 2
            code = "M"
        else:
            path = items[i] if i < len(items) else ""
            i += 1
            code = code[0]
        if path:
            found[path] = code
    return found


class Git:
    """One run of git for a repository: ROOT is its top folder."""

    def __init__(self, root):
        self.root = root
        import subprocess
        self.subprocess = subprocess
        self.env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", LC_ALL="C", GIT_TERMINAL_PROMPT="0")

    def run(self, *args, data=None):
        try:
            extra = {"input": data} if data is not None else {"stdin": self.subprocess.DEVNULL}
            return self.subprocess.run(["git", "-C", self.root, *args], capture_output=True, text=True,
                                       errors="replace", env=self.env, timeout=GIT_TIME, **extra)
        except (OSError, self.subprocess.SubprocessError):
            return None

    def out(self, *args):
        """The output of git, or None when it fails."""
        done = self.run(*args)
        return done.stdout if done and done.returncode == 0 else None

    def has_head(self):
        return self.out("rev-parse", "--verify", "-q", "HEAD") is not None

    def git_dir(self):
        text = self.out("rev-parse", "--absolute-git-dir")
        return text.strip() if text else ""

    def default_branch(self):
        """The name of the default branch, or "" when there is none: the
        branch that origin/HEAD names, else main, master, trunk, or develop."""
        text = self.out("symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD")
        if text and text.strip():
            return text.strip()
        for name in ("main", "master", "trunk", "develop"):
            if self.out("rev-parse", "--verify", "-q", "refs/heads/" + name) is not None:
                return name
        return ""

    def merge_base(self):
        """The commit where the branch left the default branch, or ""."""
        name = self.default_branch()
        if not name:
            return "", ""
        text = self.out("merge-base", "HEAD", name)
        return (text.strip() if text else ""), name

    def counts(self, base):
        """{path: (added, removed)} of the changes against BASE (a commit), or
        of the index and the work tree when the repository has no commit."""
        if base:
            out = self.out("diff", "--numstat", "-z", base)
            return parse_numstat(out) if out else {}
        found = {}
        for args in (("diff", "--numstat", "-z", "--cached"), ("diff", "--numstat", "-z")):
            out = self.out(*args)
            for path, (a, d) in (parse_numstat(out) if out else {}).items():
                old = found.get(path, (0, 0))
                found[path] = (old[0] + a, old[1] + d)
        return found

    def ignored(self, names):
        """The set of the NAMES (paths from the top) that .gitignore names."""
        if not names:
            return set()
        done = self.run("check-ignore", "-z", "--stdin", data="\0".join(names) + "\0")
        if not done or done.returncode not in (0, 1):
            return set()
        return {n for n in done.stdout.split("\0") if n}


def load_git(root, names, want_branch):
    """Everything that the tree takes from git, as a dict, or None outside a
    repository:

    git_dir   the .git folder
    status    {path: code} of git status
    counts    {path: (added, removed)} against the last commit
    dirty     {folder: kind} of the folders that hold a change
    ignored   the NAMES that .gitignore names
    branch    {"name": default branch, "paths": {path: code}, "counts":
              {...}} with WANT_BRANCH, or None when there is no default branch
    wanted    True when the run was asked for the branch changes
    asof      the time (ns) when the run started"""
    start = time.time_ns()
    git = Git(root)
    git_dir = git.git_dir()
    if not git_dir:
        return None
    out = git.out("status", "--porcelain=v1", "-z", "--untracked-files=normal")
    status = parse_status(out or "")
    head = git.has_head()
    counts = git.counts("HEAD" if head else "")
    dirty = {}
    for path, code in status.items():
        kind = "conflict" if code in CONFLICTS else "mod"
        parts = path.rstrip("/").split("/")[:-1]
        for n in range(1, len(parts) + 1):
            folder_path = "/".join(parts[:n])
            if dirty.get(folder_path) != "conflict":
                dirty[folder_path] = kind
    branch = None
    if want_branch and head:
        base, name = git.merge_base()
        if base:
            out = git.out("diff", "--name-status", "-z", base)
            paths = parse_name_status(out or "")
            for path, code in status.items():
                if code == "??" and not path.endswith("/"):
                    paths[path] = "?"
                elif code in CONFLICTS:
                    paths[path] = "U"
            branch = {"name": name, "paths": paths, "counts": git.counts(base)}
    return {"git_dir": git_dir, "status": status, "counts": counts, "dirty": dirty,
            "ignored": git.ignored(names), "branch": branch, "wanted": want_branch, "asof": start}


def find_root(path):
    """The top of the repository that holds PATH, found without running git: the
    nearest folder above with a .git. PATH itself when there is none."""
    here = path
    while True:
        if os.path.exists(os.path.join(here, ".git")):
            return here
        parent = os.path.dirname(here)
        if parent == here:
            return path
        here = parent


# The tree --------------------------------------------------------------------

class Node:
    __slots__ = ("rel", "name", "shown", "is_dir", "depth", "ghost")

    def __init__(self, rel, name, is_dir, depth, ghost=False):
        self.rel, self.name, self.is_dir, self.depth, self.ghost = rel, name, is_dir, depth, ghost
        self.shown = cells.CONTROL.sub("?", name)


def join(rel, name):
    return rel + "/" + name if rel else name


class Tree(pager.Pager):
    HELP = HELP  # The keys of the help box (the module constant).
    lazy = False  # The lazygit look: the rows show the two-letter code of git.
    lazy_codes = {}
    yank = False  # y was pressed: the next key says what to copy.
    g_undo = None  # The row before g, so that g? can put the cursor back.
    WAKE_KEYS = ((b"r", "resize"), (b"g", "git"))

    def __init__(self, start, home, fd_in=0, fd_out=1, look="dark"):
        super().__init__(os.path.join(home or "/tmp", ".cache", "herdspace", "viewer"), fd_in, fd_out)
        self.home, self.look = home, look
        self.codes = {style: ui.sgr(color) for style, color in mode.tree_colors(look).items()}
        self.icons = icons.enabled(home)
        self.icon_codes = icons.codes(look) if self.icons else {}
        self.lazy = mode.STYLE == "lazygit"
        self.lazy_codes = mode.lazy_colors(look) if self.lazy else {}
        self.start = os.path.abspath(start)
        self.root = find_root(self.start)
        self.git = None  # What load_git returned, when it is done.
        self.git_busy = self.git_again = False
        self.git_result = None
        self.branch_mode = False
        self.branch_wanted = False
        self.in_repo = os.path.exists(os.path.join(self.root, ".git"))
        self.ghosts = {}  # {folder: {names}} of the deleted files that git lists.
        self.inherit = {}  # {path: kind} of the rows inside an untracked or ignored folder.
        self.seen = None
        self.kids = {}  # {folder: [folder.Entry]} for each folder that was read.
        self.stamps = {}  # {folder: mtime of the folder when it was read}.
        self.open = {""}  # The open folders, from the top: "" is the top.
        self.branch_open = set()
        self.branch_dirs = set()
        self.branch_kids = {}
        self.rows_list = []
        self.cursor = 0
        self.changed_at = self.first_change = 0.0
        self.checked = 0.0
        self.shown_file = None  # The file that the viewers of the tab write (reveal.py): looked up at the first idle check.
        self.shown_stamp = 0
        self.asof = time.time_ns()
        rel = os.path.relpath(self.start, self.root)
        self.reveal(rel if rel != "." else "")
        self.flatten()
        self.go_rel(rel if rel != "." else "")

    # The folders --------------------------------------------------------------

    def apply_look(self, look):
        """Use the colors of a new look. The rows are built when they show, so
        the next frame has the new colors."""
        super().apply_look(look)
        mode.apply_ui(look)
        self.codes = {style: ui.sgr(color) for style, color in mode.tree_colors(look).items()}
        self.icon_codes = icons.codes(look) if self.icons else {}

    def path_of(self, rel):
        return os.path.join(self.root, rel) if rel else self.root

    def read(self, rel):
        """Read the folder REL, one level. An unreadable folder is empty."""
        try:
            entries = folder.read_folder(self.path_of(rel))
            self.stamps[rel] = os.stat(self.path_of(rel)).st_mtime_ns
        except OSError:
            entries = []
            self.stamps[rel] = None
        self.kids[rel] = entries
        return entries

    def reveal(self, rel):
        """Open the folders on the way to REL."""
        parts = rel.split("/") if rel else []
        for n in range(len(parts) + 1):
            self.open.add("/".join(parts[:n]))

    def children(self, rel):
        """The Nodes of the folder REL, one level: the entries, and the files
        that git says are deleted, which are not on the disk."""
        if self.branch_mode:
            return self.branch_kids.get(rel, [])
        entries = self.kids.get(rel)
        if entries is None:
            entries = self.read(rel)
        depth = rel.count("/") + 1 if rel else 0
        nodes = [Node(join(rel, e.name), e.name, e.is_dir, depth) for e in entries]
        ghosts = self.ghosts.get(rel) if self.git else None
        if ghosts:
            here = {e.name for e in entries}
            nodes += [Node(join(rel, name), name, False, depth, True) for name in sorted(ghosts) if name not in here]
            nodes.sort(key=lambda n: (not n.is_dir, n.name.casefold(), n.name))
        return nodes

    def flatten(self):
        """The rows that show: each open folder with its children, as a list
        of Nodes. Only open folders are read."""
        opened = self.branch_open if self.branch_mode else self.open
        rows = []

        def walk(rel):
            for node in self.children(rel):
                rows.append(node)
                if node.is_dir and node.rel in opened:
                    walk(node.rel)
        walk("")
        self.rows_list = rows
        if self.git:
            self.compute_inherit()

    def compute_inherit(self):
        """The rows that sit inside an untracked or an ignored folder: they
        have the color of that folder."""
        inherit = self.inherit = {}
        for node in self.rows_list:
            parent = node.rel.rpartition("/")[0]
            up = inherit.get(parent) or (self.own_kind(parent) if parent else None)
            if up in ("new", "ignored") and not self.own_kind(node.rel):
                inherit[node.rel] = up

    def go_rel(self, rel):
        """Put the cursor on the row REL, if it shows."""
        for k, node in enumerate(self.rows_list):
            if node.rel == rel:
                self.cursor = k
                break
        self.cursor = max(0, min(self.cursor, len(self.rows_list) - 1))
        self.keep_cursor()

    def chosen(self):
        return self.rows_list[self.cursor] if self.rows_list else None

    def total(self):
        return len(self.rows_list)

    # git ------------------------------------------------------------------------

    def own_kind(self, rel, is_dir=False):
        """The kind of the entry REL from its own status: add, mod, new, del,
        conflict, ignored, or None."""
        g = self.git
        if not g:
            return None
        if self.branch_mode and g["branch"]:
            code = g["branch"]["paths"].get(rel)
            if code is not None:
                return {"A": "add", "M": "mod", "D": "del", "?": "new", "U": "conflict"}.get(code, "mod")
            if rel in self.branch_dirs:
                return "mod"  # A folder of the branch tree holds a changed file.
        else:
            code = g["status"].get(rel) or g["status"].get(rel + "/")
            if code:
                return kind_of(code)
        if rel in g["ignored"]:
            return "ignored"
        return g["dirty"].get(rel)

    def kind(self, node):
        own = self.own_kind(node.rel)
        return own or self.inherit.get(node.rel)

    def start_git(self):
        if not self.in_repo:
            return
        if self.git_busy:
            self.git_again = True
            return
        import threading
        self.git_busy, self.git_again = True, False
        root, names, want = self.root, self.names_for_ignore(), self.branch_wanted

        def job():
            try:
                result = load_git(root, names, want)
            except Exception:  # The tree must keep running.
                result = None
            self.git_result = result
            self.git_busy = False
            self.wake(b"g")

        threading.Thread(target=job, daemon=True).start()

    def names_for_ignore(self):
        """The paths of the entries of the open folders, for git check-ignore.
        An entry that sits inside an ignored folder is left out."""
        names = []
        ignored = self.git["ignored"] if self.git else set()
        for rel in self.open:
            if rel == "" or not any(rel == i or rel.startswith(i + "/") for i in ignored):
                names += [join(rel, e.name) for e in self.kids.get(rel, ())]
            if len(names) > MAX_NAMES:
                return names[:MAX_NAMES]
        return names

    def apply_git(self):
        result, self.git_result = self.git_result, None
        if result is None:
            if not self.git_busy:
                self.in_repo = self.in_repo and self.git is not None
            return
        if self.branch_mode and not result["wanted"]:
            self.git_again = True  # This run began before b: run again, with the branch.
            self.git_result = None
            return
        if self.message == COMPARING:
            self.message = ""
        self.git = result
        self.asof = result["asof"]
        self.ghosts = {}
        for path, code in result["status"].items():
            if "D" in code and not path.endswith("/"):
                parent, _, name = path.rpartition("/")
                self.ghosts.setdefault(parent, set()).add(name)
        if result["branch"]:
            self.build_branch(result["branch"])
        elif self.branch_mode:
            self.branch_mode = False
            self.message = NO_BASE
        self.rebuild()

    def build_branch(self, branch):
        """The tree of the files that the branch changed: each folder with the
        changed files inside it."""
        kids = {}
        for path in branch["paths"]:
            parts = path.split("/")
            for n in range(len(parts)):
                rel, name = "/".join(parts[:n]), parts[n]
                full = "/".join(parts[:n + 1])
                kids.setdefault(rel, {})[name] = (n + 1 < len(parts), full)
        self.branch_kids = {}
        for rel, found in kids.items():
            depth = rel.count("/") + 1 if rel else 0
            nodes = [Node(full, name, is_dir, depth) for name, (is_dir, full) in found.items()]
            nodes.sort(key=lambda n: (not n.is_dir, n.name.casefold(), n.name))
            self.branch_kids[rel] = nodes
        self.branch_open = set(kids)
        self.branch_dirs = set(kids) - {""}

    def rebuild(self):
        """Make the rows again, and keep the cursor on its entry."""
        node = self.chosen()
        self.flatten()
        self.go_rel(node.rel if node else "")

    # Drawing ----------------------------------------------------------------------

    def layout(self):
        self.rows, self.cols, _ = self.fit(*pager.terminal_size(self.fd_out))
        self.height = max(1, self.rows - 1)
        self.top = max(0, min(self.top, self.bottom()))
        self.keep_cursor()
        self.target = None

    def keep_cursor(self):
        if self.cursor < self.top:
            self.top = self.cursor
        elif self.cursor >= self.top + self.height:
            self.top = self.cursor - self.height + 1
        self.top = max(0, min(self.top, self.bottom()))

    def row(self, k):
        """The text of the row K: the name with its indent, and at the right
        edge the line counts and the letter of the status."""
        node, chosen = self.rows_list[k], k == self.cursor
        kind = self.kind(node)
        letter = ""
        if kind:
            letter = "\u2022" if node.is_dir and kind in ("mod", "conflict") else LETTERS[kind]
        color = self.codes[STYLES[kind]] if kind else (self.codes["head"] if node.is_dir else "")
        counts = ""
        if not node.is_dir and kind in ("add", "mod", "del", "conflict"):
            found = self.counts_of(node.rel)
            if found:
                counts = " ".join(text for text in ("+%d" % found[0] if found[0] else "",
                                                     "\u2212%d" % found[1] if found[1] else "") if text)
        opened = self.is_open(node.rel)
        lead = "  " * node.depth + ((UP if opened else CLOSED) if node.is_dir else "  ")
        if self.lazy:
            # The lazygit look: the git code stands before the name, and the letter is not at the right.
            lead = mode.lazy_code(self.lazy_status(node), self.lazy_codes) + " " + lead
            letter = ""
        room = self.cols - 2 - cells.width_of(lead)
        if self.icons:
            glyph, family = icons.icon(node.name, node.is_dir, opened)
            lead += (self.codes["t_ignored"] if kind == "ignored" else self.icon_codes[family]) + glyph + \
                cells.RESET + " "
            room -= 2  # The letter, and one cell of room, are at the right.
        name = node.shown + ("/" if node.is_dir else "")
        if counts and cells.width_of(name) + len(counts) + 1 > room:
            counts = ""  # The counts show only when the whole name fits with them.
        name = cells.cut(name, max(1, room - (len(counts) + 1 if counts else 0)))
        gap = max(1, room - cells.width_of(name) - len(counts))
        style = (cells.BOLD if node.is_dir else "") + ("\033[9m" if kind == "del" else "")
        text = lead + color + style + name + cells.RESET + " " * gap
        if counts:
            text += self.codes["number"] + counts + cells.RESET
        text += (" " + color + letter + cells.RESET) if letter else "  "
        if chosen:
            return cells.bg(ui.UI_ROW) + text.replace(cells.RESET, cells.RESET + cells.bg(ui.UI_ROW)) + cells.RESET
        return text

    def lazy_status(self, node):
        """The two-letter code of git for NODE: its status, or two spaces."""
        g = self.git
        if not g or node.is_dir:
            return "  "
        if self.branch_mode and g["branch"]:
            found = g["branch"]["paths"].get(node.rel)
            return {"A": "A ", "M": "M ", "D": "D ", "?": "??", "U": "UU"}.get(found, "M " if found else "  ")
        code = g["status"].get(node.rel) or g["status"].get(node.rel + "/") or ""
        if not code and node.rel in g["ignored"]:
            return "!!"
        return code if len(code) == 2 else "  "

    def counts_of(self, rel):
        g = self.git
        if not g:
            return None
        if self.branch_mode and g["branch"]:
            return g["branch"]["counts"].get(rel)
        return g["counts"].get(rel)

    def draw(self):
        out = ["\033[?2026h"]
        total = len(self.rows_list)
        for y in range(self.height):
            k = self.top + y
            out.append(f"\033[{y + 1};1H\033[2K")
            if k < total:
                out.append(self.row(k))
            elif k == 0:
                out.append(" " + ui.sgr(ui.UI_DIM) + "An empty folder." + cells.RESET)
        out.append(self.status())
        out.append(self.help_over())
        out.append("\033[?2026l")
        self.write("".join(out))

    def frame_title(self):
        return "Files"

    def frame_hint(self):
        total = len(self.rows_list)
        return f"{self.cursor + 1} of {total}" if total else ""

    def status(self):
        total = len(self.rows_list)
        left = f" {cells.CONTROL.sub('?', os.path.basename(self.root) or self.root)} "
        middle = f" {self.cursor + 1 if total else 0}/{total} "
        if self.message:
            return self.status_bar(left, middle, self.message)
        if self.branch_mode and self.git and self.git["branch"]:
            info = f"against {self.git['branch']['name']}: {len(self.git['branch']['paths'])} files"
        elif self.in_repo and not self.git:
            info = "reading git"
        elif self.git:
            changed = sum(1 for p in self.git["status"])
            info = f"{changed} changed" if changed else "No change"
        else:
            info = ""
        keys = "F1: keys   q: close"
        if cells.width_of(left) + len(middle) + len(keys) + 2 > self.cols:
            middle = ""
        if cells.width_of(left) + len(keys) + 2 > self.cols:
            keys = "q: close"
        room = self.cols - cells.width_of(left) - len(middle) - len(keys) - 5
        info = info if cells.width_of(info) <= room else ""
        return self.status_bar(left, middle, f"{info}   {keys}" if info else keys)

    # Moves -------------------------------------------------------------------------

    def move(self, step):
        if self.rows_list:
            self.cursor = max(0, min(self.cursor + step, len(self.rows_list) - 1))
            self.keep_cursor()

    def is_open(self, rel):
        return rel in (self.branch_open if self.branch_mode else self.open)

    def expand(self, node):
        opened = self.branch_open if self.branch_mode else self.open
        if node.rel in opened:
            return
        opened.add(node.rel)
        if not self.branch_mode:
            self.read(node.rel)
            self.start_git()
        self.rebuild()

    def collapse(self, node):
        opened = self.branch_open if self.branch_mode else self.open
        opened.discard(node.rel)
        self.rebuild()

    def right(self):
        node = self.chosen()
        if not node or not node.is_dir:
            return
        if self.is_open(node.rel):
            if self.cursor + 1 < len(self.rows_list) and self.rows_list[self.cursor + 1].rel.startswith(node.rel + "/"):
                self.move(1)
        else:
            self.expand(node)

    def left(self):
        node = self.chosen()
        if not node:
            return
        if node.is_dir and self.is_open(node.rel) and node.rel:
            self.collapse(node)
            return
        parent = node.rel.rpartition("/")[0]
        if parent:
            self.go_rel(parent)

    def activate(self):
        node = self.chosen()
        if not node:
            return
        if node.is_dir:
            if self.is_open(node.rel):
                self.collapse(node)
            else:
                self.expand(node)
        elif node.ghost or (self.branch_mode and self.kind(node) == "del"):
            self.message = f"{node.shown} is deleted."
        else:
            self.open_file(node, False)

    # Opening files and diffs -----------------------------------------------------------

    def place(self):
        from . import panes
        return panes.Place.active()

    def yank_key(self, key):
        """The key after y: copy the path of the chosen row. p is the absolute
        path, and P the path from the top of the tree."""
        node = self.chosen()
        if key in ("p", "P") and node:
            path = self.path_of(node.rel)
            if key == "P":
                path = node.rel or "."
            how = clipboard.copy(path, self.write)
            self.message = (f"Copied the path {path}" + ("" if how == "terminal" else f" ({how})")) if how else \
                "No clipboard command was found, and the terminal got nothing."
        elif key != "esc":
            self.message = "Copy: p path   P path from the top of the tree"

    def open_file(self, node, ask, keep=False):
        """Show the file of NODE. See open_path."""
        self.open_path(self.path_of(node.rel), ask, keep)

    def open_path(self, path, ask, keep=False, where="", read=True):
        """Show the file PATH in the viewer, in a pane next to the tree, through the
        placement of quick open. The viewer is the preview viewer of the tab:
        a later Enter shows its file in the same pane (previews.py), as the
        preview tab of VS Code does. With ASK, a menu asks where first, and
        with KEEP (the key p), the file gets a pane of its own: neither of
        them reuses the preview viewer. WHERE (right, left, down, up, or tab)
        is a place that the person chose already, and READ False opens the
        editor: quick open gives them."""
        from . import editor, panes
        place = self.place()
        if not place.pane:
            self.message = "Outside Herdr there is no other pane to open the file in."
            return
        preview = not ask and not keep and not where and read and not editor.is_markdown(path) and editor.is_viewable(path)
        if preview and not panes.editor_pane(place.tab) and self.reuse(place, path):
            return
        if ask:
            where = self.menu()
            if not where:
                return
            place.where = where
        elif where:
            place.where = where
        elif not panes.editor_pane(place.tab):
            # No Neovim or Vim in the tab to take the file: open the viewer on the
            # right of the pane beside the tree, so that the tree keeps its width.
            beside = self.beside(place.pane)
            if beside:
                place.pane, place.where = beside, "right"
        try:
            panes.open_target(place, path, self.root, "", self.home, read=read, preview=preview)
        except core.Fail as fail:
            self.message = str(fail)

    def reuse(self, place, path):
        """Show PATH in the preview viewer of the tab, and give it the focus.
        False when the tab has none, for example when it was closed or kept
        with p, so that the caller opens a new one."""
        from . import panes
        found = previews.find(self.home, os.environ.get("HERDR_SOCKET_PATH", ""), place.tab)
        if not found or not previews.send(self.home, found[0], path):
            return False
        if found[1]:
            panes.focus_pane(found[1])
        return True

    def beside(self, pane):
        """The pane on the right of PANE, or "" when there is none."""
        from . import terminal
        found = terminal.call("pane", "neighbor", "--pane", pane, "--direction", "right") or {}
        return (found.get("neighbor") or {}).get("neighbor_pane_id", "")

    def menu(self):
        """Ask where a file opens, with the menu of quick open. The tree gives
        back the screen to the menu, and takes it again."""
        from . import places
        self.leave()
        try:
            return places.choose(self.home, "tree", places.PANES)
        finally:
            self.enter()
            self.layout()

    def diff_command(self, node):
        """The shell command that shows the git diff of the file NODE: against
        the default branch in branch mode, else against the last commit, or the
        whole file for a new one. It waits for Enter at the end, so that a short
        diff stays on the screen."""
        rel = node.rel
        kind = self.kind(node)
        base = "HEAD"
        if self.branch_mode and self.git and self.git["branch"]:
            base = "$(git merge-base HEAD %s)" % shlex.quote(self.git["branch"]["name"])
        if kind == "new":
            diff = "git --no-pager diff --no-index --color=always -- /dev/null %s" % shlex.quote(rel)
        else:
            diff = "git --no-pager diff --color=always %s -- %s" % (base, shlex.quote(rel))
        pager_cmd = '${PAGER:-less}'
        script = "%s | %s -R; printf '\\nPress Enter to close. '; read -r _" % (diff, pager_cmd)
        return "exec sh -c " + shlex.quote(script)

    def show_diff(self):
        node = self.chosen()
        if not node or node.is_dir:
            return
        if not self.git or not self.kind(node) or self.kind(node) == "ignored":
            self.message = "No change to show."
            return
        from . import panes
        place = self.place()
        if not place.pane:
            self.message = "Outside Herdr there is no other pane to show the diff in."
            return
        panes.run_at(place, "right", "diff " + node.shown, self.root, self.diff_command(node))

    def find_file(self):
        """Quick open from the tree, in the folder of the top. The search needs
        room, so the tree pane gets wider while the menu is open, and has its
        old width again before the file opens (see treepane.widen)."""
        from . import quickopen, treepane
        pane = os.environ.get("HERDR_PANE_ID", "")
        was = treepane.widen(pane) if pane else None
        self.leave()
        try:
            root, key, name, _ = quickopen.choose(self.root, [], self.home)
        except core.Fail as fail:
            root, key, name = "", "", ""
            self.message = str(fail)
        finally:
            self.enter()
            treepane.restore(pane, was)
            self.layout()
        if name:
            self.open_path(os.path.join(root, name), False, where=quickopen.KEYS.get(key, ""), read=key != "ctrl-e")

    def toggle_branch(self):
        if not self.in_repo:
            self.message = "This folder is not in a git repository."
            return
        if self.branch_mode:
            self.branch_mode = False
            self.rebuild()
            return
        self.branch_mode = self.branch_wanted = True
        if self.git and self.git["wanted"]:
            if self.git["branch"]:
                self.rebuild()
            else:
                self.branch_mode = False
                self.message = NO_BASE
            return
        self.message = COMPARING
        self.rebuild()
        self.start_git()

    # Keys --------------------------------------------------------------------------------

    def handle(self, key):
        """Act on KEY. Returns False to quit."""
        self.message = ""
        if self.helping:
            self.helping = False
            return True
        if isinstance(key, tuple):
            self.mouse(key)
            return True
        page = max(1, self.height - 2)
        if self.yank:
            self.yank = False
            self.yank_key(key)
            return True
        undo, self.g_undo = self.g_undo, None
        if key == "?" and undo is not None:
            self.cursor = undo  # g? shows the help, as in the file trees of Neovim: g has moved already.
            self.keep_cursor()
            self.helping = True
            return True
        if key in ("q", "Q", "\x03"):
            return False
        if key in ("j", "down", "\x0e"):
            self.move(1)
        elif key in ("k", "up", "\x10"):
            self.move(-1)
        elif key in (" ", "f", "pgdn", "\x06"):
            self.move(page)
        elif key in ("pgup", "\x02"):
            self.move(-page)
        elif key == "\x04":
            self.move(page // 2)
        elif key in ("u", "\x15"):
            self.move(-(page // 2))
        elif key in ("g", "home"):
            if key == "g":
                self.g_undo = self.cursor
            self.move(-len(self.rows_list))
        elif key in ("G", "end"):
            self.move(len(self.rows_list))
        elif key in ("l", "right"):
            self.right()
        elif key in ("h", "left"):
            self.left()
        elif key in ("\r", "\n"):
            self.activate()
        elif key == "o":
            node = self.chosen()
            if node and not node.is_dir:
                self.open_file(node, True)
        elif key == "y":
            self.yank = True
            self.message = "Copy: p path   P path from the top of the tree"
        elif key == "p":
            node = self.chosen()
            if node and not node.is_dir:
                self.open_file(node, False, keep=True)
        elif key == "d":
            self.show_diff()
        elif key == "b":
            self.toggle_branch()
        elif key == "/":
            self.find_file()
        elif key == "r":
            self.refresh(force=True)
            self.message = "Loaded again."
        elif key in ("?", "f1"):
            self.helping = True
        return True

    def mouse(self, key):
        kind, *where = key
        if kind == "wheel":
            self.move(where[0])
        elif kind == "click":
            row, _ = where
            k = self.top + row - 1
            if row <= self.height and k < len(self.rows_list):
                # One click acts, as in lazygit: it chooses the row, and opens
                # the file or the folder, or closes an open folder.
                self.cursor = k
                self.activate()

    # Changes on the disk and in git ------------------------------------------------------

    def refresh(self, force=False):
        """Read again the open folders that changed (all of them with FORCE),
        and run git again."""
        if not self.branch_mode:
            for rel in list(self.open):
                try:
                    stamp = os.stat(self.path_of(rel)).st_mtime_ns
                except OSError:
                    stamp = None
                if force or stamp != self.stamps.get(rel):
                    self.read(rel)
            self.open = {rel for rel in self.open if self.stamps.get(rel) is not None or rel == ""}
        self.rebuild()
        self.start_git()

    def probe(self):
        """A cheap look for a change: the time of each open folder, the git
        index, and the files that show. Returns a value that changes when
        something did."""
        stamp = []
        if not self.branch_mode:
            for rel in self.open:
                try:
                    stamp.append(os.stat(self.path_of(rel)).st_mtime_ns)
                except OSError:
                    stamp.append(0)
        if self.git:
            for name in ("index", "HEAD"):
                try:
                    stamp.append(os.stat(os.path.join(self.git["git_dir"], name)).st_mtime_ns)
                except OSError:
                    stamp.append(0)
        newest = 0
        for node in self.rows_list[self.top:self.top + self.height]:
            if node.is_dir or node.ghost:
                continue
            try:
                newest = max(newest, os.stat(self.path_of(node.rel)).st_mtime_ns)
            except OSError:
                pass
        # A file that is newer than the last run of git has a change that the
        # colors do not show yet.
        stamp.append(newest if newest > self.asof else 0)
        return tuple(stamp)

    def idle_timeout(self):
        return SETTLE if self.changed_at else CHECK

    def check(self):
        """Look for a change, and refresh when it has settled: nothing changed
        for SETTLE seconds, or LONGEST seconds passed since the first change.
        Returns True when the screen needs a new frame."""
        now = time.monotonic()
        stamp = self.probe()
        if self.seen is None:
            self.seen = stamp
            return False
        if stamp != self.seen:
            self.seen = stamp
            self.changed_at = now
            self.first_change = self.first_change or now
        if self.changed_at and (now - self.changed_at >= SETTLE or now - self.first_change >= LONGEST):
            self.changed_at = self.first_change = 0.0
            self.refresh()
            self.seen = self.probe()
            return True
        return False

    def follow(self):
        """Follow the file that the viewer of this tab shows (reveal.py): when
        the file of the tab changed, open the folders down to the path, put
        the cursor on its row, and scroll to it. The focus stays where it is.
        A path outside the tree changes nothing. The check is one stat of one
        small file. Returns True when the screen needs a new frame."""
        if self.shown_file is None:
            env = os.environ
            socket, tab = env.get("HERDR_SOCKET_PATH", ""), env.get("HERDR_TAB_ID", "")
            self.shown_file = reveal.shown_file(self.home, socket, tab) if socket and tab else ""
            self.shown_stamp = reveal.stamp(self.shown_file) if self.shown_file else 0
            return False
        if not self.shown_file:
            return False
        stamp = reveal.stamp(self.shown_file)
        if stamp == self.shown_stamp:
            return False
        self.shown_stamp = stamp
        if not stamp or not reveal.enabled(self.home):
            return False
        return self.reveal_path(reveal.read(self.shown_file))

    def reveal_path(self, path):
        """Show the file PATH in the tree: open the folders on the way, and
        put the cursor on its row. False when the file is outside the tree, or
        has no row (for example a file that branch mode does not list)."""
        root = os.path.realpath(self.root)
        rel = os.path.relpath(os.path.realpath(path), root) if path else ".."
        if rel == "." or rel == ".." or rel.startswith("../"):
            return False
        node = self.chosen()
        if node and node.rel == rel:
            return False
        opened = self.branch_open if self.branch_mode else self.open
        before = set(opened)
        parts = rel.split("/")
        for n in range(len(parts)):
            opened.add("/".join(parts[:n]))
        self.flatten()
        for k, row in enumerate(self.rows_list):
            if row.rel == rel:
                self.cursor = k
                self.keep_cursor()
                if opened != before and not self.branch_mode:
                    self.start_git()
                return True
        opened.clear()
        opened.update(before)
        self.flatten()
        return False

    def idle(self):
        """Follow the viewer, then look for a change (see check). Returns True
        when the screen needs a new frame."""
        moved = self.follow()
        return self.check() or moved

    def event(self, key):
        if key == "resize":
            self.layout()
            return True
        if key == "git":
            if self.git_again:
                self.start_git()
            self.apply_git()
            return True
        return self.handle(key)

    def run(self):
        previous = signal.signal(signal.SIGWINCH, lambda *_: self.wake(b"r"))
        self.enter()
        try:
            self.layout()
            self.start_git()
            self.loop()
        finally:
            self.leave()
            signal.signal(signal.SIGWINCH, previous)
        return 0


def print_tree(path, out=None):
    """Print the entries at the top of the tree with no terminal, for a pipe."""
    import sys
    out = out or sys.stdout.write
    for entry in folder.read_folder(path):
        out(entry.shown + "\n")
    return 0


def view(path, home):
    """hopen --tree-here FOLDER."""
    import sys
    if not os.path.isdir(path):
        raise core.Fail(f"No folder {path}.")
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return print_tree(path)
    look = mode.look(home)
    mode.apply_ui(look)
    sys.stdout.flush()
    try:
        tree = Tree(path, home, look=look)
    except OSError as error:
        raise core.Fail(f"Cannot read {path}: {error.strerror}.")
    return tree.run()


def main(args, home=None):
    """The arguments after --tree-here: [FOLDER]."""
    import sys
    home = os.environ.get("HOME", "") if home is None else home
    args = list(args)
    if args[:1] in (["-h"], ["--help"]):
        print(USAGE)
        return 0
    if args[:1] == ["--"]:
        args = args[1:]
    if len(args) > 1 or (args and args[0].startswith("-")):
        print(USAGE, file=sys.stderr)
        return 2
    try:
        return view(args[0] if args else ".", home)
    except core.Fail as fail:
        return fail.code
