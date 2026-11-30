"""Clean views of the machine for the command palette: the disks, the memory,
the CPU load and the top processes, the logged-in users, the uptime, and the
GPU. Each view picks the command of the system (Linux or macOS), and each view
only reads."""
import os
import re
import shutil
import subprocess
import sys
import time

from . import core, ui

TOP = 10

# File systems that are not disks: Linux memory and image mounts.
LINUX_NOT_DISKS = ["tmpfs", "devtmpfs", "squashfs", "overlay", "efivarfs"]


def is_mac():
    return sys.platform == "darwin"


def has(program):
    return bool(shutil.which(program))


def cmd(args):
    """Run ARGS, and return (status, output)."""
    with ui.Spinner("Working"):
        done = core.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    return done.returncode, done.stdout or ""


def indent(text):
    return "\n".join("  " + line for line in text.rstrip("\n").split("\n"))


def human(size):
    """SIZE in bytes as 1.5G, 512M, and so on."""
    for unit in "BKMGT":
        if size < 1024 or unit == "T":
            return f"{size:.0f}{unit}" if unit in "BK" else f"{size:.1f}{unit}"
        size /= 1024
    return f"{size:.1f}T"


# Disk

def disk_args():
    if is_mac():
        return ["df", "-h", "-l", "-I"]
    return ["df", "-h", *[f"-x{kind}" for kind in LINUX_NOT_DISKS]]


def mac_disk_rows(text):
    """The rows of macOS df that a person cares about: drop the system volumes
    of APFS (except Data) and the simulator images."""
    keep = []
    for line in text.rstrip("\n").split("\n"):
        mount = line.split()[-1] if line.split() else ""
        if mount.startswith("/System/Volumes/") and mount != "/System/Volumes/Data":
            continue
        if mount.startswith("/Library/Developer/CoreSimulator") or line.startswith(("devfs", "map ")):
            continue
        keep.append(line)
    return "\n".join(keep)


def disk(out=print):
    status, text = cmd(disk_args())
    out("  Disks\n")
    if is_mac():
        text = mac_disk_rows(text)
    out(indent(text))
    return status


# Memory

def mac_memory(vm_stat, memsize, swap, pressure):
    """A summary of macOS memory from the output of vm_stat, sysctl hw.memsize,
    sysctl vm.swapusage, and memory_pressure -Q."""
    page = int((re.search(r"page size of (\d+) bytes", vm_stat) or [0, 16384])[1])

    def pages(name):
        found = re.search(rf"^{name}:\s+(\d+)", vm_stat, re.M)
        return int(found[1]) * page if found else 0

    total = int(memsize.strip() or 0)
    wired = pages("Pages wired down")
    compressed = pages("Pages occupied by compressor")
    app = pages("Anonymous pages") - pages("Pages purgeable")
    cached = pages("File-backed pages") + pages("Pages purgeable")
    used = app + wired + compressed
    free_pct = re.search(r"free percentage:\s*(\d+)%", pressure)
    swap_used = re.search(r"used = ([\d.]+)M", swap)
    rows = [
        ("Total", human(total)),
        ("Used", f"{human(used)}  (apps {human(app)}, wired {human(wired)}, compressed {human(compressed)})"),
        ("Cached files", human(cached)),
        ("Swap used", human(float(swap_used[1]) * 1024 * 1024) if swap_used else "-"),
        ("Free (pressure)", f"{free_pct[1]}%" if free_pct else "-"),
    ]
    width = max(len(name) for name, _ in rows)
    return "\n".join(f"{name:<{width}}  {value}" for name, value in rows)


def read_meminfo():
    try:
        with open("/proc/meminfo") as handle:
            return handle.read()
    except OSError:
        return ""


