"""The System group of the command palette. Each action shows a view of the
machine and only reads: the disks, the memory, the CPU, the logged-in users,
the uptime, and the GPU. It can also open btop, when btop is installed."""
from .. import panes, system
from . import then_wait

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
    if system.has("btop"):
        ctx.add("system-btop", GROUP, "Open btop, a live view of the machine", "btop")


def gpu_watch(ctx, action):
    panes.run_at(ctx.place, "down", "GPU", ctx.dir, system.gpu_watch_command())


def btop(ctx, action):
    panes.run_at(ctx.place, "tab", "btop", ctx.dir, "btop")


ACTIONS = {
    "system-disk": lambda ctx, action: then_wait(system.disk),
    "system-memory": lambda ctx, action: then_wait(system.memory),
    "system-cpu": lambda ctx, action: then_wait(system.cpu),
    "system-users": lambda ctx, action: then_wait(system.users),
    "system-uptime": lambda ctx, action: then_wait(system.uptime),
    "system-gpu": lambda ctx, action: then_wait(system.gpu),
    "system-btop": btop,
    "system-gpu-watch": gpu_watch,
    "system-folders": lambda ctx, action: then_wait(system.largest_folders, ctx.dir),
    "system-files": lambda ctx, action: then_wait(system.largest_files, ctx.dir),
    "system-ip": lambda ctx, action: then_wait(system.addresses),
    "system-logins": lambda ctx, action: then_wait(system.logins),
    "system-version": lambda ctx, action: then_wait(system.version),
    "system-failed": lambda ctx, action: then_wait(system.failed_services),
    "system-errors": lambda ctx, action: then_wait(system.log_errors),
}
