import os
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib/ on sys.path)
from hopen import docker, system
from hopen.palette import system as system_group

DF = "TYPE  TOTAL  RECLAIMABLE\nImages  3  1GB\n"


class FakeDocker:
    def __init__(self):
        self.calls = []

    def __call__(self, args, cwd=None):
        self.calls.append(list(args))
        if args[:1] == ["system"]:
            return 0, DF, ""
        return 0, "Deleted: x\nTotal reclaimed space: 1.2GB\n", ""


class CleanupTest(unittest.TestCase):
    def run_cleanup(self, kind, answer):
        lines, fake = [], FakeDocker()
        with mock.patch.object(docker, "docker", fake):
            docker.cleanup(kind, out=lines.append, confirm=lambda question: answer)
        return lines, fake.calls

    def test_no_removes_nothing(self):
        lines, calls = self.run_cleanup("cache", False)
        self.assertEqual(calls, [docker.DISK])
        self.assertIn("  Nothing removed.", lines)

    def test_yes_cleans_and_shows_the_space(self):
        lines, calls = self.run_cleanup("cache", True)
        self.assertEqual(calls, [docker.DISK, ["builder", "prune", "--force"], docker.DISK])
        self.assertIn("\n  Total reclaimed space: 1.2GB", lines)

    def test_images_remove_only_untagged_images(self):
        _, calls = self.run_cleanup("images", True)
        self.assertEqual(calls[1], ["image", "prune", "--force"])

    def test_all_of_the_build_cache(self):
        _, calls = self.run_cleanup("cache-all", True)
        self.assertEqual(calls[1], ["builder", "prune", "--all", "--force"])

    def test_no_cleanup_touches_volumes_or_containers(self):
        for kind, (_, args) in docker.CLEANUPS.items():
            if args[0] != "builder":
                self.assertNotIn("--all", args)
                self.assertNotIn("-a", args)
            self.assertNotIn("--volumes", args)
            self.assertNotIn(args[0], ("system", "volume", "container"))


class SizesTest(unittest.TestCase):
    def test_largest_folders_go_from_big_to_small(self):
        text = "4\t/p/small\n2048\t/p/big\n3000\t/p\n"
        lines = []
        with mock.patch.object(system, "quiet", lambda args: (0, text)):
            system.largest_folders("/p", out=lines.append)
        rows = lines[-1].split("\n")
        self.assertIn("(all of it)", rows[0])
        self.assertTrue(rows[1].endswith("big"))
        self.assertTrue(rows[2].endswith("small"))

    def test_largest_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "a"))
            for name, size in (("a/big", 5000), ("small", 10)):
                with open(os.path.join(tmp, name), "wb") as handle:
                    handle.write(b"x" * size)
            os.symlink(os.path.join(tmp, "a", "big"), os.path.join(tmp, "link"))
            lines = []
            system.largest_files(tmp, out=lines.append)
        rows = lines[-1].split("\n")
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[0].endswith("a/big"))


