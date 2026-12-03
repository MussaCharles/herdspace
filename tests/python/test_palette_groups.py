"""Each action of the command palette has exactly one group that runs it.

The test lists the actions with "hopen --palette --print", in a temporary home
folder with stub commands, in Herdr and outside it. It needs no Herdr and no
network. It moved here from tests/test-palette-groups.sh. The comparison with an
older hopen (OLD_HOPEN) is gone, because nothing used it.
"""
import pathlib
import subprocess
import tempfile
import unittest

from helpers import BIN, ROOT

from hopen import palette

STUB_HERDR = """#!/bin/sh
case "$1 $2" in
  "agent list") echo '{"result":{"agents":[{"pane_id":"p9","agent":"claude","agent_status":"idle","cwd":"/tmp"}]}}' ;;
  "worktree list") echo '{"result":{"worktrees":[]}}' ;;
  "integration status") echo 'claude: current (v11)' ;;
esac
exit 0
"""
PROJECT = '[[project]]\nname = "proj"\npath = "."\n\n[tasks]\ntest = "make test"\n'


class PaletteGroupsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        tmp = pathlib.Path(cls._tmp.name).resolve()
        cls.home = tmp / "home"
        cls.stub = tmp / "stub"
        (cls.home / ".local" / "share" / "herdspace").mkdir(parents=True)
        (cls.home / "proj").mkdir()
        cls.stub.mkdir()
        (cls.home / ".local" / "share" / "herdspace" / "last-setup").write_text("role=both\n")
        (cls.home / "proj" / "herdspace.toml").write_text(PROJECT)
        subprocess.run(["git", "-C", str(cls.home / "proj"), "init", "-q"], check=True)
        (cls.stub / "herdr").write_text(STUB_HERDR)
        for name in ("herdspace", "lazygit", "fzf", "rg", "nvim", "claude", "codex"):
            (cls.stub / name).write_text("#!/bin/sh\nexit 0\n")
        for path in cls.stub.iterdir():
            path.chmod(0o755)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def actions(self, pane):
        """Return the ids of the actions that hopen --palette --print lists."""
        python_dir = str(pathlib.Path(subprocess.check_output(["which", "python3"], text=True).strip()).parent)
        env = {"HOME": str(self.home), "PATH": f"{self.stub}:{python_dir}:/usr/bin:/bin", "TERM": "dumb",
               "HERDR_PANE_ID": pane, "HERDR_SESSION": "default"}
        result = subprocess.run([str(BIN), "--palette", "--print"], capture_output=True, text=True,
                                cwd=self.home / "proj", env=env, stdin=subprocess.DEVNULL)
        return [line.split("\t")[0] for line in result.stdout.split("\n") if line]

    def test_the_palette_names_the_groups(self):
        self.assertTrue(palette.GROUPS)

    def test_each_group_has_a_file_with_its_table_of_actions(self):
        for group in palette.GROUPS:
            with self.subTest(group):
                path = ROOT / "lib" / "hopen" / "palette" / f"{group}.py"
                self.assertTrue(path.is_file())
                self.assertIn("\nACTIONS = {", path.read_text())

    def test_each_action_has_exactly_one_group_that_runs_it(self):
        for where, pane in (("outside Herdr", ""), ("in Herdr", "p1")):
            ids = self.actions(pane)
            with self.subTest(f"the palette lists actions {where}"):
                self.assertGreaterEqual(len(ids), 15, ids)
            for action in ids:
                with self.subTest(f"the action {action} {where} has exactly one group that runs it"):
                    self.assertEqual(len(palette.owner(action)), 1, palette.owner(action))


if __name__ == "__main__":
    unittest.main()
