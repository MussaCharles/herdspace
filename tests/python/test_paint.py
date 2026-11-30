"""The colors of the views: each color has a meaning, the codes never change
the text or the widths of a table, and NO_COLOR or a pipe gives plain text."""
import io
import os
import re
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib/ on sys.path)
from hopen import docker, paint, ports, system, ui
from hopen.palette import agents

CODES = re.compile(r"\033\[[0-9;]*m")
GREEN, YELLOW, RED, CYAN = (ui.sgr(c) for c in (paint.GREEN, paint.YELLOW, paint.RED, paint.CYAN))

PS = """NAMES     IMAGE           STATUS                     PORTS
web       nginx:1.27      Up 2 hours (healthy)       0.0.0.0:80->80/tcp
db        postgres:17     Up 5 minutes (unhealthy)
job       busybox         Exited (1) 3 hours ago
old       busybox         Exited (0) 3 days ago
"""
DF = """Filesystem      Size  Used Avail Use% Mounted on
/dev/sda1        98G   40G   54G  43% /
/dev/sdb1       916G  760G  110G  88% /srv/data
/dev/sdc1       1.8T  1.7T   20G  99% /mnt/My Backup
"""
SYSTEM_DF = """TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE
Images          167       30        56.16GB   40.05GB (71%)
Build Cache     0         0         0B        0B
"""
PS_TOP = """  PID  %CPU %MEM COMM
  101  95.0  2.0 /usr/bin/python3
  102  10.0 60.0 nvim
"""


def plain(text):
    return CODES.sub("", text)


def lines_of(view, answers, on, mac=False):
    lines = []

    def cmd(args):
        for key, answer in answers.items():
            if tuple(args[:len(key)]) == key:
                return answer
        return 0, ""

    with mock.patch.object(paint, "on", lambda: on), mock.patch.object(system, "cmd", cmd), \
            mock.patch.object(system, "is_mac", lambda: mac):
        view(out=lines.append)
    return "\n".join(lines)


class PaintTest(unittest.TestCase):
    def test_no_color_with_no_color_or_a_pipe(self):
        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}), mock.patch("sys.stdout", io.StringIO()):
            self.assertFalse(paint.on())
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch("sys.stdout", io.StringIO()):
            self.assertFalse(paint.on())
            self.assertEqual(paint.good("ok"), "ok")

    def test_color_at_a_terminal(self):
        tty = mock.Mock(isatty=lambda: True)
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch("sys.stdout", tty):
            self.assertTrue(paint.on())
            self.assertEqual(paint.bad("no"), RED + "no" + ui.RESET)

    def test_levels(self):
        with mock.patch.object(paint, "on", lambda: True):
            self.assertIn(GREEN, paint.level("10%", 10, 80, 90))
            self.assertEqual(paint.level("10%", 10, 80, 90, calm=True), "10%")
            self.assertIn(ui.sgr(ui.UI_DIM), docker.reclaim_look("233.5kB (0%)"))
            self.assertIn(YELLOW, paint.level("85%", 85, 80, 90))
            self.assertIn(RED, paint.level("95%", 95, 80, 90))
            self.assertIn(RED, paint.free_level("5%", 5))
            self.assertIn(GREEN, paint.free_level("70%", 70))

    def test_a_table_keeps_its_widths(self):
        lines = PS.rstrip("\n").split("\n")
        with mock.patch.object(paint, "on", lambda: True):
            colored = paint.table(lines, docker.LOOKS[tuple(docker.PS)])
        self.assertEqual([plain(line) for line in colored], lines)
        self.assertIn(GREEN + "Up 2 hours (healthy)", colored[1])
        self.assertIn(RED + "Up 5 minutes (unhealthy)", colored[2])
        self.assertIn(RED + "Exited (1) 3 hours ago", colored[3])
        self.assertNotIn(RED, colored[4])
        self.assertIn(CYAN + "web", colored[1])

    def test_the_columns_of_a_header(self):
        self.assertEqual([c[0] for c in paint.columns("VOLUME NAME     DRIVER")], ["VOLUME NAME", "DRIVER"])

    def test_docker_states(self):
        with mock.patch.object(paint, "on", lambda: True):
            self.assertIn(YELLOW, docker.status_look("Restarting (1) 5 seconds ago"))
            self.assertIn(YELLOW, docker.status_look("Up 3 seconds (health: starting)"))
            self.assertIn(ui.sgr(ui.UI_DIM), docker.status_look("Created"))
            self.assertIn(ui.sgr(ui.UI_DIM), docker.image_look("<none>:<none>"))
            colored = paint.table(SYSTEM_DF.rstrip("\n").split("\n"), docker.LOOKS[tuple(docker.DISK)])
        self.assertIn(YELLOW + "40.05GB (71%)", colored[1])
        self.assertEqual(plain("\n".join(colored)), SYSTEM_DF.rstrip("\n"))

    def test_docker_show_is_plain_in_a_pipe(self):
        lines = []
        with mock.patch.object(docker, "docker", lambda args, cwd=None: (0, PS, "")), \
                mock.patch.object(paint, "on", lambda: False):
            docker.show("Containers", docker.PS, out=lines.append)
        self.assertEqual(lines[0], "  Containers\n")
        self.assertNotIn("\033", "\n".join(lines))


