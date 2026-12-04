"""The live GPU view of the palette closes on q, Esc, and Ctrl+C. It runs in a
pseudo terminal with a stub nvidia-smi, under each bash that the machine has."""
import os
import pty
import select
import shutil
import signal
import tempfile
import time
import unittest

import helpers  # noqa: F401  (puts lib/ on sys.path)
from hopen import system

BASHES = [path for path in ("/bin/bash", shutil.which("bash")) if path and os.path.exists(path)]


def run_view(bash, key):
    """Start the view, send KEY after the first frame, and return (the
    output, the seconds until the view ended, or None if it did not end)."""
    stub = tempfile.mkdtemp()
    with open(os.path.join(stub, "nvidia-smi"), "w") as f:
        f.write("#!/bin/sh\necho GPU-STUB-LINE\n")
    os.chmod(os.path.join(stub, "nvidia-smi"), 0o755)
    pid, fd = pty.fork()
    if pid == 0:
        os.environ["PATH"] = stub + os.pathsep + os.environ.get("PATH", "")
        os.execv(bash, [bash, "-c", system.GPU_VIEW])
    out, sent, start, ended = b"", None, time.time(), None
    try:
        while time.time() - start < 5:
            ready = select.select([fd], [], [], 0.1)[0]
            if ready:
                try:
                    chunk = os.read(fd, 4096)
                except OSError:
                    chunk = b""
                if not chunk:
                    # The view ended: its terminal closed.
                    os.waitpid(pid, 0)
                    ended = time.time() - sent if sent else None
                    pid = 0
                    break
                out += chunk
            if sent is None and b"GPU-STUB-LINE" in out:
                time.sleep(0.2)
                os.write(fd, key)
                sent = time.time()
            done, _ = os.waitpid(pid, os.WNOHANG)
            if done:
                ended = time.time() - sent if sent else None
                pid = 0
                break
    finally:
        if pid:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        os.close(fd)
    return out.decode(errors="replace"), ended


@unittest.skipUnless(BASHES, "no bash")
class GpuViewTest(unittest.TestCase):
    def test_keys_close_the_view(self):
        for bash in BASHES:
            for name, key in (("q", b"q"), ("Esc", b"\x1b"), ("Ctrl+C", b"\x03")):
                with self.subTest(bash=bash, key=name):
                    out, ended = run_view(bash, key)
                    self.assertIn("q, Esc, or Ctrl+C closes", out)
                    self.assertIsNotNone(ended, f"{name} did not close the view")
                    self.assertLess(ended, 2.5)

    def test_another_key_keeps_it_open(self):
        out, ended = run_view(BASHES[0], b"x")
        self.assertIsNone(ended)

    def test_the_command_for_a_pane(self):
        self.assertTrue(system.gpu_view_command().startswith("bash -c '"))


if __name__ == "__main__":
    unittest.main()
