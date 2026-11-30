#!/usr/bin/env python3
"""Press the swap keys of the panes in a real Herdr client, and print the order
of the panes after each key.

The script starts a client of the Herdr session SESSION in a pseudo terminal,
splits its tab into three panes side by side, and sends each key in KEYS: the
prefix (Alt+Space, the bytes ESC and a space), then Shift+H or Shift+L. A key
that starts with "k" uses the kitty keyboard protocol, as Ghostty sends it.
Each output line is the order of the panes from left to right, with a "*"
before the focused pane, such as "p3 *p1 p2". The script stops the session at
the end. Run it only with a throwaway HOME, as verify-server.sh does.

Usage: tests/swap_keys.py SESSION KEY...
"""
import fcntl
import json
import os
import pty
import select
import struct
import subprocess
import sys
import termios
import time

KEYS = {
    "H": "\x1b H",
    "L": "\x1b L",
    "kH": "\x1b[32;3u\x1b[104;2u",
    "kL": "\x1b[32;3u\x1b[108;2u",
}


def main(session, keys):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HERDR")}
    env.update(HERDR_SESSION=session, TERM="xterm-256color", SHELL="/bin/sh")
    pid, fd = pty.fork()
    if pid == 0:
        # Set the size before Herdr starts: Herdr stops on a terminal of size 0.
        fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", 45, 180, 0, 0))
        os.execvpe("herdr", ["herdr", "--session", session], env)

    def wait(seconds):
        end = time.time() + seconds
        while time.time() < end:
            if select.select([fd], [], [], 0.05)[0]:
                try:
                    os.read(fd, 65536)
                except OSError:
                    return

    def herdr(*args):
        return subprocess.run(["herdr", *args], env=env, capture_output=True, text=True).stdout

    def panes():
        try:
            listed = json.loads(herdr("pane", "list"))["result"]["panes"]
        except (ValueError, KeyError):
            return ""
        return " ".join(("*" if p["focused"] else "") + p["pane_id"].split(":")[-1] for p in listed)

    for _ in range(60):
        wait(0.25)
        if panes():
            break
    for _ in range(2):
        herdr("pane", "split", "--direction", "right")
        wait(0.5)
    print(panes(), flush=True)
    for key in keys:
        os.write(fd, KEYS[key].encode())
        wait(0.8)
        print(panes(), flush=True)
    herdr("session", "stop", session)
    wait(1)
    herdr("session", "delete", session)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
