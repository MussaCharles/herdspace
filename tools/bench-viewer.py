#!/usr/bin/env python3
"""Measure the code viewer (hopen --view): the first screen, a scroll frame,
a jump to the end, and the start of the process in a pseudo terminal. Then
the same for the folder list (hopen --view FOLDER) of a folder of 5,000
entries, with git. Then the picker of hopen --open on the same folder and on
a folder of 50,000 entries: the first frame, the full read, and a key of the
filter. Last, the project tree (hopen --tree-here) of a large
repository: the first frame, an expanded folder, a refresh, and the run of git.

Usage: tools/bench-viewer.py [FILE]   With no FILE, a file of 10,000 lines of
Python from the modules of hopen. It prints one RESULT line for each number.
Set BENCH_REPO=PATH to measure the project tree on a repository of yours,
instead of the generated one of 50,000 files. Nothing in PATH changes.
It uses its own temporary home, so it never reads or changes yours.
"""
import os
import pty
import select
import signal
import shutil
import statistics
import struct
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
from hopen import folder, mode, opener, previews, reader, themes, tree, viewer  # noqa: E402
try:
    from hopen import reveal  # noqa: E402
except ImportError:  # An older release has no reveal.
    reveal = None
try:
    from hopen import outline, symbols  # noqa: E402
except ImportError:  # An older release has no symbols.
    outline = symbols = None

ROWS, COLS = 50, 120