class ViewsTest(unittest.TestCase):
    def test_mac_addresses_leave_out_loopback_and_link_local(self):
        ifconfig = ("lo0: flags=8049<UP>\n\tinet 127.0.0.1 netmask 0xff000000\n"
                    "en0: flags=8863<UP>\n\tinet6 fe80::1%en0 prefixlen 64\n\tinet 192.168.1.5 netmask 0xffffff00\n")
        self.assertEqual(system.mac_addresses(ifconfig), "en0        192.168.1.5")

    def test_logins_drop_the_wtmp_line(self):
        lines = []
        with mock.patch.object(system, "cmd", lambda args: (0, "\nwtmp begins Mon\n")):
            system.logins(out=lines.append)
        self.assertEqual(lines[-1], "  None.")

    def test_gpu_watch_uses_watch_when_it_exists(self):
        with mock.patch.object(system, "has", lambda name: True):
            self.assertEqual(system.gpu_watch_command(), "watch -n 1 nvidia-smi")
        with mock.patch.object(system, "has", lambda name: False):
            self.assertEqual(system.gpu_watch_command(), "nvidia-smi -l 1")

    def rows(self, programs, mac):
        found = {}

        class Ctx:
            def add(self, id, group, text, hint):
                found[id] = hint

        with mock.patch.object(system, "has", lambda name: name in programs), \
                mock.patch.object(system, "is_mac", lambda: mac):
            system_group.items(Ctx())
        return found

    def test_systemd_views_only_on_linux_with_systemd(self):
        self.assertIn("system-failed", self.rows({"systemctl", "journalctl"}, mac=False))
        self.assertIn("system-errors", self.rows({"systemctl", "journalctl"}, mac=False))
        self.assertNotIn("system-failed", self.rows({"systemctl", "journalctl"}, mac=True))
        self.assertNotIn("system-failed", self.rows(set(), mac=False))

    def test_gpu_watch_only_with_nvidia_smi(self):
        self.assertNotIn("system-gpu-watch", self.rows({"watch"}, mac=False))
        self.assertEqual(self.rows({"nvidia-smi", "watch"}, mac=False)["system-gpu-watch"], "watch -n 1 nvidia-smi")

    def test_every_row_has_an_action(self):
        rows = self.rows({"nvidia-smi", "watch", "systemctl", "journalctl", "last", "btop", "who"}, mac=False)
        self.assertTrue(set(rows) <= set(system_group.ACTIONS))


if __name__ == "__main__":
    unittest.main()


class NcduTest(unittest.TestCase):
    def test_explore_is_read_only_on_one_disk(self):
        with mock.patch.object(system, "is_mac", lambda: False), mock.patch.object(system.os, "cpu_count", lambda: 16):
            self.assertEqual(system.ncdu_command("/home/me", version=(2, 9, 1)), "ncdu -x -t8 -r --exclude-kernfs /home/me")
            self.assertEqual(system.ncdu_command("/srv/a b", read_only=False, version=(2, 5)),
                             "ncdu -x -t8 --exclude-kernfs '/srv/a b'")

    def test_ncdu_1_gets_no_thread_option(self):
        # ncdu 1.18 stops with: Unknown option '-t'.
        with mock.patch.object(system, "is_mac", lambda: False):
            self.assertEqual(system.ncdu_command("/home/me", version=(1, 18)), "ncdu -x -r --exclude-kernfs /home/me")
            self.assertEqual(system.ncdu_command("/home/me", version=()), "ncdu -x -r --exclude-kernfs /home/me")

    def test_ncdu_version_reads_the_output(self):
        for text, want, old in (("ncdu 1.18\n", (1, 18), True), ("ncdu 2.9.1\n", (2, 9, 1), False), ("", (), False)):
            done = mock.Mock(stdout=text)
            with mock.patch.object(system.core, "run", lambda *a, **k: done):
                self.assertEqual(system.ncdu_version(), want)
                self.assertEqual(system.ncdu_old(), old)

    def test_mac_explores_the_data_volume(self):
        with mock.patch.object(system, "is_mac", lambda: True), mock.patch.object(system.os, "cpu_count", lambda: 4):
            self.assertEqual(system.whole_disk(), "/System/Volumes/Data")
            self.assertEqual(system.ncdu_command("/x", version=(2, 9, 1)), "ncdu -x -t4 -r /x")

    def test_ncdu_rows_only_when_installed(self):
        rows = ViewsTest.rows(self, {"ncdu"}, mac=False)
        self.assertEqual(rows["system-ncdu-here"], "ncdu -x -r .")
        self.assertIn("system-ncdu-free", rows)
        self.assertNotIn("system-ncdu-here", ViewsTest.rows(self, set(), mac=False))
        self.assertTrue(set(rows) <= set(system_group.ACTIONS))
