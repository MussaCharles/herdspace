"""The Docker group of the command palette. Each action only reads: the
services of the Compose project of the folder, the containers, the logs, the
networks, the disk use, the images, and the volumes."""
import shlex
import shutil
import sys

from .. import docker, ui
from . import run_tool, then_wait

GROUP = "Docker"


def items(ctx):
    if not docker.available():
        return
    if docker.compose_file(ctx.dir):
        ctx.add("docker-compose", GROUP, "Show the services of this folder", "docker compose ps")
    ctx.add("docker-ps", GROUP, "Show the containers", "docker ps --all")
    ctx.add("docker-logs", GROUP, "Follow the logs of a container", "docker logs --follow")
    ctx.add("docker-networks", GROUP, "Show the networks and their containers", "docker network ls")
    ctx.add("docker-disk", GROUP, "Show the disk use of Docker", "docker system df")
    ctx.add("docker-images", GROUP, "Show the images", "docker image ls")
    ctx.add("docker-volumes", GROUP, "Show the volumes", "docker volume ls")
    ctx.add("docker-clean-cache", GROUP, "Clean the build cache (asks first)", "docker builder prune")
    ctx.add("docker-clean-cache-all", GROUP, "Clean all of the build cache (asks first; next builds are slower)",
            "docker builder prune --all")
    ctx.add("docker-clean-images", GROUP, "Remove the untagged images (asks first)", "docker image prune")
    if shutil.which("lazydocker"):
        ctx.add("docker-lazydocker", GROUP, "Open lazydocker, a terminal UI for Docker", "lazydocker")


def view(title, args, folder=None):
    return lambda ctx, action: then_wait(lambda: docker.show(title, args, folder and ctx.dir))


def logs(ctx, action):
    found, problem = docker.containers(ctx.dir)
    if found is None:
        return then_wait(lambda: print(problem))
    if not found:
        return then_wait(lambda: print("  No container."))
    try:
        pick = ui.choose("Container", "\n".join(f"{name}\t{name}  ({state})" for name, state in found))
    except ui.NoItem as error:
        print(f"  [err]  {error}", file=sys.stderr)
        raise SystemExit(1)
    if not pick:
        raise SystemExit(0)
    command = "docker logs --tail %d --follow --timestamps %s" % (docker.LOG_LINES, shlex.quote(pick))
    return run_tool(ctx, f"logs {pick}", command)


def lazydocker(ctx, action):
    return run_tool(ctx, "lazydocker", "lazydocker")


ACTIONS = {
    "docker-compose": view("Services of this folder", docker.COMPOSE_PS, folder=True),
    "docker-ps": view("Containers", docker.PS),
    "docker-logs": logs,
    "docker-networks": lambda ctx, action: then_wait(docker.networks_table),
    "docker-disk": view("Disk use of Docker", docker.DISK),
    "docker-images": view("Images", docker.IMAGES),
    "docker-volumes": view("Volumes", docker.VOLUMES),
    "docker-lazydocker": lazydocker,
    "docker-clean-cache": lambda ctx, action: then_wait(docker.cleanup, "cache"),
    "docker-clean-images": lambda ctx, action: then_wait(docker.cleanup, "images"),
    "docker-clean-cache-all": lambda ctx, action: then_wait(docker.cleanup, "cache-all"),
}
