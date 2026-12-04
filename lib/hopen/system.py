"""Clean views of the machine for the command palette: the disks, the memory,
the CPU load and the top processes, the logged-in users, the uptime, and the
GPU. Each view picks the command of the system (Linux or macOS), and each view
only reads."""
import os
import re
import shlex
import shutil
import subprocess
import sys
import time

from . import core, paint, ui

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


def disk_look(text):
    """The header bold, the use in green, yellow (80%), or red (90%), and the
    mount point in cyan."""
    lines = text.rstrip("\n").split("\n")
    if not lines or not paint.on():
        return text

    def row(line):
        found = re.match(r"^(.*?\s)(\d+)%(\s+)(\S.*)$", line)
        if not found:
            return line
        lead, use, gap, mount = found.groups()
        return lead + paint.level(use + "%", int(use), 80, 90) + gap + paint.name(mount)

    return "\n".join([paint.head(lines[0])] + [row(line) for line in lines[1:]])


def disk(out=print):
    status, text = cmd(disk_args())
    out(f"  {paint.title('Disks')}\n")
    if is_mac():
        text = mac_disk_rows(text)
    out(indent(disk_look(text)))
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
        ("Free (pressure)", paint.free_level(f"{free_pct[1]}%", int(free_pct[1])) if free_pct else "-"),
    ]
    return label_rows(rows)


def label_rows(rows):
    """Rows of a label and a value, with the labels dim and in one column."""
    width = max(len(name) for name, _ in rows)
    return "\n".join(f"{paint.dim(f'{name:<{width}}')}  {value}" for name, value in rows)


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
        ("Available", paint.free_level(f"{human(available)}  ({available * 100 // total}%)", available * 100 // total)),
    ]
    return label_rows(rows)


def memory(out=print):
    out(f"  {paint.title('Memory')}\n")
    if is_mac():
        text = mac_memory(cmd(["vm_stat"])[1], cmd(["sysctl", "-n", "hw.memsize"])[1],
                          cmd(["sysctl", "-n", "vm.swapusage"])[1], cmd(["memory_pressure", "-Q"])[1])
        status = 0
    else:
        text, status = linux_memory(read_meminfo()), 0
    out(indent(text))
    out(f"\n  {paint.title('Top processes by memory')}\n")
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
            pid, cpu_use, mem_use, program = parts[0], parts[1], parts[2], os.path.basename(parts[3])
            line = (f"{paint.dim(f'{pid:>6}')} {paint.level(f'{cpu_use:>5}', paint.number(cpu_use), 50, 90, calm=True)} "
                    f"{paint.level(f'{mem_use:>5}', paint.number(mem_use), 20, 50, calm=True)} {paint.name(program)}")
        rows.append(line)
    if rows:
        rows[0] = paint.head(f"{'PID':>6} {'%CPU':>5} {'%MEM':>5} COMMAND")
    return "\n".join(rows)


def load():
    """The load of the last 1, 5, and 15 minutes, and the number of CPUs."""
    one, five, fifteen = os.getloadavg()
    cpus = os.cpu_count() or 1
    shown = " ".join(paint.level(f"{value:.2f}", value / cpus, 0.7, 1.0) for value in (one, five, fifteen))
    return f"{paint.dim('Load')}  {shown}  {paint.dim('(1, 5, 15 minutes)')} on {cpus} CPUs"


def cpu(out=print):
    out(f"  {paint.title('CPU')}\n")
    out("  " + load())
    out(f"\n  {paint.title('Top processes by CPU')}\n")
    out(indent(top_processes("cpu")))
    return 0


# Users and uptime

def users(out=print):
    status, text = cmd(["who"])
    out(f"  {paint.title('Logged-in users')}\n")
    out(indent(first_word(text, paint.name)) if text.strip() else paint.none())
    return status


def first_word(text, look):
    """TEXT with the first word of each line colored by LOOK."""
    return "\n".join(re.sub(r"^(\S+)", lambda m: look(m.group(1)), line) for line in text.rstrip("\n").split("\n"))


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
    out(f"  {paint.title('Uptime')}\n")
    start = boot_time()
    if start is None:
        out("  " + paint.dim("Unknown."))
        return 1
    now = time.time() if now is None else now
    out(f"  Up for {paint.strong(duration(now - start))}.")
    out(f"  Started on {paint.dim(time.strftime('%Y-%m-%d %H:%M', time.localtime(start)))}.")
    out("  " + load())
    return 0


# GPU

def gpu(out=print):
    status, text = cmd(["nvidia-smi"])
    out(f"  {paint.title('GPU')}\n")
    out(indent(text))
    return status


# Folders and files

TOP_SIZES = 20


def quiet(args):
    """Run ARGS with no error output, and return (status, output). du and
    find print an error for each folder that they cannot read."""
    with ui.Spinner("Counting"):
        done = core.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="replace")
    return done.returncode, done.stdout or ""


