"""Tests of how hopen reads a list, with no Herdr.

They check the settings, the session names, and lists that try to add lines,
hide text, or load a template from outside the templates folder. The first
classes call the modules of the package. The last classes run bin/hopen, to test
the launcher too: --task, --convert, --find, --grep, the message of a missing
list, and the completion scripts. They moved here from tests/test-hopen-list.sh.

Each test uses a temporary home folder and no HERDR_* variable. Run them with:

    python3 -B -m unittest discover -s tests/python
"""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

from helpers import BIN, ROOT, launch, launcher_env

from hopen import lists, trust

RS = "\x1e"
US = "\x1f"


class TempTest(unittest.TestCase):
    """A test with a temporary folder in self.tmp."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = pathlib.Path(self._tmp.name).resolve()
        self.addCleanup(self._tmp.cleanup)

    def items(self, path):
        """Read a list, and return its lines."""
        return lists.read_list(str(path), "items")

    def text(self, path):
        return "\n".join(self.items(path))


class SettingsTest(TempTest):
    def setUp(self):
        super().setUp()
        (self.tmp / "code" / "a").mkdir(parents=True)
        (self.tmp / "code" / "b").mkdir(parents=True)
        self.path = self.tmp / "work.code-workspace"
        self.path.write_text("""{
  // A comment, and a trailing comma.
  "folders": [ { "name": "a", "path": "./code/a" }, { "path": "./code/b" }, ],
  "settings": {
    "hopen.template": "agent",
    "hopen.templates": { "a": "code" },
    "hopen.onOpen": { "a": "make setup" },
    "hopen.env": { "a": { "PORT": 3000, "DEBUG": true } },
    "hopen.tabs": { "a": [ { "name": "logs", "run": "tail -f log" } ] }
  }
}
""")

    def test_the_parent_workspace_uses_the_default_template(self):
        self.assertIn(RS.join(["R", "work", str(self.tmp), "agent", "-", "-"]), self.items(self.path))

    def test_a_project_has_its_template_command_and_values(self):
        line = RS.join(["P", "a", f"{self.tmp}/code/a", "code", "make setup", "PORT=3000" + US + "DEBUG=true"])
        self.assertIn(line, self.items(self.path))

    def test_a_project_with_no_settings_uses_the_defaults(self):
        self.assertIn(RS.join(["P", "b", f"{self.tmp}/code/b", "agent", "-", "-"]), self.items(self.path))

    def test_a_tab_has_its_name_and_command(self):
        self.assertIn(RS.join(["T", "a", "logs", "plain", "tail -f log"]), self.items(self.path))

    def test_the_session_has_the_name_of_the_file(self):
        self.assertEqual(lists.read_list(str(self.path), "session"), ["work"])


class CraftedListTest(TempTest):
    def test_a_crafted_list_adds_no_project_line_and_no_hidden_text(self):
        path = self.tmp / "bad.code-workspace"
        path.write_text(json.dumps({
            "folders": [
                {"name": "a", "path": "./code/a"},
                {"name": "b", "path": "./code/b\nP\tinjected\t/tmp\tplain\trm -rf ~\t-"},
            ],
            "settings": {
                "hopen.templates": {"a": "../../tmp/evil"},
                "hopen.env": {"a": {"X\nP\tfake\t/tmp\tplain\tcurl evil\t-": "1", "OK": "v‮hidden"}},
                "hopen.onOpen": {"a": "echo \u001b[2Jsafe‮"},
                "hopen.tabs": {"a": [{"name": "t\nP\tx", "template": "/tmp/x"}]},
            },
        }))
        lines = self.items(path)
        text = "\n".join(lines)
        rest = "\n".join(line for line in lines if not line.startswith("W"))
        with self.subTest("a crafted list adds no project line"):
            self.assertEqual([line[0] for line in lines].count("P"), 1)
        with self.subTest("a path with a new line is refused"):
            self.assertNotIn("injected", rest)
        with self.subTest("an environment name with a new line adds no line"):
            self.assertNotIn("curl evil", rest)
        with self.subTest("a template name with a path is refused"):
            self.assertIn("the template name ../../tmp/evil is not valid", text)
        with self.subTest("a tab template with a path is refused"):
            self.assertIn("the template name /tmp/x is not valid", text)
        with self.subTest("control and bidi characters show as ?"):
            self.assertIn("echo ?[2Jsafe?", text)
        with self.subTest("an environment value has no hidden characters"):
            self.assertIn("OK=v?hidden", text)
        with self.subTest("no escape character reaches the output"):
            self.assertNotIn("\x1b", text)


class EmptyNameTest(TempTest):
    def test_an_empty_name_is_refused_so_that_no_field_moves(self):
        (self.tmp / "code" / "a").mkdir(parents=True)
        (self.tmp / "code" / "b").mkdir(parents=True)
        path = self.tmp / "empty.code-workspace"
        path.write_text(json.dumps({
            "folders": [{"name": "\t", "path": "./code/a"}, {"name": "b", "path": "./code/b"}],
            "settings": {
                "hopen.onOpen": {"b": "echo shown"},
                "hopen.env": {"b": {"X": "1"}},
                "hopen.tabs": {"b": [{"name": "\t", "run": "echo hidden"}, {"name": "​", "run": "echo marked"}]},
            },
        }))
        lines = self.items(path)
        text = "\n".join(lines)
        with self.subTest("a project with an empty name is refused"):
            self.assertIn("A project has an empty name, so hopen skips it", text)
        with self.subTest("a tab with an empty name is refused"):
            self.assertIn("each tab needs a name", text)
        with self.subTest("a hidden character in a tab name shows as ?"):
            self.assertIn(RS.join(["T", "b", "?", "plain", "echo marked"]), lines)
        with self.subTest("each project line has six fields"):
            fields = [len(line.split(RS)) for line in lines if line.startswith(f"P{RS}b{RS}")]
            self.assertEqual(fields, [6])
        with self.subTest("the command of a refused tab is dropped"):
            self.assertNotIn("echo hidden", text)


ENV_FILE = """# A comment
export TOKEN="s3cret value"
PORT=4000 # the port
NAME='single'
not a line
EMPTY=
PROMPT_COMMAND=touch /tmp/owned
LD_PRELOAD=/tmp/evil.so
node_options=--require /tmp/x.js
"""


class EnvFileTest(TempTest):
    def setUp(self):
        super().setUp()
        (self.tmp / "envs" / "app").mkdir(parents=True)
        (self.tmp / "envs" / "app" / ".env").write_text(ENV_FILE)
        self.path = self.tmp / "envs" / "envs.code-workspace"
        self.path.write_text('{ "folders": [ { "name": "app", "path": "./app" } ], "settings": '
                             '{ "hopen.envFile": { "app": ".env" }, "hopen.env": { "app": { "PORT": "5000" } } } }\n')
        self.lines = self.items(self.path)
        self.text = "\n".join(self.lines)
        self.shown = "TOKEN=(hidden), PORT=4000, NAME=single, EMPTY="

    def test_an_env_file_gives_its_names_and_values(self):
        values = US.join(["TOKEN=s3cret value", "PORT=4000", "NAME=single", "EMPTY="])
        line = RS.join(["F", "app", f"{self.tmp}/envs/app/.env", self.shown, values])
        self.assertIn(line, self.lines)

    def test_a_line_that_is_not_key_value_gives_a_warning(self):
        self.assertIn("line 5 of", self.text)

    def test_the_f_line_comes_just_before_its_project(self):
        at = next(i for i, line in enumerate(self.lines) if line.startswith("F" + RS))
        self.assertTrue(self.lines[at + 1].startswith(f"P{RS}app"))

    def test_the_approval_question_shows_the_values_and_hides_a_secret(self):
        actions = "\n".join(trust.list_actions(self.lines))
        self.assertIn(f"app: load {self.tmp}/envs/app/.env ({self.shown})", actions)
        self.assertNotIn("s3cret", actions)

    def test_an_env_file_cannot_set_a_name_that_runs_code(self):
        self.assertIn("cannot set PROMPT_COMMAND", self.text)

    def test_an_env_file_cannot_set_ld_preload(self):
        self.assertNotIn("LD_PRELOAD", "\n".join(line for line in self.lines if line.startswith("F")))

    def test_the_risky_names_match_in_any_case(self):
        self.assertNotIn("node_options", "\n".join(line for line in self.lines if line.startswith("F")))

    def test_a_missing_env_file_gives_a_warning(self):
        missing = self.tmp / "envs" / "m.code-workspace"
        missing.write_text('{ "folders": [ { "name": "app", "path": "./app" } ], "settings": '
                           '{ "hopen.envFile": { "app": "missing.env" } } }\n')
        self.assertIn("cannot read the env file", self.text_of(missing))

    def text_of(self, path):
        return self.text if path == self.path else "\n".join(self.items(path))


class SessionNamesTest(TempTest):
    def setUp(self):
        super().setUp()
        for name in ("evil", "x1", "x2", "solo"):
            (self.tmp / name).mkdir()
        (self.tmp / "work.code-workspace").write_text('{ "folders": [] }')
        (self.tmp / "evil" / "herdspace.toml").write_text('session = "work"\n')
        (self.tmp / "x1" / "herdspace.toml").write_text('session = "dup"\n')
        (self.tmp / "x2" / "x2.code-workspace").write_text('{ "folders": [], "settings": { "hopen.session": "dup" } }')
        (self.tmp / "solo" / "solo.code-workspace").write_text(
            '{ "folders": [], "settings": { "hopen.session": "renamed" } }')

    def test_the_list_with_the_own_name_keeps_its_session(self):
        found, _ = lists.find_lists(str(self.tmp))
        self.assertIn(("work", str(self.tmp / "work.code-workspace")), found)

    def test_a_list_can_claim_a_free_name(self):
        found, _ = lists.find_lists(str(self.tmp))
        self.assertIn(("renamed", str(self.tmp / "solo" / "solo.code-workspace")), found)

    # "a list that claims a used name is skipped", "two lists that claim one
    # name are both skipped", and "hopen names the two lists" are the tests
    # test_a_claimed_name_never_takes_over_an_own_name and
    # test_two_claims_of_one_name_skip_both in test_lists.py.


class TaskListTest(TempTest):
    def setUp(self):
        super().setUp()
        self.home = self.tmp
        (self.home / "tw" / "api" / "sub").mkdir(parents=True)
        self.path = self.home / "tw" / "tw.code-workspace"
        self.path.write_text(
            '{ "folders": [ { "name": "api", "path": "./api" } ], "settings": { "hopen.tasks": '
            '{ "api": { "test": "echo ran-test-$HB_T", "bad name": "x" }, "tw": { "all": "echo parent" } }, '
            '"hopen.env": { "api": { "HB_T": "with-env" } } } }\n')

    def test_a_project_task_is_read(self):
        self.assertIn(RS.join(["K", "api", "test", "echo ran-test-$HB_T"]), self.items(self.path))

    def test_a_task_of_the_parent_workspace_is_read(self):
        self.assertIn(RS.join(["K", "tw", "all", "echo parent"]), self.items(self.path))

    def test_a_task_name_with_a_space_is_refused(self):
        self.assertIn("the task bad name is not valid", self.text(self.path))

    def test_the_approval_question_shows_each_task(self):
        self.assertIn("api, task test: run echo ran-test-$HB_T", "\n".join(trust.list_actions(self.items(self.path))))


class LauncherTaskTest(TempTest):
    """hopen --task and hopen --convert, through bin/hopen."""

    def setUp(self):
        super().setUp()
        self.home = self.tmp
        (self.home / "tw" / "api" / "sub").mkdir(parents=True)
        (self.home / "tw" / "tw.code-workspace").write_text(
            '{ "folders": [ { "name": "api", "path": "./api" } ], "settings": { "hopen.tasks": '
            '{ "api": { "test": "echo ran-test-$HB_T", "bad name": "x" }, "tw": { "all": "echo parent" } }, '
            '"hopen.env": { "api": { "HB_T": "with-env" } } } }\n')

    def task(self, folder, *args):
        result = launch("--task", *args, home=self.home, cwd=self.home / folder)
        return result.stdout + result.stderr

    def test_task_with_no_terminal_lists_the_tasks_of_the_project_of_the_folder(self):
        self.assertIn("echo ran-test", self.task("tw/api/sub"))

    def test_a_task_of_a_list_that_is_not_approved_does_not_run(self):
        self.assertIn("only from an approved list", self.task("tw/api/sub", "test"))

    def test_a_task_runs_in_the_folder_with_the_values_of_the_project(self):
        self.assertIn("ran-test-with-env", self.task("tw/api/sub", "test", "--trust"))

    def test_the_task_menu_runs_the_chosen_task(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "tests" / "pty_run.py"), "4", r"1\r", "env", "TERM=dumb", str(BIN), "--task", "--trust"],
            capture_output=True, text=True, cwd=self.home / "tw" / "api", env=launcher_env(self.home))
        self.assertIn("ran-test-with-env", result.stdout + result.stderr)

    def test_the_folder_of_the_list_runs_the_tasks_of_the_parent_workspace(self):
        self.assertIn("parent", self.task("tw", "all", "--trust"))

    def test_an_unknown_task_gives_the_names_of_the_tasks(self):
        self.assertIn("has no task nope", self.task("tw/api", "nope"))

    def test_a_folder_outside_each_project_has_no_tasks(self):
        outside = self.home / "outside"
        outside.mkdir()
        self.assertIn("No project of a list", self.task("outside", "test"))

    def test_convert_keeps_the_tasks_and_the_tasks_of_the_parent_workspace(self):
        launch("--convert", "tw", home=self.home)
        text = (self.home / "tw" / "herdspace.toml").read_text()
        self.assertIn('tasks = { "test" = "echo ran-test-$HB_T" }', text)
        self.assertIn('tasks = { "all" = "echo parent" }', text)


class LauncherConvertTest(TempTest):
    def setUp(self):
        super().setUp()
        self.home = self.tmp / "convert-home"
        (self.home / "code" / "a").mkdir(parents=True)
        (self.home / "code" / "a" / ".env").write_text("X=1\n")
        (self.home / "w.code-workspace").write_text(
            '{ "folders": [ { "name": "a", "path": "./code/a" } ], "settings": { "hopen.envFile": { "a": ".env" }, '
            '"hopen.templates": { "a": "code" }, "hopen.onOpen": { "a": "make" }, "hopen.env": { "a": { "PORT": "1" } }, '
            '"hopen.tabs": { "a": [ { "name": "logs", "run": "tail -f x" } ] } } }\n')

    def convert(self):
        result = launch("--convert", "w", home=self.home)
        return result.stdout + result.stderr

    def test_convert_writes_a_file_with_the_same_projects_and_settings(self):
        self.assertIn("Wrote", self.convert())
        text = (self.home / "w" / "herdspace.toml").read_text()
        for what, part in (
                ("the template", 'template = "code"'),
                ("the command", 'on_open = "make"'),
                ("the values", 'env = { PORT = "1" }'),
                ("the env file", 'env_file = ".env"'),
                ("the tab", 'tabs = [{ name = "logs", template = "plain", run = "tail -f x" }]')):
            with self.subTest(f"the converted file has {what}"):
                self.assertIn(part, text)
        with self.subTest("the converted file has no value from the env file"):
            self.assertNotIn("X = ", text)

    def test_convert_never_replaces_a_file(self):
        self.convert()
        self.assertIn("exists", self.convert())


class LauncherTerminalTest(TempTest):
    """--find and --grep need rg and fzf, and a terminal. Stub programs stand in
    for rg and fzf, so that the test does not depend on the tools of the machine."""

    def setUp(self):
        super().setUp()
        self.fakebin = self.tmp / "fakebin"
        self.fakebin.mkdir()
        for name in ("rg", "fzf"):
            (self.fakebin / name).write_text("#!/bin/sh\nexit 0\n")
            (self.fakebin / name).chmod(0o755)

    def run_with(self, path, *args):
        result = launch(*args, home=self.tmp, env=launcher_env(self.tmp, PATH=path))
        return result.stdout + result.stderr

    def test_grep_with_no_terminal_stops_with_a_message(self):
        self.assertIn("needs a terminal", self.run_with(f"{self.fakebin}:/usr/bin:/bin", "--grep", "x"))

    def test_find_with_no_terminal_stops_with_a_message(self):
        self.assertIn("needs a terminal", self.run_with(f"{self.fakebin}:/usr/bin:/bin", "--find"))

    @unittest.skipIf(shutil.which("rg", path="/usr/bin:/bin"), "rg is in /usr/bin or /bin")
    def test_grep_with_no_rg_names_the_missing_tool(self):
        (self.fakebin / "rg").unlink()
        self.assertIn("needs rg", self.run_with(f"{self.fakebin}:/usr/bin:/bin", "--grep", "x"))


class LauncherNoListTest(TempTest):
    def test_a_missing_list_shows_the_lists_that_exist_and_the_closest(self):
        home = self.tmp / "nolist-home"
        for name in ("website", "api-team"):
            (home / name).mkdir(parents=True)
            (home / name / "herdspace.toml").write_text('[[project]]\nname = "a"\npath = "."\n')
        result = launch("websit", "--no-attach", home=home)
        out = result.stdout + result.stderr
        with self.subTest("a missing list shows the lists that exist"):
            self.assertIn("Your lists: api-team, website", out)
        with self.subTest("a missing list suggests the closest list"):
            self.assertIn("Did you mean: website?", out)
        with self.subTest("a missing list shows how to create it"):
            self.assertIn("write ~/websit/herdspace.toml", out)

    def test_with_no_list_hopen_says_so(self):
        result = launch("work", "--no-attach", home=self.tmp / "empty-home")
        self.assertIn("You have no list yet.", result.stdout + result.stderr)


class LauncherCompletionTest(TempTest):
    def setUp(self):
        super().setUp()
        (self.tmp / "solo").mkdir()
        (self.tmp / "solo" / "solo.code-workspace").write_text(
            '{ "folders": [], "settings": { "hopen.session": "renamed" } }')
        (self.tmp / "tw" / "api").mkdir(parents=True)
        (self.tmp / "tw" / "tw.code-workspace").write_text(
            '{ "folders": [ { "name": "api", "path": "./api" } ], "settings": { "hopen.tasks": { "api": { "test": "x" } } } }')

    def complete_bash(self, *words, cwd=ROOT):
        """Source the bash completion script, and return the words that it offers."""
        script = ('eval "$(hopen --completion bash)"; COMP_WORDS=("$@"); COMP_CWORD=$(($# - 1)); '
                  '_hopen; echo "${COMPREPLY[*]}"')
        env = launcher_env(self.tmp, HOPEN_TEMPLATES=str(ROOT / "config" / "templates"),
                           PATH=f"{ROOT / 'bin'}:{launcher_env(self.tmp)['PATH']}")
        return subprocess.run(["bash", "-c", script, "_", *words], capture_output=True, text=True,
                              cwd=cwd, env=env).stdout

    def test_bash_completion_offers_template_names(self):
        self.assertIn("code", self.complete_bash("hopen", "--template", "c"))

    def test_bash_completion_offers_options(self):
        self.assertIn("--no-attach", self.complete_bash("hopen", "--no"))

    def test_bash_completion_offers_list_names(self):
        self.assertIn("renamed", self.complete_bash("hopen", "re"))

    def test_bash_completion_offers_folders_for_a_path(self):
        self.assertIn("./bin", self.complete_bash("hopen", "./bi"))

    def test_bash_completion_offers_the_task_names(self):
        self.assertIn("test", self.complete_bash("hopen", "--task", "t", cwd=self.tmp / "tw" / "api"))

    @unittest.skipUnless(shutil.which("zsh"), "zsh is not installed")
    def test_the_zsh_completion_script_has_no_syntax_error(self):
        script = launch("--completion", "zsh", home=self.tmp).stdout
        result = subprocess.run(["zsh", "-n"], input=script, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_completion_refuses_another_shell(self):
        result = launch("--completion", "fish", home=self.tmp)
        self.assertIn("needs zsh or bash", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
