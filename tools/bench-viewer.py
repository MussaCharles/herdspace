#!/usr/bin/env python3
"""Measure the code viewer (hopen --view): the first screen, a scroll frame,
a jump to the end, and the start of the process in a pseudo terminal. Then
the same for the folder list (hopen --view FOLDER) of a folder of 5,000
entries, with git.

Usage: tools/bench-viewer.py [FILE]   With no FILE, a file of 10,000 lines of
Python from the modules of hopen. It prints one RESULT line for each number.
It uses its own temporary home, so it never reads or changes yours.
"""
import os
import pty
import select
import shutil
import statistics
import struct
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
from hopen import folder, viewer  # noqa: E402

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


def fresh(path, home):
    null = os.open(os.devnull, os.O_WRONLY)
    v = viewer.Viewer(path, home, fd_in=0, fd_out=null)
    v.rows, v.cols, v.height = ROWS, COLS, ROWS - 1
    v.text_width = COLS - v.number_width - 2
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


def process_start(path, home, command):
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
    os.write(fd, b"q")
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
    v.rows, v.cols, v.height = ROWS, COLS, ROWS - 1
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


def best(fn, *args, runs=5):
    return min(fn(*args) for _ in range(runs))


def main():
    work = tempfile.mkdtemp()
    try:
        home = os.path.join(work, "home")
        os.makedirs(home)
        path = sys.argv[1] if len(sys.argv) > 1 else sample_file(work)
        print(f"RESULT file={path} lines={len(viewer.read_lines(path)[0])}")
        print(f"RESULT first_screen_ms={best(first_screen, path, home):.2f}")
        mean, worst = scroll_frame(path, home)
        print(f"RESULT scroll_frame_ms mean={mean:.3f} max={worst:.3f}")
        print(f"RESULT jump_to_end_ms={best(jump_end, path, home):.2f}")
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
    finally:
        shutil.rmtree(work, True)


if __name__ == "__main__":
    main()
