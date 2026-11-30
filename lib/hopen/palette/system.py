"""The System group of the command palette. Each action shows a view of the
machine and only reads: the disks, the memory, the CPU, the logged-in users,
the uptime, and the GPU. It can also open btop, when btop is installed."""
from .. import system
from . import run_tool, then_wait

GROUP = "System"


def items(ctx):
    mac = system.is_mac()
    ctx.add("system-disk", GROUP, "Show the disk space", "df -h")
    ctx.add("system-memory", GROUP, "Show the memory use", "vm_stat" if mac else "/proc/meminfo")
    ctx.add("system-cpu", GROUP, "Show the CPU load and the top processes", "ps")
    if system.has("who"):
        ctx.add("system-users", GROUP, "Show the logged-in users", "who")
    ctx.add("system-uptime", GROUP, "Show the uptime and the last start", "uptime")
    if system.has("nvidia-smi"):
        ctx.add("system-gpu", GROUP, "Show the GPU use", "nvidia-smi")
        ctx.add("system-gpu-watch", GROUP, "Watch the GPU live, in a new pane", system.gpu_watch_command())
    ctx.add("system-folders", GROUP, "Show the largest folders here", "du -d 1 | sort")
    ctx.add("system-files", GROUP, "Show the largest files here", "find -size")
    ctx.add("system-ip", GROUP, "Show the IP addresses", "ifconfig" if mac else "ip -brief address")
    if system.has("last"):
        ctx.add("system-logins", GROUP, "Show the recent logins", "last")
    ctx.add("system-version", GROUP, "Show the system and kernel version", "sw_vers" if mac else "/etc/os-release")
    if not mac and system.has("systemctl"):
        ctx.add("system-failed", GROUP, "Show the failed services", "systemctl --failed")
    if not mac and system.has("journalctl"):
        ctx.add("system-errors", GROUP, "Show the recent errors of the system log", "journalctl -p err -b")
    if system.has("ncdu"):
        ctx.add("system-ncdu-here", GROUP, "Explore the disk use here, with ncdu (read-only)", "ncdu -x -r .")
        ctx.add("system-ncdu-home", GROUP, "Explore the disk use of your home folder, with ncdu (read-only)", "ncdu -x -r ~")
        ctx.add("system-ncdu-disk", GROUP, "Explore the disk use of the whole disk, with ncdu (read-only)",
                f"ncdu -x -r {system.whole_disk()}")
        ctx.add("system-ncdu-free", GROUP, "Free space here with ncdu: d deletes, after a question", "ncdu -x .")
    if system.has("btop"):
        ctx.add("system-btop", GROUP, "Open btop, a live view of the machine", "btop")


def gpu_watch(ctx, action):
    return run_tool(ctx, "GPU", system.gpu_watch_command(), "down")


def btop(ctx, action):
    return run_tool(ctx, "btop", "btop")


ACTIONS = {
    "system-disk": lambda ctx, action: then_wait(system.disk),
    "system-memory": lambda ctx, action: then_wait(system.memory),
    "system-cpu": lambda ctx, action: then_wait(system.cpu),
    "system-users": lambda ctx, action: then_wait(system.users),
    "system-uptime": lambda ctx, action: then_wait(system.uptime),
    "system-gpu": lambda ctx, action: then_wait(system.gpu),
    "system-btop": btop,
    "system-ncdu-here": lambda ctx, action: run_tool(ctx, "ncdu", system.ncdu_command(ctx.dir)),
    "system-ncdu-home": lambda ctx, action: run_tool(ctx, "ncdu", system.ncdu_command(ctx.home)),
    "system-ncdu-disk": lambda ctx, action: run_tool(ctx, "ncdu", system.ncdu_command(system.whole_disk())),
    "system-ncdu-free": lambda ctx, action: run_tool(ctx, "ncdu", system.ncdu_command(ctx.dir, read_only=False)),
    "system-gpu-watch": gpu_watch,
    "system-folders": lambda ctx, action: then_wait(system.largest_folders, ctx.dir),
    "system-files": lambda ctx, action: then_wait(system.largest_files, ctx.dir),
    "system-ip": lambda ctx, action: then_wait(system.addresses),
    "system-logins": lambda ctx, action: then_wait(system.logins),
    "system-version": lambda ctx, action: then_wait(system.version),
    "system-failed": lambda ctx, action: then_wait(system.failed_services),
    "system-errors": lambda ctx, action: then_wait(system.log_errors),
}
