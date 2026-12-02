import contextlib
import io
import os
import subprocess
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib/ on sys.path)
from hopen import ui
from hopen.palette import layout


def done(code=0, out=""):
    return subprocess.CompletedProcess([], code, stdout=out)


class TextSizeTest(unittest.TestCase):
    def test_over_ssh_it_shows_the_keys(self):
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"SSH_CONNECTION": "10.0.0.1 1 10.0.0.2 22"}), \
                mock.patch("sys.platform", "darwin"), mock.patch("subprocess.run") as run, \
                mock.patch("hopen.panes.in_popup", return_value=False), contextlib.redirect_stdout(out):
            layout.text_size(None, "text-size")
        run.assert_not_called()
        self.assertIn("Cmd+=", out.getvalue())
        self.assertIn("On Linux, press Ctrl", out.getvalue())

    def test_on_linux_it_shows_the_keys(self):
        with mock.patch.dict(os.environ, {}, clear=False), mock.patch("sys.platform", "linux"):
            os.environ.pop("SSH_CONNECTION", None)
            self.assertFalse(layout.can_script())

    def test_on_the_mac_with_ghostty_it_runs_the_action_until_esc(self):
        calls = []

        def run(args, **kw):
            calls.append(args[-1])
            return done(0, "true\n")
        picks = iter(["bigger", "bigger", "reset", ""])
        with mock.patch.dict(os.environ, {}, clear=False), mock.patch("sys.platform", "darwin"), \
                mock.patch("shutil.which", return_value="/usr/bin/osascript"), mock.patch("subprocess.run", run), \
                mock.patch.object(ui, "choose", lambda *a, **k: next(picks)):
            os.environ.pop("SSH_CONNECTION", None)
            self.assertEqual(layout.text_size(None, "text-size"), 0)
        self.assertEqual(calls[0], 'application "Ghostty" is running')
        actions = [c for c in calls if "perform action" in c]
        self.assertEqual(len(actions), 3)
        self.assertIn('perform action "increase_font_size:1" on focused terminal of selected tab of front window',
                      actions[0])
        self.assertIn('perform action "reset_font_size"', actions[2])

    def test_a_refused_action_shows_the_keys(self):
        def run(args, **kw):
            return done(0, "true\n") if "is running" in args[-1] else done(1)
        out = io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=False), mock.patch("sys.platform", "darwin"), \
                mock.patch("shutil.which", return_value="/usr/bin/osascript"), mock.patch("subprocess.run", run), \
                mock.patch.object(ui, "choose", lambda *a, **k: "smaller"), \
                mock.patch("hopen.panes.in_popup", return_value=False), contextlib.redirect_stdout(out):
            os.environ.pop("SSH_CONNECTION", None)
            layout.text_size(None, "text-size")
        self.assertIn("Ghostty 1.3 or later", out.getvalue())
        self.assertIn("Cmd+-", out.getvalue())

    def test_no_ghostty_running_shows_the_keys(self):
        with mock.patch.dict(os.environ, {}, clear=False), mock.patch("sys.platform", "darwin"), \
                mock.patch("shutil.which", return_value="/usr/bin/osascript"), \
                mock.patch("subprocess.run", return_value=done(0, "false\n")):
            os.environ.pop("SSH_CONNECTION", None)
            self.assertFalse(layout.can_script())


if __name__ == "__main__":
    unittest.main()