class ViewColorTest(unittest.TestCase):
    """Each view prints the same text with and with no color."""

    def same_text(self, view, answers, mac=False):
        colored = lines_of(view, answers, True, mac)
        self.assertEqual(plain(colored), lines_of(view, answers, False, mac))
        self.assertIn("\033[", colored)
        return colored

    def test_disks(self):
        colored = self.same_text(system.disk, {("df",): (0, DF)})
        self.assertIn(GREEN + "43%", colored)
        self.assertIn(YELLOW + "88%", colored)
        self.assertIn(RED + "99%", colored)
        self.assertIn(CYAN + "/mnt/My Backup", colored)

    def test_memory_and_cpu(self):
        meminfo = "MemTotal: 8388608 kB\nMemAvailable: 419430 kB\nCached: 0 kB\n"
        with mock.patch.object(system, "read_meminfo", lambda: meminfo):
            colored = self.same_text(system.memory, {("ps",): (0, PS_TOP)})
        self.assertIn(RED + "409.6M  (4%)", colored)
        self.assertIn(RED + " 60.0", colored)
        with mock.patch.object(system.os, "getloadavg", lambda: (0.5, 3.2, 9.0)), \
                mock.patch.object(system.os, "cpu_count", lambda: 4):
            colored = self.same_text(system.cpu, {("ps",): (0, PS_TOP)})
        self.assertIn(GREEN + "0.50", colored)
        self.assertIn(YELLOW + "3.20", colored)
        self.assertIn(RED + "9.00", colored)
        self.assertIn(RED + " 95.0", colored)
        self.assertNotIn(GREEN + " 10.0", colored)

    def test_failed_services_and_errors(self):
        colored = self.same_text(system.failed_services, {("systemctl",): (0, "nginx.service loaded failed failed A\n")})
        self.assertIn(RED + "nginx.service", colored)
        self.assertIn(GREEN + "None.", lines_of(system.failed_services, {}, True))
        self.assertIn(GREEN + "None.", lines_of(system.log_errors, {}, True))
        colored = self.same_text(system.log_errors, {("journalctl",): (0, "Nov 30 12:00:01 box kernel: bad thing\n")})
        self.assertIn(CYAN + "kernel:", colored)
        self.assertIn(RED + " bad thing", colored)

    def test_addresses_and_logins(self):
        text = "lo               UNKNOWN        127.0.0.1/8\neth0             UP             10.0.0.2/24\nwlan0  DOWN\n"
        colored = self.same_text(system.addresses, {("ip",): (0, text)})
        self.assertIn(GREEN + "UP", colored)
        self.assertIn(RED + "DOWN", colored)
        last = "me       pts/0        10.0.0.9         Mon Nov 30 10:00   still logged in\nreboot   system boot  6.1.0 Mon Nov 30 09:00 - crash\n"
        colored = self.same_text(system.logins, {("last",): (0, last)})
        self.assertIn(GREEN + "still logged in", colored)
        self.assertIn(RED + "crash", colored)

    def test_sizes(self):
        with mock.patch.object(paint, "on", lambda: True):
            colored = system.size_rows([(5 * 1024 ** 3, "/data/big"), (200 * 1024 ** 2, "/data/a/mid"), (10, "/data")], "/data")
        self.assertEqual(plain(colored), "    5.0G  big\n  200.0M  a/mid\n     10B  (all of it)")
        self.assertIn(ui.sgr(paint.ORANGE) + "    5.0G", colored)
        self.assertIn(YELLOW + "  200.0M", colored)

    def test_version_and_uptime(self):
        self.same_text(system.version, {("uname",): (0, "Linux 6.1.0 x86_64\n")})
        with mock.patch.object(system, "boot_time", lambda: 1000.0):
            colored = lines_of(lambda out: system.uptime(out=out, now=1000.0 + 3600), {}, True)
        self.assertIn("1 h, 0 min", plain(colored))


class OtherViewsTest(unittest.TestCase):
    def test_ports_keep_their_widths(self):
        rows = ["{:<7} {:<16} {:<16} {:<8} {:<22} {}".format(*r) for r in (
            ("PORT", "ADDRESS", "PROGRAM", "PID", "PROJECT", "FOLDER"),
            ("3000", "127.0.0.1", "node", "4242", "web", "~/code/web"),
            ("8080", "0.0.0.0", "python3", "77", "-", "-"))]
        with mock.patch.object(paint, "on", lambda: True):
            colored = paint.table(rows, {"PORT": paint.name, "PROJECT": lambda t: paint.dim(t) if t == "-" else paint.good(t),
                                         "FOLDER": paint.path})
        self.assertEqual([plain(line) for line in colored], rows)
        self.assertIn(GREEN + "web", colored[1])
        self.assertTrue(hasattr(ports, "paint"))

    def test_the_ports_view_has_a_title_and_an_indent(self):
        lines = []
        with mock.patch.object(ports, "show_ports", lambda folders: ["PORT  PID", "3000  42"]), \
                mock.patch.object(ports, "project_folders", lambda home: []):
            ports.print_ports("/home/me", out=lines.append)
        self.assertEqual(lines, ["  Ports that your programs listen on\n", "  PORT  PID", "  3000  42"])

    def test_integration_states(self):
        with mock.patch.object(paint, "on", lambda: True):
            self.assertIn(GREEN, agents.state_look("current (v11)"))
            self.assertIn(YELLOW, agents.state_look("outdated (v9)"))
            self.assertIn(ui.sgr(ui.UI_DIM), agents.state_look("not installed"))


if __name__ == "__main__":
    unittest.main()
