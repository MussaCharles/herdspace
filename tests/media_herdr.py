#!/usr/bin/env python3
"""Helpers of tests/capture-media.sh that talk to the Herdr session my-projects
on the server container.

  tests/media_herdr.py focus NAME   Focus the workspace named NAME.
  tests/media_herdr.py clear-idle   Press Ctrl+L in every pane that shows only
                                    its shell, so that the screens start clean.

A workspace that hopen made has an icon and a space before its name, so a
name is compared after icons.strip_label, as hopen does. The first version of
these helpers compared the whole label, found no workspace, and failed with an
IndexError, so the four template screenshots were the same picture. It is a
file and not a here-document, because "docker exec" with no -i gives the
program no standard input, so a "python3 - <<EOF" runs nothing, and says
nothing.
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
from hopen import icons  # noqa: E402

ENV = dict(os.environ, HERDR_SESSION="my-projects")


def herdr(*args):
    """The JSON that a herdr command prints, as a dict."""
    out = subprocess.run(["herdr", *args], env=ENV, capture_output=True, text=True).stdout
    return json.loads(out)


def focus(name):
    """Focus the workspace NAME. Exit with a message that lists the names when there is none."""
    found = {icons.strip_label(w["label"]): w["workspace_id"] for w in herdr("workspace", "list")["result"]["workspaces"]}
    if name not in found:
        sys.exit(f"focus: no workspace named {name!r}. The workspaces: {sorted(found)}")
    subprocess.run(["herdr", "workspace", "focus", found[name]], env=ENV, capture_output=True, check=True)


def clear_idle():
    """Press Ctrl+L in each pane whose foreground process is its shell."""
    for pane in herdr("pane", "list")["result"]["panes"]:
        info = herdr("pane", "process-info", "--pane", pane["pane_id"])["result"]["process_info"]
        if info.get("shell_pid") and info.get("foreground_process_group_id") == info.get("shell_pid"):
            subprocess.run(["herdr", "pane", "send-keys", pane["pane_id"], "ctrl+l"], env=ENV, capture_output=True)
            time.sleep(0.3)


if __name__ == "__main__":
    if sys.argv[1:2] == ["focus"] and len(sys.argv) == 3:
        focus(sys.argv[2])
    elif sys.argv[1:] == ["clear-idle"]:
        clear_idle()
    else:
        sys.exit(__doc__)
