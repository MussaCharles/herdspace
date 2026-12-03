import io
import os
import pty
import threading
import time
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib/ on sys.path)
from hopen import palette, ui


def key_after(data, delay=0.2):
    """Read one key from a pseudo terminal that gets DATA."""
    master, slave = pty.openpty()
    try:
        def send():
            time.sleep(delay)
            os.write(master, data)
        threading.Thread(target=send).start()
        return ui.read_key(slave)
    finally:
        os.close(master)
        os.close(slave)


class ReadKeyTest(unittest.TestCase):
    def test_enter(self):
        self.assertEqual(key_after(b"\r"), "enter")

    def test_esc(self):
        self.assertEqual(key_after(b"\x1b"), "esc")

    def test_an_arrow_key_is_not_esc(self):
        master, slave = pty.openpty()
        try:
            threading.Timer(0.2, lambda: os.write(master, b"\x1b[A")).start()
            threading.Timer(0.4, lambda: os.write(master, b"\r")).start()
            self.assertEqual(ui.read_key(slave), "enter")
        finally:
            time.sleep(0.5)
            os.close(master)
            os.close(slave)


class FakeTty(io.StringIO):
    def isatty(self):
        return True


class SpinnerTest(unittest.TestCase):
    def test_a_slow_step_shows_the_spinner_and_clears_it(self):
        stream = FakeTty()
        with ui.Spinner("Working", delay=0.05, stream=stream):
            time.sleep(0.3)
        text = stream.getvalue()
        self.assertIn("Working...", text)
        self.assertTrue(text.endswith("\r\033[2K"))

    def test_a_fast_step_shows_nothing(self):
        stream = FakeTty()
        with ui.Spinner("Working", delay=0.5, stream=stream):
            pass
        self.assertEqual(stream.getvalue(), "")

    def test_no_terminal_shows_nothing(self):
        stream = io.StringIO()
        with ui.Spinner("Working", delay=0, stream=stream):
            time.sleep(0.2)
        self.assertEqual(stream.getvalue(), "")


class BackTest(unittest.TestCase):
    def test_esc_returns_back_in_a_popup(self):
        with mock.patch.object(palette.panes, "in_popup", lambda: True), \
                mock.patch.object(palette.ui, "wait_close_or_back", lambda: "back"):
            self.assertEqual(palette.then_wait(lambda: None), palette.BACK)

    def test_enter_closes(self):
        with mock.patch.object(palette.panes, "in_popup", lambda: True), \
                mock.patch.object(palette.ui, "wait_close_or_back", lambda: "close"):
            self.assertEqual(palette.then_wait(lambda: None), 0)

    def test_back_opens_the_palette_again(self):
        answers = iter([palette.BACK, palette.BACK, 0])
        calls = []

        def once(*args):
            calls.append(args)
            return next(answers)

        with mock.patch.object(palette, "palette_once", once), \
                mock.patch.object(palette.sys.stdin, "isatty", lambda: True), \
                mock.patch.object(palette.sys.stdout, "isatty", lambda: True), \
                mock.patch("builtins.print"):
            self.assertEqual(palette.palette("/bin/hopen", "/home"), 0)
        self.assertEqual(len(calls), 3)


if __name__ == "__main__":
    unittest.main()


class RunToolTest(unittest.TestCase):
    class Place:
        where = ""

    class Ctx:
        dir = "/"
        # No Herdr pane: the menu "Where?" does not show.
        pane = ""

    def ctx(self, where=""):
        ctx = self.Ctx()
        ctx.place = self.Place()
        ctx.place.where = where
        return ctx

    def test_in_a_popup_the_tool_runs_there_and_opens_no_tab(self):
        ran, opened = [], []
        with mock.patch.object(palette.panes, "in_popup", lambda: True), \
                mock.patch.object(palette.panes, "run_at", lambda *a: opened.append(a)), \
                mock.patch.object(palette.core, "run", lambda args, **kw: ran.append(args)), \
                mock.patch.object(palette.ui, "wait_close_or_back", lambda: "back"):
            self.assertEqual(palette.run_tool(self.ctx(), "btop", "btop"), palette.BACK)
        self.assertEqual(ran, [["bash", "-c", "btop"]])
        self.assertEqual(opened, [])

    def test_a_chosen_place_opens_a_pane_or_tab(self):
        opened = []
        with mock.patch.object(palette.panes, "in_popup", lambda: True), \
                mock.patch.object(palette.panes, "run_at", lambda *a: opened.append(a[1:])):
            palette.run_tool(self.ctx("right"), "btop", "btop")
        self.assertEqual(opened, [("tab", "btop", "/", "btop")])

    def test_outside_a_popup_it_opens_the_default_place(self):
        opened = []
        with mock.patch.object(palette.panes, "in_popup", lambda: False), \
                mock.patch.object(palette.panes, "run_at", lambda *a: opened.append(a[1])):
            palette.run_tool(self.ctx(), "GPU", "nvidia-smi -l 1", "down")
        self.assertEqual(opened, ["down"])
