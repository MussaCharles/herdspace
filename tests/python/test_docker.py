import os
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib/ on sys.path)
from hopen import docker
from hopen.palette import docker as group


class FakeDocker:
    """Answers docker commands from a table: args tuple to (status, out, err)."""

    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def __call__(self, args, cwd=None):
        self.calls.append((tuple(args), cwd))
        for key, answer in self.answers.items():
            if tuple(args[:len(key)]) == key:
                return answer
        return 0, "", ""


class DockerViewTest(unittest.TestCase):
    def test_a_compose_file_is_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(docker.compose_file(tmp))
            open(os.path.join(tmp, "compose.yaml"), "w").close()
            self.assertEqual(docker.compose_file(tmp), os.path.join(tmp, "compose.yaml"))

    def test_show_prints_the_table_with_an_indent(self):
        lines = []
        fake = FakeDocker({("ps",): (0, "NAMES   IMAGE\nweb     nginx\n", "")})
        with mock.patch.object(docker, "docker", fake):
            self.assertEqual(docker.show("Containers", docker.PS, out=lines.append), 0)
        self.assertEqual(lines, ["  Containers\n", "  NAMES   IMAGE\n  web     nginx"])

    def test_show_says_none_for_a_table_with_no_rows(self):
        lines = []
        with mock.patch.object(docker, "docker", FakeDocker({("volume",): (0, "VOLUME NAME   DRIVER\n", "")})):
            docker.show("Volumes", docker.VOLUMES, out=lines.append)
        self.assertEqual(lines[-1], "  None.")

    def test_a_stopped_daemon_gets_a_clear_message(self):
        lines = []
        err = "Cannot connect to the Docker daemon at unix:///var/run/docker.sock."
        with mock.patch.object(docker, "docker", FakeDocker({("ps",): (1, "", err)})):
            self.assertEqual(docker.show("Containers", docker.PS, out=lines.append), 1)
        self.assertEqual(lines[-1], docker.NO_DAEMON)

    def test_networks_list_their_containers(self):
        lines = []
        fake = FakeDocker({
            ("network", "ls"): (0, "bridge\tbridge\napp_default\tbridge\n", ""),
            ("network", "inspect", "app_default"): (0, "web db ", ""),
        })
        with mock.patch.object(docker, "docker", fake):
            docker.networks_table(out=lines.append)
        self.assertIn("  bridge       bridge  -", lines)
        self.assertIn("  app_default  bridge  db, web", lines)

    def test_containers_of_a_compose_folder_come_from_compose(self):
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "compose.yml"), "w").close()
            fake = FakeDocker({("compose", "ps"): (0, "app-web-1\tUp 2 hours\n", "")})
            with mock.patch.object(docker, "docker", fake):
                self.assertEqual(docker.containers(tmp), ([("app-web-1", "Up 2 hours")], ""))
            self.assertEqual(fake.calls[0][1], tmp)


class DockerGroupTest(unittest.TestCase):
    def ids(self, folder, installed=True):
        class Ctx:
            def __init__(self):
                self.dir, self.items = folder, []

            def add(self, action, *rest):
                self.items.append(action)
        ctx = Ctx()
        with mock.patch.object(docker, "available", lambda: installed):
            group.items(ctx)
        return ctx.items

    def test_no_docker_means_no_group(self):
        self.assertEqual(self.ids("/", installed=False), [])

    def test_the_services_action_needs_a_compose_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertNotIn("docker-compose", self.ids(tmp))
            open(os.path.join(tmp, "docker-compose.yml"), "w").close()
            self.assertEqual(self.ids(tmp)[0], "docker-compose")

    def test_each_action_only_reads(self):
        for args in (docker.PS, docker.COMPOSE_PS, docker.DISK, docker.IMAGES, docker.VOLUMES):
            self.assertFalse({"rm", "prune", "down", "stop", "kill"} & set(args))


if __name__ == "__main__":
    unittest.main()
