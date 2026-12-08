"""Unit tests for lib/hopen/panes.py, editor.py, and quickopen.py, with a stub herdr."""
import os
import pathlib
import tempfile
import unittest
from unittest import mock

from helpers import run

from hopen import editor, panes, quickopen

STUB_HERDR = """#!/bin/sh
echo "$@" >>"$CALLS"
case "$1 $2" in
  "pane process-info") case "$4" in
      vim*) echo '{"result":{"process_info":{"foreground_processes":[{"name":"nvim"}]}}}' ;;
      sh*) echo '{"result":{"process_info":{"foreground_processes":[{"name":"zsh"}]}}}' ;;
      *) echo '{"result":{"process_info":{"foreground_processes":[{"name":"lazygit"}]}}}' ;;
    esac ;;
  "pane list") echo '{"result":{"panes":[{"pane_id":"git1","tab_id":"t1"},{"pane_id":"vim2","tab_id":"t1"}]}}' ;;
  "pane layout") echo '{"result":{"layout":{"focused_pane_id":"vim2","panes":[]}}}' ;;
  "pane split") echo '{"result":{"pane":{"pane_id":"new1"}}}' ;;
  "tab create") echo '{"result":{"root_pane":{"pane_id":"new2"}}}' ;;
  "pane read") echo '%' ;;
esac
"""


class PanesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.tmp.name)
        (self.dir / "herdr").write_text(STUB_HERDR)
        (self.dir / "herdr").chmod(0o755)
        self.calls = self.dir / "calls"
        patcher = mock.patch.dict(os.environ, {"PATH": f"{self.dir}:{os.environ['PATH']}", "CALLS": str(self.calls)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def made(self):
        return self.calls.read_text().split("\n") if self.calls.exists() else []

    def test_a_file_goes_to_the_neovim_of_the_focused_pane(self):
        panes.open_target(panes.Place("vim1", "w1", "t1"), "/p/it's.py", "/p", "12", "/h")
        self.assertIn("pane send-text vim1 :execute 'drop' fnameescape('/p/it''s.py') | call cursor(12, 1)", self.made())

    def test_a_shell_at_its_prompt_starts_the_editor(self):
        with mock.patch.dict(os.environ, {"EDITOR": "nvim"}):
            panes.open_target(panes.Place("sh1", "w1", "t1"), "/p/a b.py", "/p", "x9", "/h")
        self.assertIn("pane run sh1 nvim '/p/a b.py'", self.made())

    def test_a_markdown_file_opens_in_the_reader_on_the_right(self):
        with mock.patch.dict(os.environ, {"HOPEN_SELF": "/b/hopen", "HOPEN_MARKDOWN": ""}):
            panes.open_target(panes.Place("vim1", "w1", "t1"), "/p/a.md", "/p", "12", "/h", "two words")
        made = self.made()
        self.assertNotIn("pane send-text", " ".join(made))
        self.assertIn("pane run new1 exec /b/hopen --read /p/a.md --line 12 --search 'two words'", made)

    def test_a_shell_at_its_prompt_runs_the_reader(self):
        with mock.patch.dict(os.environ, {"HOPEN_SELF": "/b/hopen", "HOPEN_MARKDOWN": ""}):
            panes.open_target(panes.Place("sh1", "w1", "t1"), "/p/a.md", "/p", "", "/h")
        self.assertIn("pane run sh1 /b/hopen --read /p/a.md", self.made())

    def test_read_false_keeps_the_editor_for_markdown(self):
        panes.open_target(panes.Place("vim1", "w1", "t1"), "/p/a.md", "/p", "", "/h", read=False)
        self.assertIn("pane send-text vim1 :execute 'drop' fnameescape('/p/a.md')", self.made())

    def test_else_the_neovim_pane_of_the_tab(self):
        panes.open_target(panes.Place("git1", "w1", "t1"), "/p/a.py", "/p", "", "/h")
        self.assertIn("pane send-text vim2 :execute 'drop' fnameescape('/p/a.py')", self.made())

    def test_a_chosen_place_opens_a_new_editor_there(self):
        with mock.patch.dict(os.environ, {"EDITOR": "vi"}):
            panes.open_target(panes.Place("vim1", "w1", "t1", "down"), "/p/a.py", "/p", "3", "/h")
        made = self.made()
        self.assertIn("pane split --pane vim1 --direction down --cwd /p --focus", made)
        self.assertIn("pane run new1 exec vi +3 /p/a.py", made)

    def code(self, name="a.py", data=b"x = 1\n"):
        path = self.dir / name
        path.write_bytes(data)
        return str(path)

    def test_a_shell_at_its_prompt_shows_code_in_the_viewer(self):
        path = self.code()
        with mock.patch.dict(os.environ, {"HOPEN_SELF": "/b/hopen", "HOPEN_CODE": ""}):
            panes.open_target(panes.Place("sh1", "w1", "t1"), path, "/p", "9", "/h", "a b")
        self.assertIn(f"pane run sh1 /b/hopen --view {path} --line 9 --search 'a b'", self.made())

    def test_a_chosen_place_shows_code_in_the_viewer_there(self):
        path = self.code()
        with mock.patch.dict(os.environ, {"HOPEN_SELF": "/b/hopen", "HOPEN_CODE": ""}):
            panes.open_target(panes.Place("vim1", "w1", "t1", "down"), path, "/p", "", "/h")
        self.assertIn(f"pane run new1 exec /b/hopen --view {path}", self.made())

    def test_a_running_neovim_keeps_the_file_of_code(self):
        path = self.code()
        with mock.patch.dict(os.environ, {"HOPEN_CODE": ""}):
            panes.open_target(panes.Place("vim1", "w1", "t1"), path, "/p", "", "/h")
            panes.open_target(panes.Place("git1", "w1", "t1"), path, "/p", "", "/h")
        made = " ".join(self.made())
        self.assertIn("pane send-text vim1", made)
        self.assertIn("pane send-text vim2", made)
        self.assertNotIn("--view", made)

    def test_the_editor_for_code_with_ctrl_e_hopen_code_or_a_binary_file(self):
        path, binary = self.code(), self.code("a.bin", b"\x00\x01")
        with mock.patch.dict(os.environ, {"EDITOR": "nvim", "HOPEN_CODE": ""}):
            panes.open_target(panes.Place("sh1", "w1", "t1"), path, "/p", "", "/h", read=False)
            panes.open_target(panes.Place("sh1", "w1", "t1"), binary, "/p", "", "/h")
        with mock.patch.dict(os.environ, {"EDITOR": "nvim", "HOPEN_CODE": "editor"}):
            panes.open_target(panes.Place("sh1", "w1", "t1"), path, "/p", "", "/h")
        made = self.made()
        self.assertEqual([line for line in made if line.startswith("pane run sh1")],
                         [f"pane run sh1 nvim {path}", f"pane run sh1 nvim {binary}", f"pane run sh1 nvim {path}"])

    def test_a_tab_with_a_command(self):
        panes.run_at(panes.Place("p1", "w1", "t1", "tab"), "here", "git", "/p", "lazygit")
        self.assertEqual(self.made()[:2], ["tab create --workspace w1 --cwd /p --label git --focus", "pane read new2"])
        self.assertIn("pane run new2 lazygit", self.made())

    def test_the_focus_steps_toward_the_pane(self):
        layout = {"focused_pane_id": "a", "panes": [
            {"pane_id": "a", "rect": {"x": 0, "y": 0, "width": 10, "height": 10}},
            {"pane_id": "b", "rect": {"x": 10, "y": 0, "width": 10, "height": 10}},
            {"pane_id": "c", "rect": {"x": 0, "y": 10, "width": 10, "height": 10}}]}
        self.assertEqual(panes.focus_step(layout, "b"), ("right", "a"))
        self.assertEqual(panes.focus_step(layout, "c"), ("down", "a"))
        self.assertIsNone(panes.focus_step(layout, "a"))

    def test_a_line_is_digits_only(self):
        self.assertEqual(panes.digits("42"), "42")
        self.assertEqual(panes.digits("4$(x)"), "")


class EditorTest(unittest.TestCase):
    def test_the_herdspace_neovim_of_an_older_setup_with_no_own_neovim_files(self):
        with tempfile.TemporaryDirectory() as home:
            (pathlib.Path(home) / ".config" / "herdspace-nvim").mkdir(parents=True)
            with mock.patch.dict(os.environ, {"HOPEN_EDITOR": "", "VISUAL": "", "EDITOR": "nvim", "NVIM_APPNAME": ""}):
                self.assertEqual(editor.editor_command(home), "env NVIM_APPNAME=herdspace-nvim nvim")
                (pathlib.Path(home) / ".config" / "nvim").mkdir()
                self.assertEqual(editor.editor_command(home), "nvim")
            with mock.patch.dict(os.environ, {"HOPEN_EDITOR": "", "VISUAL": "", "EDITOR": "hx"}):
                self.assertEqual(editor.editor_command(home), "hx")

    def test_the_order_of_the_editor_choice(self):
        with tempfile.TemporaryDirectory() as home:
            env = {"HOPEN_EDITOR": "", "VISUAL": "", "EDITOR": ""}
            with mock.patch.dict(os.environ, env), mock.patch("shutil.which", side_effect=lambda n: "/x/" + n if n == "nano" else None):
                self.assertEqual(editor.choice(home), ("nano", "default"))
            with mock.patch.dict(os.environ, env), mock.patch("shutil.which", return_value=None):
                self.assertEqual(editor.choice(home), ("vi", "default"))
            with mock.patch.dict(os.environ, {**env, "EDITOR": "vim"}):
                self.assertEqual(editor.choice(home), ("vim", "EDITOR"))
            with mock.patch.dict(os.environ, {**env, "EDITOR": "vim", "VISUAL": "micro"}):
                self.assertEqual(editor.choice(home), ("micro", "VISUAL"))
            saved = pathlib.Path(home) / ".config" / "herdspace"
            saved.mkdir(parents=True)
            (saved / "editor-command").write_text("hx\n")
            with mock.patch.dict(os.environ, {**env, "VISUAL": "micro"}):
                self.assertEqual(editor.choice(home), ("hx", "herdspace editor"))
            with mock.patch.dict(os.environ, {**env, "VISUAL": "micro", "HOPEN_EDITOR": "code --wait"}):
                self.assertEqual(editor.choice(home), ("code --wait", "HOPEN_EDITOR"))

    def test_each_editor_gets_the_line_in_its_own_form(self):
        with tempfile.TemporaryDirectory() as home:
            def words(command):
                with mock.patch.dict(os.environ, {"HOPEN_EDITOR": command}):
                    return editor.edit_words(home, "a.py", "9")
            self.assertEqual(words("nvim"), ["nvim", "+9", "a.py"])
            self.assertEqual(words("vim"), ["vim", "+9", "a.py"])
            self.assertEqual(words("nano"), ["nano", "+9", "a.py"])
            self.assertEqual(words("/usr/bin/vi"), ["/usr/bin/vi", "+9", "a.py"])
            self.assertEqual(words("hx"), ["hx", "a.py:9"])
            self.assertEqual(words("micro"), ["micro", "a.py:9"])
            self.assertEqual(words("code -w"), ["code", "-w", "--goto", "a.py:9"])
            self.assertEqual(words("unknown-editor"), ["unknown-editor", "a.py"])

    def test_a_variable_before_the_editor_goes_through_env(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"HOPEN_EDITOR": "A=1 nano"}):
            self.assertEqual(editor.edit_words(home, "a.py", "2"), ["env", "A=1", "nano", "+2", "a.py"])

    def test_a_code_file_opens_in_the_viewer_unless_the_person_edits(self):
        with tempfile.TemporaryDirectory() as home:
            path = os.path.join(home, "a.py")
            pathlib.Path(path).write_text("x = 1\n")
            env = {"HOPEN_SELF": "/b/hopen", "HOPEN_CODE": "", "HOPEN_EDITOR": "nano"}
            with mock.patch("os.execvp") as start, mock.patch.dict(os.environ, env):
                editor.open_file(path, "4")
            start.assert_called_once_with("sh", ["sh", "-c", f"exec /b/hopen --view {path} --line 4"])
            with mock.patch("os.execvp") as start, mock.patch.dict(os.environ, env):
                editor.open_file(path, "4", read=False)
            start.assert_called_once_with("nano", ["nano", "+4", path])

    def test_run_at_here_runs_the_command_in_the_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            result = run("internal", "run-at", "", "", "", "", "here", "x", folder, "pwd -P",
                         env={"PATH": os.environ["PATH"], "HOME": folder})
            self.assertEqual(result.stdout.strip(), os.path.realpath(folder))

    def test_a_name_that_starts_with_a_dash_is_never_an_option(self):
        with mock.patch("os.execvp") as start, mock.patch.dict(os.environ, {"VISUAL": "", "EDITOR": "vim -p"}):
            editor.open_file("-x.py", "7", read=False)
        start.assert_called_once_with("vim", ["vim", "-p", "+7", "./-x.py"])

    def test_a_markdown_file_opens_in_the_reader(self):
        with mock.patch("os.execvp") as start, mock.patch.dict(os.environ, {"HOPEN_SELF": "/b/hopen", "HOPEN_MARKDOWN": ""}):
            editor.open_file("a b.md", "7", "word")
        start.assert_called_once_with("sh", ["sh", "-c", "exec /b/hopen --read 'a b.md' --line 7 --search word"])

    def test_hopen_markdown_editor_keeps_the_editor(self):
        with mock.patch("os.execvp") as start, mock.patch.dict(os.environ, {"HOPEN_MARKDOWN": "editor", "VISUAL": "vim"}):
            editor.open_file("a.md")
        start.assert_called_once_with("vim", ["vim", "a.md"])

    def test_ctrl_e_opens_a_markdown_file_in_the_editor(self):
        with mock.patch("os.execvp") as start, mock.patch.dict(os.environ, {"HOPEN_MARKDOWN": "", "VISUAL": "vim"}):
            editor.open_file("a.md", read=False)
        start.assert_called_once_with("vim", ["vim", "a.md"])

    def test_vscode_takes_the_line_with_goto(self):
        with mock.patch("os.execvp") as start, mock.patch.dict(os.environ, {"VISUAL": "code --wait"}):
            editor.open_file("a.py", "3", read=False)
        start.assert_called_once_with("code", ["code", "--wait", "--goto", "a.py:3"])


class QuickOpenTest(unittest.TestCase):
    def test_the_menu_shows_no_dot_slash_except_before_a_dash(self):
        self.assertEqual(quickopen.file_line("./src/a.py"), "src/a.py")
        self.assertEqual(quickopen.file_line("./-x/d.txt"), "./-x/d.txt")


if __name__ == "__main__":
    unittest.main()