def sample_file(folder, lines=10000):
    """A Python file of LINES lines, from the modules of hopen."""
    source = []
    for name in sorted(os.listdir(os.path.join(ROOT, "lib", "hopen"))):
        if name.endswith(".py"):
            with open(os.path.join(ROOT, "lib", "hopen", name), encoding="utf-8") as f:
                source += f.read().split("\n")
    out = (source * (lines // len(source) + 1))[:lines]
    path = os.path.join(folder, "sample.py")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    return path


def fresh(path, home, look="dark", rows=None, cols=None):
    rows, cols = rows or ROWS, cols or COLS
    null = os.open(os.devnull, os.O_WRONLY)
    v = viewer.Viewer(path, home, fd_in=0, fd_out=null, look=look)
    v.scan_due = False  # The scan of the symbols is measured on its own (symbols_section), not by chance in a later number.
    v.head = 1 if getattr(v, "crumbs", None) else 0  # The path at the top takes one row.
    rows, cols, _ = getattr(v, "fit", lambda r, c: (r, c, None))(rows, cols)  # The lazygit style takes a row and a column on each side.
    v.rows, v.cols, v.height = rows, cols, rows - 1 - v.head
    v.text_width = cols - v.number_width - 2
    return v


def first_screen(path, home):
    start = time.perf_counter()
    fresh(path, home).draw()
    return (time.perf_counter() - start) * 1000


def scroll_frame(path, home):
    """The time of a frame while the wheel scrolls 3 lines, with cold colors."""
    v = fresh(path, home)
    v.draw()
    times = []
    for top in range(0, v.bottom(), 3):
        start = time.perf_counter()
        v.top = top
        v.draw()
        times.append((time.perf_counter() - start) * 1000)
    return statistics.mean(times), max(times)


def jump_end(path, home):
    v = fresh(path, home)
    v.draw()
    start = time.perf_counter()
    v.top = v.bottom()
    v.draw()
    return (time.perf_counter() - start) * 1000


def preview_switch(path, home):
    """The time from a file that the tree sends to the first frame of the next
    file in the preview viewer: the mailbox, the new viewer, and its frame."""
    v = fresh(path, home)
    v.draw()
    os.makedirs(previews.folder(home), exist_ok=True)
    with open(os.path.join(previews.folder(home), f"{os.getpid()}.open"), "w", encoding="utf-8") as f:
        f.write(path)
    start = time.perf_counter()
    v.open_next()
    n = v.next_viewer
    n.head = 1 if getattr(n, "crumbs", None) else 0
    n.rows, n.cols, n.height = ROWS, COLS, ROWS - 1 - n.head
    n.text_width = COLS - n.number_width - 2
    n.draw()
    return (time.perf_counter() - start) * 1000


def viewer_idle_poll(path, home):
    """The cost of one idle poll of the viewer when the file did not change:
    one stat. The best of 200 runs."""
    v = fresh(path, home)
    v.draw()
    times = []
    for _ in range(200):
        v.checked = 0.0
        start = time.perf_counter()
        v.idle()
        times.append((time.perf_counter() - start) * 1000)
    return min(times)


def viewer_reload(path, home):
    """The time from a changed file to the redraw: read the file again, lay it
    out, and draw. The text of one line changes in the middle."""
    v = fresh(path, home)
    v.draw()
    v.scan_due = False  # The scan of the first load ended long ago, in a viewer that has run for a while.
    with open(path, encoding="utf-8") as f:
        text = f.read()
    changed = text.replace("import", "import  ", 1) if "import" in text else text + "x"
    with open(path, "w", encoding="utf-8") as f:
        f.write(changed)
    try:
        os.utime(path, (time.time() + 5, time.time() + 5))
        start = time.perf_counter()
        v.settling = 0.0
        v.checked = 0.0
        v.idle()  # The first look sees the change and waits for it to settle.
        v.checked = 0.0
        v.idle()
        v.draw()
        took = (time.perf_counter() - start) * 1000
    finally:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    return took


def preview_send(home):
    """The cost of the tree for one Enter on a file when a preview viewer
    runs: find the viewer of the tab, and send it the path."""
    old = signal.signal(signal.SIGUSR1, lambda *_: None)
    try:
        registry = previews.register(home, "/bench/herdr.sock", "t1", "p1")
        start = time.perf_counter()
        found = previews.find(home, "/bench/herdr.sock", "t1")
        previews.send(home, found[0], "/bench/a.py")
        took = (time.perf_counter() - start) * 1000
        previews.unregister(registry)
    finally:
        signal.signal(signal.SIGUSR1, old)
    return took


def copy_lines(path, home):
    """The time of v, 1,000 lines of selection, and y: the text and the OSC 52
    escape. The clipboard command is left out (SSH is set), because it is
    another program."""
    os.environ["SSH_CONNECTION"] = "bench"
    try:
        v = fresh(path, home)
        v.draw()
        start = time.perf_counter()
        v.choose(1)
        v.handle("v")
        v.handle("G") if False else v.choose(1000)
        v.handle("y")
        return (time.perf_counter() - start) * 1000
    finally:
        del os.environ["SSH_CONNECTION"]
def select_drag(path, home):
    """The time of one drag event with the left button down, and the frame that
    shows the selection: the pointer sweeps down and up over the screen, from
    a press on the first row. Then the release, which copies the text (the
    escape only: SSH is set, so no clipboard command runs)."""
    os.environ["SSH_CONNECTION"] = "bench"
    try:
        v = fresh(path, home)
        v.draw()
        first = 1 + v.head
        v.handle(("click", first, v.number_width + 3))
        times = []
        for n in range(1000):
            sweep = n % (2 * v.height)
            row = first + (sweep if sweep < v.height else 2 * v.height - sweep - 1)
            start = time.perf_counter()
            v.handle(("drag", row, v.number_width + 3 + n % 40))
            v.draw()
            times.append((time.perf_counter() - start) * 1000)
        start = time.perf_counter()
        v.handle(("release", first, 5))
        return statistics.mean(times), max(times), (time.perf_counter() - start) * 1000
    finally:
        del os.environ["SSH_CONNECTION"]


def changed_repo(work, changed=2000, removed=500):
    """A repository with a file of 10,000 lines, then CHANGED lines of it
    changed and REMOVED lines removed in the working tree. Returns the path."""
    repo = os.path.join(work, "changed")
    os.makedirs(repo)
    path = sample_file(repo)
    git = lambda *a: subprocess.run(["git", "-C", repo, "-c", "user.name=b", "-c", "user.email=b@example.invalid",
                                     "-c", "commit.gpgsign=false", *a], check=True, capture_output=True)
    git("init", "-q")
    git("add", "sample.py")
    git("commit", "-q", "-m", "bench")
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    for n in range(0, changed * 4, 4):  # Every 4th line.
        lines[n] = lines[n] + "  # changed"
    for n in range(2, removed * 15, 15):  # Every 15th line goes.
        lines[n] = None
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(x for x in lines if x is not None))
    return path


def changed_file(path, home):
    """(git ms, apply_marks ms, first frame after it, scroll mean, scroll max) of a file with many changes. git
    runs in the background, and apply_marks and the frame run in the loop."""
    start = time.perf_counter()
    result = viewer.git_marks(path)
    git_ms = (time.perf_counter() - start) * 1000
    v = fresh(path, home)
    v.draw()
    v.git_result = result
    start = time.perf_counter()
    v.apply_marks()
    apply_ms = (time.perf_counter() - start) * 1000
    start = time.perf_counter()
    v.draw()
    frame = (time.perf_counter() - start) * 1000
    times = []
    for top in range(0, v.bottom(), 3):
        start = time.perf_counter()
        v.top = top
        v.draw()
        times.append((time.perf_counter() - start) * 1000)
    return git_ms, apply_ms, frame, statistics.mean(times), max(times)


def changed_first_screen(path, home):
    """The first frame of the file with many changes: git has not answered, so it is the plain first frame."""
    return first_screen(path, home)


def sample_markdown(folder, sections=300):
    """A Markdown file with SECTIONS sections: a heading, a paragraph, a list, a code block, a table, and an image
    in every 10th one. Returns the path."""
    import base64
    png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGD4DwABBAEAHnOcQAAAAABJRU5ErkJggg==")
    with open(os.path.join(folder, "pic.png"), "wb") as f:
        f.write(png)
    parts = ["---\ntitle: bench\n---\n"]
    for n in range(sections):
        parts.append(f"## Section {n}\n\nA paragraph with **bold**, `code`, and a [link](http://example.invalid/{n}) "
                     "that is long enough to wrap onto a second line of the rendered page, and a little more text.\n\n"
                     f"- item one of {n}\n- item two\n  - nested\n\n```python\ndef f{n}(x):\n    return x + {n}\n```\n\n"
                     "| key | action |\n|-----|--------|\n| q | quit |\n| j | down |\n")
        if n % 10 == 0:
            parts.append("\n![picture](pic.png)\n")
    path = os.path.join(folder, "big.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
    return path


def reader_fresh(path, home):
    null = os.open(os.devnull, os.O_WRONLY)
    r = reader.Reader(path, home, image_mode="off", fd_out=null)
    reader.terminal_size = lambda fd: (ROWS, COLS, None)
    return r


def reader_first_frame(path, home):
    """Open the file in the reader: read, render, and draw the first frame."""
    start = time.perf_counter()
    r = reader_fresh(path, home)
    r.load()
    r.layout()
    r.draw()
    return (time.perf_counter() - start) * 1000


def reader_scroll_frame(path, home):
    """(mean, max) ms of the frames of a scroll through the rendered file."""
    r = reader_fresh(path, home)
    r.load()
    r.layout()
    r.draw()
    times = []
    for top in range(0, r.bottom(), 3):
        start = time.perf_counter()
        r.top = top
        r.draw()
        times.append((time.perf_counter() - start) * 1000)
    return statistics.mean(times), max(times)


def switch_to_source(path, home):
    """The time from m in the reader to the first frame of the source in the viewer."""
    r = reader_fresh(path, home)
    r.load()
    r.layout()
    start = time.perf_counter()
    v = fresh(path, home)
    v.draw()
    return (time.perf_counter() - start) * 1000


def switch_to_rendered(path, home):
    """The time from m in the viewer to the first frame of the rendered file in the reader."""
    return reader_first_frame(path, home)


def reader_selection_frame(path, home):
    """(mean, max) ms of a frame while the mouse drags a selection down the rendered file."""
    if not hasattr(reader.Reader, "sel_span"):
        return None
    r = reader_fresh(path, home)
    r.load()
    r.layout()
    r.draw()
    times = []
    r.press(5, r.left + 3)
    for row in range(5, ROWS - 1):
        start = time.perf_counter()
        r.drag(row, r.left + 30)
        r.draw()
        times.append((time.perf_counter() - start) * 1000)
    return statistics.mean(times), max(times)


def search_big(work, home):
    """Search in a file of 100,000 lines: the first / (count, first match),
    n to the next match, and the frame that marks the matches. The best of 3
    runs of a common word, and of a word that is not in the file."""
    path = sample_file(work, 100000)
    out = {}
    for label, query in (("common", "import"), ("rare", "unlikely_zzz_word"), ("one_letter", "e")):
        firsts, nexts, frames, typed = [], [], [], []
        for _ in range(3):
            v = fresh(path, home)
            v.draw()
            start = time.perf_counter()
            v.set_query(query)
            v.next_match(1)
            firsts.append((time.perf_counter() - start) * 1000)
            start = time.perf_counter()
            v.next_match(1)
            nexts.append((time.perf_counter() - start) * 1000)
            start = time.perf_counter()
            v.draw()
            frames.append((time.perf_counter() - start) * 1000)
            start = time.perf_counter()  # One more letter typed: a new search of the same text.
            v.set_query(query + "s")
            v.next_match(1)
            typed.append((time.perf_counter() - start) * 1000)
        out[label] = (min(firsts), min(nexts), min(frames), min(typed))
    return out


def process_start(path, home, command, quit=b"q"):
    """The time from the start of COMMAND in a pseudo terminal to the end of
    its first frame."""
    pid, fd = pty.fork()
    if pid == 0:
        os.environ["HOME"] = home
        os.environ.pop("HERDR_ENV", None)
        os.execvp(command[0], command)
    import fcntl
    import termios
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLS, 0, 0))
    start, data = time.perf_counter(), b""
    while b"\033[?2026l" not in data and time.perf_counter() - start < 10:
        if select.select([fd], [], [], 0.5)[0]:
            try:
                data += os.read(fd, 65536)
            except OSError:
                break
    took = (time.perf_counter() - start) * 1000
    os.write(fd, quit)
    end = time.time() + 5
    while time.time() < end:
        if select.select([fd], [], [], 0.2)[0]:
            try:
                if not os.read(fd, 65536):
                    break
            except OSError:
                break
    os.waitpid(pid, 0)
    return took