def linux_memory(meminfo):
    """A summary of Linux memory from /proc/meminfo, in the form of the macOS one."""
    values = {}
    for line in meminfo.split("\n"):
        name, _, rest = line.partition(":")
        if rest.split():
            values[name] = int(rest.split()[0]) * 1024
    if "MemTotal" not in values:
        return "Unknown."
    total, available = values["MemTotal"], values.get("MemAvailable", 0)
    cached = values.get("Cached", 0) + values.get("Buffers", 0)
    swap = values.get("SwapTotal", 0) - values.get("SwapFree", 0)
    rows = [
        ("Total", human(total)),
        ("Used", human(total - available)),
        ("Cached files", human(cached)),
        ("Swap used", human(swap)),
        ("Available", f"{human(available)}  ({available * 100 // total}%)"),
    ]
    width = max(len(name) for name, _ in rows)
    return "\n".join(f"{name:<{width}}  {value}" for name, value in rows)


def memory(out=print):
    out("  Memory\n")
    if is_mac():
        text = mac_memory(cmd(["vm_stat"])[1], cmd(["sysctl", "-n", "hw.memsize"])[1],
                          cmd(["sysctl", "-n", "vm.swapusage"])[1], cmd(["memory_pressure", "-Q"])[1])
        status = 0
    else:
        text, status = linux_memory(read_meminfo()), 0
    out(indent(text))
    out("\n  Top processes by memory\n")
    out(indent(top_processes("mem")))
    return status


# CPU

def top_args(by):
    column = "%cpu" if by == "cpu" else "%mem"
    if is_mac():
        return ["ps", "-Ao", "pid,%cpu,%mem,comm", "-r" if by == "cpu" else "-m"]
    return ["ps", "-eo", "pid,%cpu,%mem,comm", f"--sort=-{column}"]


def top_processes(by):
    """The header and the TOP processes, by "cpu" or "mem". Only the name of the
    program, not its whole path."""
    status, text = cmd(top_args(by))
    if status == 127:
        return "ps is not installed."
    lines = text.rstrip("\n").split("\n")
    rows = [lines[0]] if lines else []
    for line in lines[1:TOP + 1]:
        parts = line.split(None, 3)
        if len(parts) == 4:
            parts[3] = os.path.basename(parts[3])
            line = f"{parts[0]:>6} {parts[1]:>5} {parts[2]:>5} {parts[3]}"
        rows.append(line)
    if rows:
        rows[0] = f"{'PID':>6} {'%CPU':>5} {'%MEM':>5} COMMAND"
    return "\n".join(rows)


def load():
    """The load of the last 1, 5, and 15 minutes, and the number of CPUs."""
    one, five, fifteen = os.getloadavg()
    return f"Load  {one:.2f} {five:.2f} {fifteen:.2f}  (1, 5, 15 minutes) on {os.cpu_count()} CPUs"


def cpu(out=print):
    out("  CPU\n")
    out("  " + load())
    out("\n  Top processes by CPU\n")
    out(indent(top_processes("cpu")))
    return 0


# Users and uptime

def users(out=print):
    status, text = cmd(["who"])
    out("  Logged-in users\n")
    out(indent(text) if text.strip() else "  None.")
    return status


def boot_time():
    """The start time of the machine, in seconds since the epoch, or None."""
    if is_mac():
        found = re.search(r"sec = (\d+)", cmd(["sysctl", "-n", "kern.boottime"])[1])
        return int(found[1]) if found else None
    try:
        with open("/proc/uptime") as handle:
            return time.time() - float(handle.read().split()[0])
    except OSError:
        return None


def duration(seconds):
    days, rest = divmod(int(seconds), 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    parts = ([f"{days} day{'s' * (days != 1)}"] if days else []) + [f"{hours} h", f"{minutes} min"]
    return ", ".join(parts)


def uptime(out=print, now=None):
    out("  Uptime\n")
    start = boot_time()
    if start is None:
        out("  Unknown.")
        return 1
    now = time.time() if now is None else now
    out(f"  Up for {duration(now - start)}.")
    out(f"  Started on {time.strftime('%Y-%m-%d %H:%M', time.localtime(start))}.")
    out("  " + load())
    return 0


# GPU

def gpu(out=print):
    status, text = cmd(["nvidia-smi"])
    out("  GPU\n")
    out(indent(text))
    return status
