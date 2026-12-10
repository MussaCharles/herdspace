"""Shared helpers of the unit tests: the path of the package, and a runner."""
import os
import pathlib
import subprocess
import sys

LIB = pathlib.Path(__file__).resolve().parents[2] / "lib"
MAIN = LIB / "hopen" / "__main__.py"
if str(LIB) not in sys.path:
    sys.path.append(str(LIB))


def run(*args, env=None):
    """Run the package as bin/hopen does, and return the finished process."""
    return subprocess.run([sys.executable, "-I", "-B", str(MAIN), *args],
                          capture_output=True, text=True, env=env)


ROOT = pathlib.Path(__file__).resolve().parents[2]
BIN = ROOT / "bin" / "hopen"


def launcher_env(home, **extra):
    """Return the environment for bin/hopen: a temporary home, and no Herdr.

    In a Herdr pane, hopen acts on that session. A test must not open panes in
    the session of the person who runs it, so the HERDR_* variables stay out.
    """
    env = {k: v for k, v in os.environ.items() if not k.startswith("HERDR_")}
    env["HOME"] = str(home)
    env.update(extra)
    return env


def launch(*args, home, cwd=None, env=None):
    """Run bin/hopen with no terminal on its input, and return the process."""
    return subprocess.run([str(BIN), *args], capture_output=True, text=True, stdin=subprocess.DEVNULL,
                          cwd=cwd, env=env if env is not None else launcher_env(home))


def _close_wake_pipes():
    """Close the wake pipe of each screen that a test made and did not close.

    A screen opens a pipe (two descriptors) that its loop closes at the end. A
    test that never runs the loop would keep them, and after about 500 screens
    the descriptors pass 1023, where select() fails. A finalizer closes what
    is still open when the screen is collected.
    """
    import weakref
    from hopen import pager
    start, stop = pager.Pager.__init__, pager.Pager.close

    def closer(fds):
        for fd in fds:
            try:
                os.close(fd)
            except OSError:
                pass
        fds.clear()

    def init(self, *args, **kwargs):
        start(self, *args, **kwargs)
        self._left_open = [self.wake_r, self.wake_w]
        weakref.finalize(self, closer, self._left_open)

    def close(self):
        stop(self)
        self._left_open.clear()

    pager.Pager.__init__, pager.Pager.close = init, close


_close_wake_pipes()
