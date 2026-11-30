"""Clean views of Docker for the command palette: the services of a Compose
project, the containers, the logs, the networks, the disk use, the images, and
the volumes. Each view only reads. Nothing here stops or deletes."""
import os
import shutil
import subprocess

from . import core, paint, ui

COMPOSE_FILES = ("compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml")
LOG_LINES = 200

# The views: id, then the text of the palette, then the docker arguments.
PS = ["ps", "--all", "--format", "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"]
COMPOSE_PS = ["compose", "ps", "--all", "--format", "table {{.Service}}\t{{.Name}}\t{{.Status}}\t{{.Ports}}"]
DISK = ["system", "df"]
IMAGES = ["image", "ls", "--format", "table {{.Repository}}:{{.Tag}}\t{{.Size}}\t{{.CreatedSince}}"]
VOLUMES = ["volume", "ls", "--format", "table {{.Name}}\t{{.Driver}}"]

NO_DAEMON = ("  Docker does not answer. Start Docker (on a Mac, Docker Desktop or OrbStack;"
             " on Linux, sudo systemctl start docker), and try again.")


def status_look(text):
    """The color of the state of a container: green when it runs, yellow when
    it restarts, pauses, or starts, red when it is unhealthy or exited with an
    error, and dim when it stopped with no error or was only created."""
    low = text.lower()
    if "unhealthy" in low or low.startswith("dead") or (low.startswith("exited") and not low.startswith("exited (0)")):
        return paint.bad(text)
    if low.startswith(("restarting", "paused")) or "health: starting" in low:
        return paint.warn(text)
    if low.startswith("up") or low.startswith("running"):
        return paint.good(text)
    return paint.dim(text)


def image_look(text):
    """An image with no name, such as <none>:<none>, is dim."""
    return paint.dim(text) if text.startswith("<none>") else paint.name(text)


def reclaim_look(text):
    """Space that a cleanup can free is yellow, and none is dim."""
    return paint.dim(text) if text.startswith("0B") or text.endswith("(0%)") else paint.warn(text)


# The colors of each column of the docker tables.
LOOKS = {
    tuple(PS): {"NAMES": paint.name, "IMAGE": paint.dim, "STATUS": status_look},
    tuple(COMPOSE_PS): {"SERVICE": paint.name, "NAME": paint.dim, "STATUS": status_look},
    tuple(DISK): {"TYPE": paint.name, "RECLAIMABLE": reclaim_look},
    tuple(IMAGES): {"REPOSITORY:TAG": image_look, "CREATED": paint.dim},
    tuple(VOLUMES): {"VOLUME NAME": paint.name, "DRIVER": paint.dim},
}


def available():
    """True when the docker command is installed. The palette does not ask the
    daemon, so that it opens fast."""
    return bool(shutil.which("docker"))


def compose_file(folder):
    """The Compose file of FOLDER, or None."""
    for name in COMPOSE_FILES:
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            return path
    return None


def docker(args, cwd=None):
    """Run docker with ARGS, and return (status, output, errors)."""
    with ui.Spinner("Asking Docker"):
        done = core.run(["docker", *args], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                        errors="replace")
    return done.returncode, done.stdout or "", done.stderr or ""


def explain(errors):
    """The message for a failed docker command."""
    if "daemon" in errors.lower() or "connect" in errors.lower():
        return paint.warn(NO_DAEMON)
    return "  " + paint.bad(errors.strip() or "docker failed.")


def show(title, args, cwd=None, out=print):
    """Print TITLE, then the output of docker ARGS, or a clear message."""
    status, text, errors = docker(args, cwd)
    out(f"  {paint.title(title)}\n")
    if status != 0:
        out(explain(errors))
        return status
    body = text.rstrip("\n")
    lines = body.split("\n")
    if len(lines) <= 1:
        out(paint.none())
        return 0
    lines = paint.table(lines, LOOKS.get(tuple(args), {}))
    out("\n".join("  " + line for line in lines))
    return 0


def networks_table(out=print):
    """Each network with its driver and the containers in it."""
    status, text, errors = docker(["network", "ls", "--format", "{{.Name}}\t{{.Driver}}"])
    out(f"  {paint.title('Networks and their containers')}\n")
    if status != 0:
        out(explain(errors))
        return status
    rows = []
    for line in text.strip().split("\n"):
        if not line:
            continue
        name, driver = (line.split("\t") + [""])[:2]
        _, members, _ = docker(["network", "inspect", name, "--format", "{{range .Containers}}{{.Name}} {{end}}"])
        rows.append((name, driver, ", ".join(sorted(members.split())) or "-"))
    width = max([len("NETWORK")] + [len(r[0]) for r in rows])
    driver_width = max([len("DRIVER")] + [len(r[1]) for r in rows])
    out("  " + paint.head(f"{'NETWORK':<{width}}  {'DRIVER':<{driver_width}}  CONTAINERS"))
    for name, driver, members in rows:
        shown = paint.dim(members) if members == "-" else members
        out(f"  {paint.name(f'{name:<{width}}')}  {paint.dim(f'{driver:<{driver_width}}')}  {shown}")
    return 0


def containers(folder):
    """The (name, status) of each container: of the Compose project of FOLDER
    if it has one, or else of every container."""
    if compose_file(folder):
        args, cwd = ["compose", "ps", "--all", "--format", "{{.Name}}\t{{.Status}}"], folder
    else:
        args, cwd = ["ps", "--all", "--format", "{{.Names}}\t{{.Status}}"], None
    status, text, errors = docker(args, cwd)
    if status != 0:
        return None, explain(errors)
    found = [tuple((line.split("\t") + [""])[:2]) for line in text.strip().split("\n") if line]
    return found, ""


# The cleanups. Each one removes only what no container uses, and never a
# volume or a container. "docker system prune" is not here: it also removes
# stopped containers, which can hold data.
CLEANUPS = {
    "cache": ("the build cache", ["builder", "prune", "--force"]),
    "cache-all": ("all of the build cache that no build uses now (the next builds take longer)",
                  ["builder", "prune", "--all", "--force"]),
    "images": ("the untagged images (no running or stopped container uses them)", ["image", "prune", "--force"]),
}


def cleanup(kind, out=print, confirm=None):
    """Show the disk use, ask, remove what KIND names, and show the disk use
    again. With no yes, remove nothing."""
    what, args = CLEANUPS[kind]
    status = show("Disk use of Docker", DISK, out=out)
    if status != 0:
        return status
    if not (confirm or ui.confirm)(f"Remove {what}?"):
        out("  " + paint.dim("Nothing removed."))
        return 0
    status, text, errors = docker(args)
    if status != 0:
        out(explain(errors))
        return status
    freed = [line for line in text.split("\n") if line.startswith("Total reclaimed space")]
    out("\n  " + paint.good(freed[-1] if freed else "Done."))
    out("")
    return show("Disk use of Docker now", DISK, out=out)


def logs_args(name):
    return ["logs", "--tail", str(LOG_LINES), "--timestamps", name]