def sample_folder(work, entries=5000):
    """A git repository with ENTRIES entries at its top: half files, half
    folders, a few changed files, and an ignored folder."""
    path = os.path.join(work, "folder")
    os.makedirs(path)
    for n in range(entries // 2):
        open(os.path.join(path, f"file_{n}.txt"), "w").close()
        os.mkdir(os.path.join(path, f"folder_{n}"))
    with open(os.path.join(path, ".gitignore"), "w") as f:
        f.write("build/\n")
    os.mkdir(os.path.join(path, "build"))
    git = ["git", "-C", path, "-c", "user.name=b", "-c", "user.email=b@example.invalid", "-c", "commit.gpgsign=false"]
    subprocess.run(git + ["init", "-q"], check=True)
    subprocess.run(git + ["add", "-A"], check=True)
    subprocess.run(git + ["commit", "-qm", "sample"], check=True)
    for n in range(0, 50, 5):
        with open(os.path.join(path, f"file_{n}.txt"), "w") as f:
            f.write("changed\n")
    return path


def folder_fresh(path, home):
    null = os.open(os.devnull, os.O_WRONLY)
    v = folder.FolderView(path, home, fd_in=0, fd_out=null)
    v.head = 1 if getattr(v, "crumbs", None) else 0
    v.rows, v.cols, v.height = ROWS, COLS, ROWS - 1 - v.head
    return v


def folder_first_frame(path, home):
    start = time.perf_counter()
    folder_fresh(path, home).draw()
    return (time.perf_counter() - start) * 1000


def folder_move_frame(path, home):
    v = folder_fresh(path, home)
    v.draw()
    times = []
    for _ in range(1000):
        start = time.perf_counter()
        v.handle("j")
        v.draw()
        times.append((time.perf_counter() - start) * 1000)
    return statistics.mean(times), max(times)


def folder_git(path):
    start = time.perf_counter()
    folder.git_status(path)
    return (time.perf_counter() - start) * 1000


def open_fresh(path, home):
    null = os.open(os.devnull, os.O_WRONLY)
    v = opener.Opener(path, home, fd_in=0, fd_out=null)
    v.rows, v.cols, v.height = ROWS, COLS, ROWS - 2
    return v


def open_first_frame(path, home):
    start = time.perf_counter()
    open_fresh(path, home).draw()
    return (time.perf_counter() - start) * 1000


def open_full_read(path, home):
    """The time to read and sort the whole folder, which the first frame does not wait for."""
    start = time.perf_counter()
    opener.order(opener.Reader(path).take())
    return (time.perf_counter() - start) * 1000


def open_key_frame(path, home):
    """The mean and the largest time of a key of the filter and its frame, on the complete list."""
    v = open_fresh(path, home)
    v.draw()
    deadline = time.time() + 20
    while v.found is None and v.reading and time.time() < deadline:
        time.sleep(0.01)
    v.finish_read()
    times = []
    for _ in range(20):
        for char in "file_1":
            start = time.perf_counter()
            v.handle(char)
            v.draw()
            times.append((time.perf_counter() - start) * 1000)
        v.handle("\x15")
        v.draw()
    return statistics.mean(times), max(times)


def sample_repo(work, folders=500, per_folder=100):
    """A git repository of FOLDERS x PER_FOLDER files, with a few changes, an
    untracked folder, and an ignored folder."""
    path = os.path.join(work, "repo")
    for n in range(folders):
        os.makedirs(os.path.join(path, "src", f"module_{n // 25}", f"part_{n}"))
        for k in range(per_folder):
            with open(os.path.join(path, "src", f"module_{n // 25}", f"part_{n}", f"file_{k}.py"), "w") as f:
                f.write("x = 1\n")
    with open(os.path.join(path, ".gitignore"), "w") as f:
        f.write("build/\n")
    os.makedirs(os.path.join(path, "build", "out"))
    os.makedirs(os.path.join(path, "data"))
    for n in range(5000):  # One flat folder, as many projects have.
        with open(os.path.join(path, "data", f"record_{n}.json"), "w") as f:
            f.write("{}\n")
    git = ["git", "-C", path, "-c", "user.name=b", "-c", "user.email=b@example.invalid", "-c", "commit.gpgsign=false"]
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
    subprocess.run(git + ["init", "-q"], check=True, env=env)
    subprocess.run(git + ["add", "-A"], check=True, env=env)
    subprocess.run(git + ["commit", "-qm", "sample"], check=True, env=env, capture_output=True)
    for n in range(0, 100, 7):
        with open(os.path.join(path, "src", "module_0", "part_0", f"file_{n}.py"), "w") as f:
            f.write("x = 2\ny = 3\n")
    os.makedirs(os.path.join(path, "scratch"))
    with open(os.path.join(path, "scratch", "new.txt"), "w") as f:
        f.write("new\n")
    return path


def tree_fresh(path, home):
    null = os.open(os.devnull, os.O_WRONLY)
    t = tree.Tree(path, home, fd_in=0, fd_out=null)
    rows, cols, _ = getattr(t, "fit", lambda r, c: (r, c, None))(ROWS, COLS)
    t.rows, t.cols, t.height = rows, cols, rows - 1
    return t


def tree_first_frame(path, home):
    start = time.perf_counter()
    t = tree_fresh(path, home)
    t.draw()
    return (time.perf_counter() - start) * 1000


def tree_git(path):
    t = tree_fresh(path, "/nonexistent")
    start = time.perf_counter()
    tree.load_git(t.root, t.names_for_ignore(), True)
    return (time.perf_counter() - start) * 1000


def biggest(t):
    """The row of the top folder with the most entries."""
    folders = [n for n in t.rows_list if n.is_dir]
    return max(folders, key=lambda n: len(os.listdir(t.path_of(n.rel))))


def tree_expand(path, home):
    """The time to open the biggest folder at the top, and to draw the frame."""
    t = tree_fresh(path, home)
    t.draw()
    node = biggest(t)
    start = time.perf_counter()
    t.start_git = lambda: None  # Only the folder: git runs in the background.
    t.expand(node)
    t.draw()
    return (time.perf_counter() - start) * 1000


def tree_refresh(path, home):
    """The time of a refresh after a change in an open folder: read the
    folders that changed, make the rows, and draw. git runs in the background."""
    t = tree_fresh(path, home)
    t.start_git = lambda: None
    t.expand(biggest(t))
    t.git_result = tree.load_git(t.root, t.names_for_ignore(), False)
    t.apply_git()
    t.draw()
    t.probe()
    probes = []
    for _ in range(50):  # The idle probe runs again and again: the best of 50 warm runs.
        probe_start = time.perf_counter()
        t.probe()
        probes.append((time.perf_counter() - probe_start) * 1000)
    probe = min(probes)
    marker = os.path.join(t.path_of(biggest(t).rel), "bench-new-file")
    with open(marker, "w") as f:
        f.write("x")
    try:
        start = time.perf_counter()
        t.refresh()
        t.draw()
        took = (time.perf_counter() - start) * 1000
    finally:
        os.remove(marker)
    return took, probe


def tree_follow(path, home):
    """The tree follows the viewer (reveal.py): the idle check with nothing new
    (one stat), and the time to follow a file in the deepest folder (open the
    folders down to it, read them, and make the rows, with the frame). Returns
    (idle_ms, reveal_ms, announce_ms), the last one for the viewer that writes
    the path."""
    os.environ.update(HERDR_SOCKET_PATH="/bench/herdr.sock", HERDR_TAB_ID="bench:t1")
    try:
        t = tree_fresh(path, home)
        t.start_git = lambda: None
        t.draw()
        t.follow()  # The first check only records the time.
        idle = []
        for _ in range(200):
            start = time.perf_counter()
            t.follow()
            idle.append((time.perf_counter() - start) * 1000)
        target, depth = "", -1
        for here, folders, names in os.walk(path):
            folders[:] = [f for f in folders if not f.startswith(".")]
            level = here[len(path):].count(os.sep)
            if names and level > depth:
                target, depth = os.path.join(here, sorted(names)[0]), level
        start = time.perf_counter()
        t.reveal_path(target)
        t.draw()
        revealed = (time.perf_counter() - start) * 1000
        times = []
        for _ in range(50):
            start = time.perf_counter()
            reveal.announce(home, target)
            times.append((time.perf_counter() - start) * 1000)
        return min(idle), revealed, statistics.mean(times)
    finally:
        os.environ.pop("HERDR_SOCKET_PATH", None)
        os.environ.pop("HERDR_TAB_ID", None)


def tree_key(path, home):
    """The time of one key in the tree (move down, and draw), as the mean of
    200 keys, and the worst one."""
    t = tree_fresh(path, home)
    t.start_git = lambda: None
    t.draw()
    times = []
    for n in range(200):
        start = time.perf_counter()
        t.handle("j" if n % 20 < 10 else "k")
        t.draw()
        times.append((time.perf_counter() - start) * 1000)
    return statistics.mean(times), max(times)


def tree_click(path, home):
    """The time of one click on a closed folder, and on the same folder
    again (it closes), each with its frame. In the tree, a click opens the
    folder at once, as Enter does."""
    t = tree_fresh(path, home)
    t.start_git = lambda: None
    t.draw()
    node = biggest(t)
    row = t.rows_list.index(node) + 1
    start = time.perf_counter()
    t.mouse(("click", row, 1))
    t.draw()
    opened = (time.perf_counter() - start) * 1000
    start = time.perf_counter()
    t.mouse(("click", row, 1))
    t.draw()
    return opened, (time.perf_counter() - start) * 1000


def tree_search_start():
    """The time to load what the key / of the tree needs, in a new process: it
    is loaded when the key is pressed, never before the first frame."""
    code = ("import sys,time;sys.path.insert(0,sys.argv[1]);t=time.perf_counter();"
            "from hopen import treepane\ntry:\n from hopen import quickopen\nexcept ImportError:\n pass\n"
            "print((time.perf_counter()-t)*1000)")
    out = subprocess.run([sys.executable, "-B", "-c", code, os.path.join(ROOT, "lib")], capture_output=True, text=True)
    return float(out.stdout.strip() or 0)


def theme_start(home):
    """The time to choose the look and build the colors of a screen, as a start
    does: the theme of Herdr, the palette, and the colors of the syntax, the
    tree, and the icons. Then the time of one check for a new look, while idle."""
    config = os.path.join(home, ".config", "herdr", "config.toml")
    os.makedirs(os.path.dirname(config), exist_ok=True)
    with open(config, "w") as f:
        f.write('[theme]\nname = "nord"\n')
    themes._built.clear()
    start = time.perf_counter()
    look = mode.look(home)
    mode.syntax_colors(look), mode.tree_colors(look), mode.icon_colors(look)
    took = (time.perf_counter() - start) * 1000
    watch = mode.Watch(home, look)
    start = time.perf_counter()
    for _ in range(100):
        watch.poll(lambda text: None, 0.0)
    return took, (time.perf_counter() - start) * 10


def big_file(folder, lines=100000):
    """A Python file of LINES lines, for the scan of the symbols."""
    return sample_file(folder, lines)


def symbol_scan(path, home):
    """The time to find the symbols and the folds of a file of 100,000 lines."""
    v = fresh(path, home)
    start = time.perf_counter()
    result = symbols.scan(v.lines, v.lang)
    return (time.perf_counter() - start) * 1000, len(result.symbols), len(result.folds)


def symbol_list(path, home):
    """The picker for the symbols of a file of 100,000 lines (about 8,000
    symbols): the list, one letter of the filter, and one frame of the picker."""
    v = fresh(path, home)
    v.scan_result = (v.lines, symbols.scan(v.lines, v.lang))
    v.apply_scan()
    entries = v.symbol_entries()[:5000]
    start = time.perf_counter()
    picker = outline.Picker(entries, 0, True)
    made = (time.perf_counter() - start) * 1000
    start = time.perf_counter()
    picker.key("f")
    typed = (time.perf_counter() - start) * 1000
    codes = v.style_codes()
    start = time.perf_counter()
    picker.draw(COLS, ROWS, 1, codes)
    return made, typed, (time.perf_counter() - start) * 1000, len(entries)


def fold_frames(path, home):
    """(first frame, mean scroll frame, worst scroll frame, za, zM) of the
    viewer with the folds of a file of 100,000 lines closed, in ms."""
    v = fresh(path, home)
    v.scan_result = (v.lines, symbols.scan(v.lines, v.lang))
    v.apply_scan()
    v.scan_due = False
    start = time.perf_counter()
    v.handle("z")
    v.handle("M")
    close_all = (time.perf_counter() - start) * 1000
    v.top = 0
    start = time.perf_counter()
    v.draw()
    first = (time.perf_counter() - start) * 1000
    times = []
    for _ in range(0, 3000, 3):
        start = time.perf_counter()
        v.scroll(3)
        v.draw()
        times.append((time.perf_counter() - start) * 1000)
    v.handle("z")
    v.handle("R")
    v.choose(2000)
    start = time.perf_counter()
    v.handle("z")
    v.handle("a")
    toggle = (time.perf_counter() - start) * 1000
    return first, statistics.mean(times), max(times), toggle, close_all


def scroll_during_scan(path, big, home):
    """The scroll frame of the viewer while the scan of a file of 100,000
    lines runs in its thread, as the viewer runs it: (mean, worst) in ms."""
    import threading
    v = fresh(path, home)
    v.draw()
    lines = viewer.read_lines(big)[0]
    thread = threading.Thread(target=lambda: symbols.scan(lines, "python", step=lambda: time.sleep(0.0003)), daemon=True)
    thread.start()
    times = []
    for top in range(0, v.bottom(), 3):
        start = time.perf_counter()
        v.top = top
        v.draw()
        times.append((time.perf_counter() - start) * 1000)
    done = not thread.is_alive()
    thread.join()
    return statistics.mean(times), max(times), done


def outline_frames(path, home):
    """(first frame, mean scroll frame) with the outline pane open."""
    v = fresh(path, home)
    v.scan_result = (v.lines, symbols.scan(v.lines, v.lang))
    v.apply_scan()
    v.outline_on = True
    v.cols = 160
    v.side = v.pane_width()
    v.text_width = v.cols - v.number_width - 2 - (v.side + 1)
    start = time.perf_counter()
    v.draw()
    first = (time.perf_counter() - start) * 1000
    times = []
    for top in range(0, 3000, 3):
        v.top = top
        start = time.perf_counter()
        v.draw()
        times.append((time.perf_counter() - start) * 1000)
    return first, statistics.mean(times)


def style_frames(path, home, style, paint, rows=50, cols=200):
    """The time of the first frame, of a full-screen frame (ROWS x COLS, with
    cold rows, the background painted or not), and of the frames of a scroll
    by 3 lines, in the syntax style STYLE, for the theme tokyo-night."""
    mode.STYLE, mode.PAINT = style, paint
    getattr(mode, "apply_ui", lambda look: None)("tokyo-night")  # The frame of the lazygit style follows the style.
    start = time.perf_counter()
    v = fresh(path, home, "tokyo-night", rows, cols)
    v.draw()
    first = (time.perf_counter() - start) * 1000
    v.top = 200
    v.rows_cache, v.spans_cache = {}, {}
    start = time.perf_counter()
    v.draw()
    full = (time.perf_counter() - start) * 1000
    times = []
    for top in range(200, 200 + 300, 3):
        start = time.perf_counter()
        v.top = top
        v.draw()
        times.append((time.perf_counter() - start) * 1000)
    return first, full, statistics.mean(times), max(times)


def style_section(path, home):
    """The first frame, a full-screen frame, and a scroll frame of each syntax
    style, with the background of the terminal and with the painted one."""
    for label, style, paint in (("herdspace", "herdspace", False), ("herdspace_painted", "herdspace", True),
                                ("neovim", "neovim", True), ("neovim_terminal", "neovim", False),
                                ("lazygit", "lazygit", False)):
        first, full, mean, worst = min((style_frames(path, home, style, paint) for _ in range(5)), key=lambda r: r[1])
        print(f"RESULT style_{label}_ms first_frame={first:.2f} full_screen_frame={full:.2f} "
              f"scroll_frame mean={mean:.3f} max={worst:.3f} (50 rows of 200 columns)")
    mode.STYLE, mode.PAINT = "herdspace", False
    mode.apply_ui("tokyo-night")


def blame_repo(work, lines=5000, commits=1000):
    """A repository with one file of LINES lines and COMMITS commits, made by
    git fast-import: the commit n changes 5 lines (so each line has one of the
    COMMITS commits, or the first one). Returns the path of the file."""
    import subprocess
    repo = os.path.join(work, "blame-repo")
    os.makedirs(repo)
    subprocess.run(["git", "init", "-q", repo], check=True)
    text = [f"line {n} of the file" for n in range(lines)]
    out = []
    for c in range(commits):
        if c:
            for n in range(5):
                text[(c * 5 + n) % lines] = f"line {(c * 5 + n) % lines} changed in commit {c}"
        data = ("\n".join(text) + "\n").encode()
        message = f"Change {c}: a short subject".encode()
        out.append(b"commit refs/heads/main\ncommitter Jane Doe <jane@example.com> %d +0000\ndata %d\n%s\n"
                   % (1600000000 + c * 3600, len(message), message))
        out.append(b"M 100644 inline big.py\ndata %d\n%s\n" % (len(data), data))
    subprocess.run(["git", "-C", repo, "fast-import", "--quiet"], input=b"".join(out), check=True)
    subprocess.run(["git", "-C", repo, "checkout", "-q", "-f", "main"], check=True)
    return os.path.join(repo, "big.py")


def blame_section(work, home):
    """The blame of a file of 5,000 lines and 1,000 commits: git blame, the
    parser, the first frame with the blame on (git has not answered), a frame
    with the words after the chosen line, and the frames of a scroll with the
    blame on and off."""
    from hopen import blame
    path = blame_repo(work)
    start = time.perf_counter()
    found, why = blame.run(path)
    git_ms = (time.perf_counter() - start) * 1000
    import subprocess
    out = subprocess.run(["git", "-C", os.path.dirname(path), "blame", "--porcelain", "--", "big.py"], capture_output=True,
                         text=True).stdout
    parse_ms = min(_timed(lambda: blame.parse(out)) for _ in range(5))
    print(f"RESULT blame_git_ms={git_ms:.1f} blame_parse_ms={parse_ms:.2f} commits={len(found.commits)} lines={len(found.lines)} "
          "(git blame --porcelain in the background, and the parser)")
    results = {}
    for on in (False, True):
        times, firsts = [], []
        for _ in range(5):
            start = time.perf_counter()
            v = fresh(path, home)
            v.blame_on = on
            v.draw()
            firsts.append((time.perf_counter() - start) * 1000)
            if on:
                v.blame = found
            v.choose(2500)
            v.top = 2490
            v.draw()
            round_times = []
            for top in range(2490, 2490 + 300, 3):
                v.choose(top + 10)
                start = time.perf_counter()
                v.top = top
                v.draw()
                round_times.append((time.perf_counter() - start) * 1000)
            times.append(statistics.mean(round_times))
        results[on] = (min(firsts), min(times))
    print(f"RESULT blame_first_frame_ms off={results[False][0]:.2f} on={results[True][0]:.2f} "
          f"blame_scroll_frame_ms off={results[False][1]:.3f} on={results[True][1]:.3f} (the chosen line moves with each frame)")


def _timed(fn):
    start = time.perf_counter()
    fn()
    return (time.perf_counter() - start) * 1000


def symbols_section(work, home, path):
    """The numbers of the symbols, the folds, and the outline, on a file of
    100,000 lines. They run last, so that the garbage of the big file does not
    change the other numbers."""
    import gc
    big = big_file(work, 100000)
    gc.collect()
    took, count, blocks = min(symbol_scan(big, home) for _ in range(3))
    print(f"RESULT symbol_scan_100k_ms={took:.1f} symbols={count} folds={blocks} (in a thread, after the first frame)")
    made, typed, drawn, shown = min(symbol_list(big, home) for _ in range(3))
    print(f"RESULT symbol_list_ms={made:.2f} filter_key_ms={typed:.2f} picker_frame_ms={drawn:.2f} ({shown} symbols)")
    first, mean, worst, toggle, close_all = min(fold_frames(big, home) for _ in range(3))
    print(f"RESULT fold_first_frame_ms={first:.2f} fold_scroll_frame_ms mean={mean:.3f} max={worst:.3f} "
          f"fold_toggle_ms={toggle:.2f} fold_close_all_ms={close_all:.2f} (100,000 lines, all folds closed)")
    mean, worst, done = min(scroll_during_scan(path, big, home) for _ in range(3))
    print(f"RESULT scroll_frame_during_scan_ms mean={mean:.3f} max={worst:.3f} (a 10,000 line file scrolls while the scan of 100,000 lines runs)")
    first, mean = min(outline_frames(big, home) for _ in range(3))
    print(f"RESULT outline_first_frame_ms={first:.2f} outline_scroll_frame_ms mean={mean:.3f}")


def best(fn, *args, runs=5):
    return min(fn(*args) for _ in range(runs))


def main():
    work = tempfile.mkdtemp()
    only_viewer = os.environ.get("BENCH_ONLY") == "viewer"
    try:
        home = os.path.join(work, "home")
        os.makedirs(home)
        path = sys.argv[1] if len(sys.argv) > 1 else sample_file(work)
        print(f"RESULT file={path} lines={len(viewer.read_lines(path)[0])}")
        print(f"RESULT first_screen_ms={best(first_screen, path, home):.2f}")
        mean, worst = scroll_frame(path, home)
        print(f"RESULT scroll_frame_ms mean={mean:.3f} max={worst:.3f}")
        print(f"RESULT jump_to_end_ms={best(jump_end, path, home):.2f}")
        if hasattr(mode, "STYLE"):
            style_section(path, home)
        if hasattr(mode, "look"):
            took, poll = min(theme_start(home) for _ in range(5))
            print(f"RESULT theme_start_ms={took:.3f} (the look and the colors of a screen)")
            print(f"RESULT theme_idle_check_ms={poll:.4f} (each idle second, with the Herdr and the hopen files)")
        os.environ["XDG_STATE_HOME"] = os.path.join(work, "state")
        print(f"RESULT preview_switch_ms={best(preview_switch, path, home):.2f} (the next file in the preview viewer, to its first frame)")
        print(f"RESULT preview_send_ms={best(preview_send, home):.3f} (the tree sends one file to the viewer)")
        for label, (first, nxt, frame, typed) in search_big(work, home).items():
            print(f"RESULT search_100k_{label}_ms first={first:.2f} typed={typed:.2f} next={nxt:.2f} frame={frame:.2f} (/ with the count and the first match, n, and a frame with marks)")
        print(f"RESULT viewer_idle_poll_ms={best(viewer_idle_poll, path, home):.4f} (each {viewer.CHECK} s while idle)")
        print(f"RESULT viewer_reload_ms={best(viewer_reload, path, home):.2f} (a changed file of 10,000 lines, to the redraw)")
        if shutil.which("git"):
            many = changed_repo(work)
            print(f"RESULT changed_first_screen_ms={best(changed_first_screen, many, home):.2f} "
                  "(10,000 lines with 2,000 changed and 500 removed lines: git has not answered yet)")
            git_ms, apply_ms, frame, mean, worst = min((changed_file(many, home) for _ in range(5)), key=lambda r: r[2])
            print(f"RESULT changed_git_ms={git_ms:.1f} (git diff, in the background) changed_apply_marks_ms={apply_ms:.2f} "
                  f"changed_frame_ms={frame:.3f} changed_scroll_frame_ms mean={mean:.3f} max={worst:.3f}")
        if only_viewer:
            if symbols is not None:
                symbols_section(work, home, path)
            if shutil.which("git") and hasattr(viewer.Viewer, "start_blame"):
                blame_section(work, home)
            return
        md = sample_markdown(work)
        print(f"RESULT markdown={len(open(md, encoding='utf-8').read().splitlines())} source lines")
        print(f"RESULT reader_first_frame_ms={best(reader_first_frame, md, home):.2f} (read, render, and draw a large Markdown file with images and tables)")
        rmean, rmax = reader_scroll_frame(md, home)
        print(f"RESULT reader_scroll_frame_ms mean={rmean:.3f} max={rmax:.3f}")
        if hasattr(reader.Reader, "source_line"):
            print(f"RESULT switch_to_source_ms={best(switch_to_source, md, home):.2f} (m in the reader: the first frame of the source)")
            print(f"RESULT switch_to_rendered_ms={best(switch_to_rendered, md, home):.2f} (m in the viewer: the first frame of the reader)")
            rsel = reader_selection_frame(md, home)
            print(f"RESULT reader_select_drag_frame_ms mean={rsel[0]:.3f} max={rsel[1]:.3f} (a drag event and its frame in the reader)")
        drag = select_drag(path, home)
        print(f"RESULT select_drag_frame_ms mean={drag[0]:.3f} max={drag[1]:.3f} release_copy_ms={drag[2]:.3f} "
              "(one drag event and its frame, in a file of 10,000 lines)")
        print(f"RESULT copy_1000_lines_ms={best(copy_lines, path, home):.2f} (select and copy 1,000 lines, with the escape)")
        hopen = os.path.join(ROOT, "bin", "hopen")
        process_start(path, home, [hopen, "--view", path])  # The first start writes the bytecode cache.
        print(f"RESULT process_start_ms={best(process_start, path, home, [hopen, '--view', path]):.1f}")
        bare = [sys.executable, "-I", "-c", "print('\\033[?2026l')"]
        print(f"RESULT python_start_ms={best(process_start, path, home, bare):.1f}")
        where = sample_folder(work)
        print(f"RESULT folder={len(folder.read_folder(where))} entries")
        print(f"RESULT folder_first_frame_ms={best(folder_first_frame, where, home):.2f}")
        mean, worst = folder_move_frame(where, home)
        print(f"RESULT folder_move_frame_ms mean={mean:.3f} max={worst:.3f}")
        print(f"RESULT folder_git_ms={best(folder_git, where):.1f} (in the background, after the first frame)")
        process_start(where, home, [hopen, "--view", where])
        print(f"RESULT folder_process_start_ms={best(process_start, where, home, [hopen, '--view', where]):.1f}")
        process_start(where, home, [hopen, "--open", where], b"\x03")
        print(f"RESULT open_process_start_ms={best(process_start, where, home, [hopen, '--open', where], b'\x03'):.1f} (5,000 entries)")
        print(f"RESULT open_first_frame_ms={best(open_first_frame, where, home):.2f} (5,000 entries)")
        print(f"RESULT open_full_read_ms={best(open_full_read, where, home):.2f} (5,000 entries, in the background after the first frame)")
        mean, worst = open_key_frame(where, home)
        print(f"RESULT open_filter_key_ms mean={mean:.3f} max={worst:.3f} (5,000 entries)")
        big = os.path.join(work, "big")
        os.makedirs(big)
        for n in range(50000):
            open(os.path.join(big, f"file_{n}.txt"), "w").close()
        print(f"RESULT open_first_frame_ms={best(open_first_frame, big, home):.2f} (50,000 entries)")
        print(f"RESULT open_full_read_ms={best(open_full_read, big, home):.2f} (50,000 entries, in the background after the first frame)")
        process_start(big, home, [hopen, "--open", big], b"\x03")
        print(f"RESULT open_process_start_ms={best(process_start, big, home, [hopen, '--open', big], b'\x03'):.1f} (50,000 entries)")
        mean, worst = open_key_frame(big, home)
        print(f"RESULT open_filter_key_ms mean={mean:.3f} max={worst:.3f} (50,000 entries)")
        repo = os.environ.get("BENCH_REPO") or sample_repo(work)
        count = sum(len(names) for _, _, names in os.walk(repo) if ".git" not in _)
        print(f"RESULT tree_repo files={count}")
        print(f"RESULT tree_first_frame_ms={best(tree_first_frame, repo, home):.2f}")
        print(f"RESULT tree_expand_biggest_folder_ms={best(tree_expand, repo, home):.2f}")
        if reveal is not None:
            idle, revealed, announced = min((tree_follow(repo, home) for _ in range(3)), key=lambda r: r[1])
            print(f"RESULT tree_follow_idle_ms={idle:.4f} (each 0.5 s while idle: one stat)")
            print(f"RESULT tree_follow_reveal_ms={revealed:.2f} (open the folders down to the file, make the rows, and draw)")
            print(f"RESULT viewer_announce_ms={announced:.3f} (the viewer writes its path, after its first frame)")
        mean, worst = min((tree_key(repo, home) for _ in range(3)), key=lambda r: r[0])
        print(f"RESULT tree_key_ms mean={mean:.3f} max={worst:.3f} (a key and its frame)")
        for style in ("lazygit",):
            mode.STYLE = style
            mode.apply_ui("dark")
            first = best(tree_first_frame, repo, home)
            mean, worst = min((tree_key(repo, home) for _ in range(3)), key=lambda r: r[0])
            print(f"RESULT tree_{style}_first_frame_ms={first:.2f} tree_{style}_key_ms mean={mean:.3f} max={worst:.3f}")
            mode.STYLE = "herdspace"
            mode.apply_ui("dark")
        opened, closed = min((tree_click(repo, home) for _ in range(3)), key=lambda r: r[0])
        print(f"RESULT tree_click_open_ms={opened:.2f} tree_click_close_ms={closed:.2f} (the biggest folder, with the frame)")
        print(f"RESULT tree_search_load_ms={min(tree_search_start() for _ in range(5)):.1f} (the key /, once, after the first frame)")
        refresh = min((tree_refresh(repo, home) for _ in range(5)), key=lambda r: r[0])
        print(f"RESULT tree_refresh_ms={refresh[0]:.2f}")
        print(f"RESULT tree_idle_probe_ms={refresh[1]:.3f} (each {tree.CHECK} s while idle)")
        print(f"RESULT tree_git_ms={best(tree_git, repo, runs=3):.1f} (in the background, after the first frame)")
        process_start(repo, home, [hopen, "--tree-here", repo])
        print(f"RESULT tree_process_start_ms={best(process_start, repo, home, [hopen, '--tree-here', repo]):.1f}")
        if symbols is not None:
            symbols_section(work, home, path)
    finally:
        shutil.rmtree(work, True)


if __name__ == "__main__":
    main()