def size_look(text, size):
    """A size of 1G or more in orange, of 100M or more in yellow."""
    if size >= 1024 ** 3:
        return paint.color(text, paint.ORANGE)
    return paint.warn(text) if size >= 100 * 1024 ** 2 else text


def size_rows(pairs, folder):
    """The rows of a size table: the size, then the path inside FOLDER."""
    rows = []
    for size, path in pairs:
        name = os.path.relpath(path, folder)
        shown = paint.dim("(all of it)") if name == "." else paint.path(name)
        rows.append(f"{size_look(f'{human(size):>8}', size)}  {shown}")
    return "\n".join(rows)


def largest_folders(folder, out=print):
    """The folders of FOLDER, from big to small, on the same disk."""
    out(f"  {paint.title(f'The largest folders of {folder}')}\n")
    _, text = quiet(["du", "-k", "-x", "-d", "1", folder])
    pairs = []
    for line in text.split("\n"):
        size, _, path = line.partition("\t")
        if size.isdigit() and path:
            pairs.append((int(size) * 1024, path))
    pairs.sort(reverse=True)
    out(indent(size_rows(pairs[:TOP_SIZES + 1], folder)) if pairs else paint.none())
    return 0


def walk_sizes(folder):
    """The (size, path) of each file under FOLDER, on the same disk, with no
    symbolic links."""
    try:
        device = os.stat(folder).st_dev
    except OSError:
        return []
    found = []
    for top, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(top, d))
                   and _same_device(os.path.join(top, d), device)]
        for name in files:
            path = os.path.join(top, name)
            try:
                info = os.lstat(path)
            except OSError:
                continue
            if not os.path.islink(path):
                found.append((info.st_size, path))
    return found


def _same_device(path, device):
    try:
        return os.lstat(path).st_dev == device
    except OSError:
        return False


def largest_files(folder, out=print):
    """The largest files under FOLDER."""
    import heapq
    out(f"  {paint.title(f'The largest files under {folder}')}\n")
    with ui.Spinner("Counting"):
        top = heapq.nlargest(TOP_SIZES, walk_sizes(folder))
    out(indent(size_rows(top, folder)) if top else paint.none())
    return 0


# Network, logins, version, and the logs of systemd

def mac_addresses(ifconfig):
    """The IPv4 and IPv6 addresses of each interface in the output of macOS
    ifconfig, with no loopback and no link-local address."""
    rows, name = [], ""
    for line in ifconfig.split("\n"):
        if line and not line[0].isspace():
            name = line.split(":")[0]
            continue
        words = line.split()
        if len(words) >= 2 and words[0] in ("inet", "inet6") and name != "lo0" and not words[1].startswith("fe80"):
            rows.append(f"{paint.name(f'{name:<10}')} {words[1]}")
    return "\n".join(rows)


def link_look(text):
    """The output of ip -brief address: the interface in cyan, and its state in
    green (UP), red (DOWN), or dim."""
    def row(line):
        found = re.match(r"^(\S+)(\s+)(\S+)(.*)$", line)
        if not found:
            return line
        name, gap, state, rest = found.groups()
        shown = paint.good(state) if state == "UP" else paint.bad(state) if state == "DOWN" else paint.dim(state)
        return paint.name(name) + gap + shown + rest
    return "\n".join(row(line) for line in text.rstrip("\n").split("\n"))


def addresses(out=print):
    out(f"  {paint.title('IP addresses')}\n")
    if is_mac():
        text = mac_addresses(cmd(["ifconfig"])[1])
    else:
        _, text = cmd(["ip", "-brief", "address"])
        text = link_look(text)
    out(indent(text) if text.strip() else paint.none())
    return 0


def logins(out=print):
    out(f"  {paint.title('The recent logins')}\n")
    _, text = cmd(["last", "-n", "10"])
    text = "\n".join(line for line in text.split("\n") if line.strip() and not line.startswith("wtmp begins"))
    if text and paint.on():
        text = first_word(text, paint.name)
        text = text.replace("still logged in", paint.good("still logged in"))
        text = re.sub(r"\b(crash|down)\b", lambda m: paint.bad(m.group(1)), text)
    out(indent(text) if text else paint.none())
    return 0


