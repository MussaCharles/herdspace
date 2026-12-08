#!/usr/bin/env python3
"""Run a command in a pseudo terminal, print its output, and exit with its status.

With PTY_RAW=file, it also writes the raw output, with the escape codes, to the file.

The keys go out at half of the time limit. With PTY_SEND_ON=text, they go out
instead when the text shows in the output, so that a slow machine gets the
whole limit to reach its question. If the text never shows, no key goes out."""
import fcntl, os, pty, re, select, signal, struct, sys, termios, time

limit, keys, command = float(sys.argv[1]), sys.argv[2], sys.argv[3:]
pid, fd = pty.fork()
if pid == 0:
    os.execvp(command[0], command)
fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 45, 180, 0, 0))
os.kill(pid, signal.SIGWINCH)
send_on = os.environ.get("PTY_SEND_ON", "").encode()
start, output, sent, seen = time.time(), b"", False, None
while time.time() - start < limit:
    ready, _, _ = select.select([fd], [], [], 0.2)
    if ready:
        try:
            data = os.read(fd, 65536)
        except OSError:
            break
        if not data:
            break
        output += data
    if send_on and seen is None and send_on in output:
        seen = time.time()
    # A short wait after the text, so that the program reads its answer.
    if keys and not sent and (seen is not None and time.time() - seen > 0.5 if send_on else time.time() - start > limit / 2):
        os.write(fd, keys.encode().decode("unicode_escape").encode())
        sent = True
def drain():
    """Read the output that waits in the terminal. On macOS, a program cannot
    finish its exit while its last output waits to be read."""
    global output
    while select.select([fd], [], [], 0)[0]:
        try:
            data = os.read(fd, 65536)
        except OSError:
            return
        if not data:
            return
        output += data


status = 124
for _ in range(20):
    drain()
    done, code = os.waitpid(pid, os.WNOHANG)
    if done:
        status = os.waitstatus_to_exitcode(code)
        break
    time.sleep(0.1)
else:
    os.kill(pid, signal.SIGKILL)
    drain()
    os.close(fd)
    os.waitpid(pid, 0)
if os.environ.get("PTY_RAW"):
    open(os.environ["PTY_RAW"], "wb").write(output)
text = re.sub(rb"\x1b\[[0-9;?<>=]*[a-zA-Z]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)|\x1b[()=>][A-Z0-9]?", b"", output)
sys.stdout.write(text.decode("utf-8", "ignore").replace("\r", ""))
sys.exit(status)
