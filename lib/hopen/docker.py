"""Clean views of Docker for the command palette: the services of a Compose
project, the containers, the logs, the networks, the disk use, the images, and
the volumes. Each view only reads. Nothing here stops or deletes."""
import os
import shutil
import subprocess

from . import core, ui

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
        return NO_DAEMON
    return "  " + (errors.strip() or "docker failed.")


def show(title, args, cwd=None, out=print):
    """Print TITLE, then the output of docker ARGS, or a clear message."""
    status, text, errors = docker(args, cwd)
    out(f"  {title}\n")
    if status != 0:
        out(explain(errors))
        return status
    body = text.rstrip("\n")
    lines = body.split("\n")
    if len(lines) <= 1:
        out("  None.")
        return 0
    out("\n".join("  " + line for line in lines))
    return 0


def networks_table(out=print):
    """Each network with its driver and the containers in it."""
    status, text, errors = docker(["network", "ls", "--format", "{{.Name}}\t{{.Driver}}"])
    out("  Networks and their containers\n")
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
    out(f"  {'NETWORK':<{width}}  {'DRIVER':<{driver_width}}  CONTAINERS")
    for name, driver, members in rows:
        out(f"  {name:<{width}}  {driver:<{driver_width}}  {members}")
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


def logs_args(name):
    return ["logs", "--tail", str(LOG_LINES), "--timestamps", name]
