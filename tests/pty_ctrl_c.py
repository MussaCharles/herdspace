#!/usr/bin/env python3
"""Run a command in a pseudo terminal, as a person at a terminal would, and
press Ctrl-C at one point. Print the output, and a last line:

  RESULT exit=CODE seconds=S   the command ended S seconds after the key
  RESULT exit=CODE early       the command ended before the point came
  RESULT hang                  the command still ran LIMIT seconds after the key

Usage: pty_ctrl_c.py LIMIT POINT COMMAND...
POINT is one of:
  prompt      press Ctrl-C at the first [Y/n] question
  file:PATH   answer Enter at each [Y/n] question, and press Ctrl-C when PATH exists
  none        answer Enter at each [Y/n] question, and press no Ctrl-C
"""
import os, pty, re, select, signal, sys, time

limit, point, command = float(sys.argv[1]), sys.argv[2], sys.argv[3:]
pid, fd = pty.fork()
if pid == 0:
    # A terminal delivers Ctrl-C as SIGINT. The caller can ignore SIGINT, and
    # a program inherits that, so set it back as a login shell would.
    for sig in (signal.SIGINT, signal.SIGQUIT, signal.SIGTSTP):
        signal.signal(sig, signal.SIG_DFL)
    os.execvp(command[0], command)

output, answered, pressed, status, start, end_at = b"", 0, None, None, time.time(), None


def read_some(wait):
    global output
    if select.select([fd], [], [], wait)[0]:
        try:
            data = os.read(fd, 65536)
        except OSError:
            return False
        if not data:
            return False
        output += data
    return True


def ended():
    global status, end_at
    done, code = os.waitpid(pid, os.WNOHANG)
    if done:
        status, end_at = os.waitstatus_to_exitcode(code), time.time()
    return done


alive = True
while time.time() - start < 120:
    alive = read_some(0.1) and alive
    text = output.decode("utf-8", "ignore")
    asked = text.count("[Y/n]")
    if pressed is None and point == "prompt" and asked:
        time.sleep(0.3)
        os.write(fd, b"\x03")
        pressed = time.time()
    elif point != "prompt" and asked > answered:
        os.write(fd, b"\r")
        answered = asked
    if pressed is None and point.startswith("file:") and os.path.exists(point[5:]):
        time.sleep(0.3)
        os.write(fd, b"\x03")
        pressed = time.time()
    if ended():
        break
    if not alive:
        # The terminal closed: every program of it ended. Wait for the exit status.
        for _ in range(50):
            if ended():
                break
            time.sleep(0.1)
        break
    if pressed and time.time() - pressed > limit:
        break

while read_some(0):
    pass
text = re.sub(rb"\x1b\[[0-9;?<>=]*[a-zA-Z]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)", b"", output)
sys.stdout.write(text.decode("utf-8", "ignore").replace("\r", ""))
if status is None:
    print("\nRESULT hang")
    try:
        os.killpg(pid, signal.SIGKILL)
    except OSError:
        pass
elif pressed is None:
    print(f"\nRESULT exit={status} early")
else:
    print(f"\nRESULT exit={status} seconds={end_at - pressed:.1f}")
