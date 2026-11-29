import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib/ on sys.path)
from hopen import system
from hopen.palette import system as group

VM_STAT = """Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                               10000.
Pages purgeable:                           1000.
File-backed pages:                        64000.
Anonymous pages:                          65536.
Pages wired down:                         16384.
Pages occupied by compressor:             32768.
"""

MAC_DF = """Filesystem        Size    Used   Avail Capacity  Mounted on
/dev/disk3s1s1   1.8Ti    15Gi   1.4Ti     2%    /
devfs            216Ki   216Ki     0Bi   100%    /dev
/dev/disk3s6     1.8Ti   6.0Gi   1.4Ti     1%    /System/Volumes/VM
/dev/disk3s5     1.8Ti   399Gi   1.4Ti    22%    /System/Volumes/Data
map auto_home      0Bi     0Bi     0Bi   100%    /System/Volumes/Data/home
/dev/disk7s2     931Gi   242Gi   689Gi    27%    /Volumes/Backup
"""

PS = """  PID  %CPU %MEM COMM
  101  50.0  2.0 /usr/bin/python3
  102  10.0  1.0 nvim
"""


class Answers:
    """Answers commands from a table: first words to (status, output)."""

    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def __call__(self, args):
        self.calls.append(list(args))
        for key, answer in self.answers.items():
            if tuple(args[:len(key)]) == key:
                return answer
        return 0, ""


def lines_of(view, answers, mac):
    lines = []
    with mock.patch.object(system, "cmd", Answers(answers)), mock.patch.object(system, "is_mac", lambda: mac):
        view(out=lines.append)
    return "\n".join(lines)


class SystemViewTest(unittest.TestCase):
    def test_the_disk_command_fits_the_system(self):
        with mock.patch.object(system, "is_mac", lambda: True):
            self.assertEqual(system.disk_args(), ["df", "-h", "-l", "-I"])
        with mock.patch.object(system, "is_mac", lambda: False):
            args = system.disk_args()
        self.assertEqual(args[:2], ["df", "-h"])
        self.assertIn("-xtmpfs", args)

    def test_mac_disks_drop_the_system_volumes(self):
        text = lines_of(system.disk, {("df",): (0, MAC_DF)}, mac=True)
        self.assertIn("/System/Volumes/Data\n", text + "\n")
        self.assertIn("/Volumes/Backup", text)
        self.assertNotIn("/System/Volumes/VM", text)
        self.assertNotIn("devfs", text)
        self.assertNotIn("auto_home", text)

    def test_mac_memory_is_one_summary(self):
        text = system.mac_memory(VM_STAT, str(64 * 1024 ** 3),
                                 "total = 6144.00M  used = 1024.00M  free = 5120.00M",
                                 "System-wide memory free percentage: 70%")
        self.assertIn("Total            64.0G", text)
        # apps = (65536 - 1000) pages, wired 16384 pages, compressed 32768 pages; 16 KiB a page
        self.assertIn("Used             1.7G  (apps 1008.4M, wired 256.0M, compressed 512.0M)", text)
        self.assertIn("Swap used        1.0G", text)
        self.assertIn("Free (pressure)  70%", text)

    def test_linux_memory_reads_meminfo(self):
        meminfo = ("MemTotal: 8388608 kB\nMemFree: 1048576 kB\nMemAvailable: 6291456 kB\n"
                   "Buffers: 0 kB\nCached: 3145728 kB\nSwapTotal: 2097152 kB\nSwapFree: 1048576 kB\n")
        with mock.patch.object(system, "read_meminfo", lambda: meminfo):
            text = lines_of(system.memory, {("ps",): (0, PS)}, mac=False)
        self.assertIn("  Total         8.0G", text)
        self.assertIn("  Used          2.0G", text)
        self.assertIn("  Cached files  3.0G", text)
        self.assertIn("  Swap used     1.0G", text)
        self.assertIn("  Available     6.0G  (75%)", text)
        self.assertIn("Top processes by memory", text)

    def test_no_meminfo_says_unknown(self):
        self.assertEqual(system.linux_memory(""), "Unknown.")

    def test_a_missing_ps_gets_a_note(self):
        with mock.patch.object(system, "cmd", Answers({("ps",): (127, "")})):
            self.assertEqual(system.top_processes("cpu"), "ps is not installed.")

    def test_top_processes_show_the_program_name(self):
        with mock.patch.object(system, "cmd", Answers({("ps",): (0, PS)})):
            text = system.top_processes("cpu")
        self.assertEqual(text.split("\n")[0].split(), ["PID", "%CPU", "%MEM", "COMMAND"])
        self.assertIn("python3", text)
        self.assertNotIn("/usr/bin/", text)

    def test_top_sorts_by_the_column_of_the_system(self):
        with mock.patch.object(system, "is_mac", lambda: False):
            self.assertIn("--sort=-%mem", system.top_args("mem"))
        with mock.patch.object(system, "is_mac", lambda: True):
            self.assertIn("-r", system.top_args("cpu"))
            self.assertIn("-m", system.top_args("mem"))

    def test_no_users_says_none(self):
        self.assertIn("None.", lines_of(system.users, {("who",): (0, "")}, mac=False))

    def test_uptime_shows_the_duration_and_the_start(self):
        lines = []
        with mock.patch.object(system, "boot_time", lambda: 1000.0):
            system.uptime(out=lines.append, now=1000.0 + 2 * 86400 + 3 * 3600 + 5 * 60)
        self.assertIn("  Up for 2 days, 3 h, 5 min.", lines)
        self.assertTrue(any(line.startswith("  Started on ") for line in lines))

    def test_mac_boot_time_reads_sysctl(self):
        answers = {("sysctl",): (0, "{ sec = 1764000000, usec = 0 } Mon Nov 24 00:00:00 2025\n")}
        with mock.patch.object(system, "cmd", Answers(answers)), mock.patch.object(system, "is_mac", lambda: True):
            self.assertEqual(system.boot_time(), 1764000000)


class SystemGroupTest(unittest.TestCase):
    def rows(self, programs):
        found = []

        class Ctx:
            def add(self, id, group, text, hint):
                found.append((id, hint))

        with mock.patch.object(system, "has", lambda name: name in programs):
            group.items(Ctx())
        return dict(found)

    def test_gpu_and_btop_show_only_when_installed(self):
        rows = self.rows({"who"})
        self.assertNotIn("system-gpu", rows)
        self.assertNotIn("system-btop", rows)
        rows = self.rows({"who", "nvidia-smi", "btop"})
        self.assertEqual(rows["system-gpu"], "nvidia-smi")
        self.assertEqual(rows["system-btop"], "btop")

    def test_every_row_has_an_action(self):
        self.assertTrue(set(self.rows({"who", "nvidia-smi", "btop"})) <= set(group.ACTIONS))

    def test_the_views_only_read(self):
        answers = Answers({})
        with mock.patch.object(system, "cmd", answers):
            for view in (system.disk, system.memory, system.cpu, system.users, system.gpu):
                view(out=lambda line: None)
        programs = {call[0] for call in answers.calls}
        self.assertTrue(programs <= {"df", "vm_stat", "sysctl", "memory_pressure", "ps", "who", "nvidia-smi"})


if __name__ == "__main__":
    unittest.main()
