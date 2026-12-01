import os
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib/ on sys.path)
from hopen.palette import docker as docker_group
from hopen.palette import herdspace as hs_group


class Ctx:
    def __init__(self, home, dir="/"):
        self.home, self.dir, self.rows = home, dir, {}

    def add(self, id, group, text, hint):
        self.rows[id] = hint


def herdspace_rows(home, programs, role="server"):
    ctx = Ctx(home)
    with mock.patch.object(hs_group.shutil, "which", lambda name: name in programs and "/bin/" + name), \
            mock.patch.object(hs_group, "role", lambda home: role), \
            mock.patch.object(hs_group.prefix, "now", lambda home: "alt+space"), \
            mock.patch.object(hs_group.look, "theme", lambda home: "dracula"), \
            mock.patch.object(hs_group.look, "accent", lambda home: ""), \
            mock.patch.object(hs_group.look, "color_name", lambda value: "default"):
        hs_group.items(ctx)
    return ctx.rows


class OptionalToolsPaletteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = self.tmp.name
        self.addCleanup(self.tmp.cleanup)
        os.environ.pop("XDG_DATA_HOME", None)

    def write_tools(self, text):
        state = os.path.join(self.home, ".local", "share", "herdspace")
        os.makedirs(state, exist_ok=True)
        with open(os.path.join(state, "tools"), "w") as handle:
            handle.write(text)

    def test_add_shows_while_a_tool_is_missing(self):
        rows = herdspace_rows(self.home, {"herdspace"})
        self.assertEqual(rows["hs-add"], "herdspace add")
        self.assertNotIn("hs-remove", rows)
        with mock.patch.object(hs_group.system, "ncdu_old", lambda: False):
            self.assertNotIn("hs-add", herdspace_rows(self.home, {"herdspace", "lazydocker", "btop", "ncdu", "mmdc"}))

    def test_an_old_ncdu_can_be_added(self):
        every = {"herdspace", "lazydocker", "btop", "ncdu", "mmdc"}
        with mock.patch.object(hs_group.system, "ncdu_old", lambda: True):
            self.assertEqual(herdspace_rows(self.home, every)["hs-add"], "herdspace add")
            with mock.patch.object(hs_group.shutil, "which", lambda name: name in every and "/bin/" + name):
                self.assertEqual(list(hs_group.addable(self.home)), ["ncdu"])
                self.assertIn("older than 2.5", hs_group.addable(self.home)["ncdu"])
            self.write_tools("ncdu\n")
            self.assertNotIn("hs-add", herdspace_rows(self.home, every))
        with mock.patch.object(hs_group.system, "ncdu_old", lambda: False):
            self.write_tools("")
            self.assertNotIn("hs-add", herdspace_rows(self.home, every))

    def test_remove_shows_only_for_a_tool_that_herdspace_added(self):
        self.write_tools("btop\nsomething-else\n")
        self.assertEqual(hs_group.added_tools(self.home), ["btop"])
        self.assertEqual(herdspace_rows(self.home, {"herdspace", "btop"})["hs-remove"], "herdspace remove")

    def test_a_client_has_no_tool_rows(self):
        rows = herdspace_rows(self.home, {"herdspace"}, role="client")
        self.assertNotIn("hs-add", rows)

    def test_the_actions_exist(self):
        self.assertIn("hs-add", hs_group.ACTIONS)
        self.assertIn("hs-remove", hs_group.ACTIONS)
        self.assertIn("docker-lazydocker", docker_group.ACTIONS)

    def test_lazydocker_shows_only_when_installed(self):
        for programs, want in (({"docker"}, False), ({"docker", "lazydocker"}, True)):
            ctx = Ctx(self.home, self.home)
            with mock.patch("shutil.which", lambda name: name in programs and "/bin/" + name):
                docker_group.items(ctx)
            self.assertEqual("docker-lazydocker" in ctx.rows, want)


if __name__ == "__main__":
    unittest.main()