def os_name():
    if is_mac():
        _, name = cmd(["sw_vers", "-productName"])
        _, version = cmd(["sw_vers", "-productVersion"])
        return f"{name.strip()} {version.strip()}"
    try:
        with open("/etc/os-release") as handle:
            for line in handle:
                if line.startswith("PRETTY_NAME="):
                    return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return "Linux"


def version(out=print):
    out(f"  {paint.title('The system')}\n")
    _, kernel = cmd(["uname", "-srm"])
    out("  " + label_rows([("System", os_name()), ("Kernel", kernel.strip()), ("Host", os.uname().nodename)]).replace("\n", "\n  "))
    return 0


def failed_services(out=print):
    out(f"  {paint.title('The failed services')}\n")
    _, text = cmd(["systemctl", "--failed", "--no-pager", "--plain", "--no-legend"])
    out(indent(first_word(text, paint.bad)) if text.strip() else paint.none(clear=True))
    return 0


def journal_look(text):
    """journalctl lines: the time and the host dim, the unit in cyan, and the
    message in red."""
    def row(line):
        found = re.match(r"^(\S+ +\S+ \S+ \S+ )([^:\s]+:)(.*)$", line)
        if not found:
            return line
        stamp, unit, message = found.groups()
        return paint.dim(stamp) + paint.name(unit) + paint.bad(message)
    return "\n".join(row(line) for line in text.rstrip("\n").split("\n"))


def log_errors(out=print):
    out(f"  {paint.title('The errors of the system log since the last start (the last 50)')}\n")
    _, text = cmd(["journalctl", "-p", "err", "-b", "-n", "50", "--no-pager", "-q"])
    out(indent(journal_look(text)) if text.strip() else paint.none(clear=True))
    return 0


def whole_disk():
    """The folder for the disk view: / on Linux. On macOS / is the sealed
    system volume, and the files are on the Data volume."""
    return "/System/Volumes/Data" if is_mac() else "/"


# ncdu 2.5 added -t, the option for more threads. herdspace add puts a newer
# ncdu in ~/.local/bin when the one on the PATH is older (as in lib/herdspace/tools.sh).
NCDU_FLOOR = (2, 5)


def ncdu_version():
    """The version of the ncdu on the PATH, such as (1, 18), or () if unknown."""
    try:
        done = core.run(["ncdu", "-v"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="replace")
    except OSError:
        return ()
    found = re.search(r"(\d+(?:\.\d+)+)", done.stdout or "")
    return tuple(int(part) for part in found.group(1).split(".")) if found else ()


def ncdu_old():
    """True if the ncdu on the PATH is older than NCDU_FLOOR."""
    version = ncdu_version()
    return bool(version) and version < NCDU_FLOOR


def ncdu_command(folder, read_only=True, version=None):
    """ncdu on FOLDER, on one disk. ncdu 2.5 and newer get more threads to
    count. READ_ONLY turns off the delete key."""
    import shlex
    version = ncdu_version() if version is None else version
    words = ["ncdu", "-x"]
    if version >= NCDU_FLOOR:
        words.append(f"-t{min(os.cpu_count() or 1, 8)}")
    if read_only:
        words.append("-r")
    if not is_mac():
        words.append("--exclude-kernfs")
    return " ".join(words + [shlex.quote(folder)])


# The live GPU view: nvidia-smi each second, under a line that names the
# keys. q, Esc, or Ctrl+C stops it. "watch" stops only on Ctrl+C, and in a
# popup that looked stuck. bash 3.2 reads a key with a timeout of 1 second.
GPU_VIEW = r"""while :; do
  printf '\033[H\033[2J  The GPU, each second. q, Esc, or Ctrl+C closes.\n\n'
  nvidia-smi
  if IFS= read -rsn1 -t 1 key; then
    case "$key" in q|Q|$'\e') break ;; esac
  fi
done"""


def gpu_view_command():
    """The command of the live GPU view, for bash -c or a shell of a pane."""
    return "bash -c " + shlex.quote(GPU_VIEW)


def gpu_watch_command():
    """The command that shows the GPU each second."""
    return "watch -n 1 nvidia-smi" if has("watch") else "nvidia-smi -l 1"
