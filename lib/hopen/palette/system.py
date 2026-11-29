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
    if system.has("btop"):
        ctx.add("system-btop", GROUP, "Open btop, a live view of the machine", "btop")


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
}
