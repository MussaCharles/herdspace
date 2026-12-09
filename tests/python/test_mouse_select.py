"""Select text in the viewer with the mouse: the cells under the pointer, the
text that is copied, the double and the triple click, the scroll at the edge,
and a run in a pseudo terminal that checks the OSC 52 output."""
import base64
import os
import pty
import re
import select
import shutil
import signal
import struct
import tempfile
import time
import unittest
from unittest import mock

import helpers
import test_viewer
from hopen import mode, pager, viewer

OSC52 = re.compile(rb"\033\]52;c;([A-Za-z0-9+/=]*)\a")
LINES = ["def first(a, b):", "    return a + b", "", "name = 'ÄÖ日本語 x'", "tail line"] + [f"filler {n}" for n in range(60)]


class Base(test_viewer.Base):
    def setUp(self):
        super().setUp()
        env = mock.patch.dict(os.environ, {"SSH_CONNECTION": "x", "HOPEN_ICONS": "off", "HOPEN_BREADCRUMBS": "on",
                                           "XDG_CONFIG_HOME": ""})
        env.start()
        self.addCleanup(env.stop)
        self.writes = []

    def make(self, lines=LINES, rows=14, cols=60):
        path = test_viewer.write(os.path.join(self.dir, "a.txt"), "\n".join(lines) + "\n")
        with mock.patch.object(pager, "terminal_size", lambda fd: (rows, cols, None)):
            v = viewer.Viewer(path, self.home)
            v.fd_out = os.open(os.devnull, os.O_WRONLY)
            self.addCleanup(os.close, v.fd_out)
            v.layout()
        v.write = self.writes.append
        return v

    def at(self, v, k, i=0):
        """The (row, column) of character I of line K, with the header row."""
        return k - v.top + 1 + v.head, v.number_width + 3 + i

    def press(self, v, k, i):
        v.handle(("click",) + self.at(v, k, i))

    def drag(self, v, k, i):
        v.handle(("drag",) + self.at(v, k, i))

    def release(self, v, k, i):
        v.handle(("release",) + self.at(v, k, i))

    def copied(self):
        return [base64.b64decode(m).decode() for w in self.writes for m in OSC52.findall(w.encode())]


class SelectTest(Base):
    def test_a_drag_across_lines_copies_the_text_with_no_numbers_or_marks(self):
        v = self.make()
        self.press(v, 0, 4)
        self.drag(v, 1, 5)
        self.release(v, 1, 5)
        self.assertEqual(self.copied(), ["first(a, b):\n    re"])
        self.assertEqual(v.message, "Copied 2 lines")

    def test_the_cell_where_the_drag_starts_and_the_cell_where_it_ends_are_in(self):
        v = self.make()
        self.press(v, 0, 0)
        self.drag(v, 0, 2)
        self.release(v, 0, 2)
        self.assertEqual(self.copied(), ["def"])
        self.assertEqual(v.message, "Copied 3 characters")

    def test_a_drag_to_the_left_and_up_selects_from_the_cursor_to_the_start(self):
        v = self.make()
        self.press(v, 1, 9)  # the "n" of return, 0-based column 9
        self.drag(v, 0, 12)
        self.release(v, 0, 12)
        self.assertEqual(self.copied(), [LINES[0][12:] + "\n" + LINES[1][:10]])

    def test_a_click_with_no_drag_copies_nothing_and_clears_the_selection(self):
        v = self.make()
        self.press(v, 0, 0)
        self.drag(v, 0, 5)
        self.release(v, 0, 5)
        self.assertIsNotNone(v.sel)
        self.writes.clear()
        self.press(v, 1, 3)
        self.release(v, 1, 3)
        self.assertIsNone(v.sel)
        self.assertEqual(self.copied(), [])
        self.assertEqual(v.line, 2, "the click chooses its line as before")

    def test_escape_clears_the_selection(self):
        v = self.make()
        self.press(v, 0, 0)
        self.drag(v, 0, 5)
        self.release(v, 0, 5)
        v.handle("esc")
        self.assertIsNone(v.sel)

    def test_a_double_click_selects_a_word_and_a_triple_click_the_line(self):
        v = self.make()
        self.press(v, 1, 6)
        self.release(v, 1, 6)
        self.press(v, 1, 6)
        self.release(v, 1, 6)
        self.assertEqual(self.copied(), ["return"])
        self.press(v, 1, 6)
        self.release(v, 1, 6)
        self.assertEqual(self.copied(), ["return", "    return a + b"])
        self.assertEqual(v.message, "Copied 16 characters")

    def test_two_slow_clicks_are_no_double_click(self):
        v = self.make()
        self.press(v, 1, 6)
        v.last_click = (v.last_click[0] - 5,) + v.last_click[1:]
        self.press(v, 1, 6)
        self.assertIsNone(v.sel)

    def test_a_wide_character_takes_two_cells(self):
        v = self.make()
        text = LINES[3]
        # "name = '" is 8 cells. Ä and Ö take 1 cell each, and 日 takes cells 10 and 11.
        self.assertEqual(v.char_at(3, v.number_width + 3 + 10), text.index("日"))
        self.assertEqual(v.char_at(3, v.number_width + 3 + 11), text.index("日"))
        self.assertEqual(v.char_at(3, v.number_width + 3 + 12), text.index("本"))
        self.assertEqual(v.char_at(3, 200), len(text), "past the end of the line")

    def test_the_text_is_the_text_of_the_file_with_tabs_as_spaces(self):
        v = self.make(["\tindented", "next"])
        self.press(v, 0, 0)
        self.drag(v, 1, 3)
        self.release(v, 1, 3)
        self.assertEqual(self.copied(), ["    indented\nnext"])

    def test_the_selected_cells_show_with_the_selection_color(self):
        v = self.make()
        on, off = v.select_codes
        self.press(v, 0, 4)
        self.drag(v, 0, 8)
        row = v.row(0)
        self.assertIn(on, row)
        self.assertIn(off, row)
        self.assertNotIn(on, v.row(1), "another line has no highlight")
        v.handle("esc")
        self.assertNotIn(on, v.row(0))

    def test_the_selection_uses_reverse_video_in_the_auto_mode(self):
        v = self.make()
        self.addCleanup(mode.apply_ui, "dark")  # apply_look changes the colors of ui for the other tests.
        v.apply_look("auto")
        self.assertEqual(v.select_codes, (pager.MATCH, pager.NO_MATCH))

    def test_the_selection_of_v_has_the_same_highlight(self):
        v = self.make()
        v.choose(1)
        v.handle("v")
        v.handle("j")
        on, _ = v.select_codes
        self.assertIn(on, v.row(0))
        self.assertIn(on, v.row(1))
        self.assertNotIn(on, v.row(2))

    def test_the_rows_that_change_are_drawn_again_and_the_others_stay(self):
        v = self.make()
        v.draw()
        before = dict(v.rows_cache)
        self.press(v, 2, 0)
        self.drag(v, 4, 3)
        self.assertNotIn(2, v.rows_cache)
        self.assertNotIn(4, v.rows_cache)
        v.draw()
        self.assertEqual(v.rows_cache[0], before[0])

    def test_a_drag_below_the_text_scrolls_and_keeps_scrolling_while_the_pointer_rests(self):
        v = self.make()
        self.press(v, 1, 0)
        below = v.head + v.height + 1
        v.handle(("drag", below, 12))
        self.assertEqual(v.top, 1, "one line for the event")
        self.assertEqual(v.edge, 1)
        self.assertEqual(v.idle_timeout(), viewer.EDGE)
        self.assertTrue(v.idle())
        self.assertEqual(v.top, 2)
        last = v.top + v.height - 1
        self.assertEqual(v.sel[1][0], last, "the end of the selection is the last line on the screen")
        v.handle(("release", below, 12))
        self.assertEqual(v.edge, 0)
        self.assertEqual(self.copied()[0].count("\n"), last - 1)

    def test_a_drag_above_the_text_scrolls_up(self):
        v = self.make()
        v.top = 10
        self.press(v, 12, 0)
        v.handle(("drag", 1, 5))
        self.assertEqual(v.top, 9)
        self.assertEqual(v.sel[1][0], 9)
        v.handle(("release", 1, 5))

    def test_a_drag_stops_at_the_end_of_a_short_file(self):
        v = self.make(["one", "two"])
        self.press(v, 0, 0)
        v.handle(("drag", v.head + 8, 20))
        v.handle(("release", v.head + 8, 20))
        self.assertEqual(self.copied(), ["one\ntwo"])

    def test_a_press_in_the_header_or_the_status_line_selects_nothing(self):
        v = self.make()
        v.show_folder = lambda path: None
        v.handle(("click", 1, 3))
        v.handle(("drag", 5, 8))
        self.assertIsNone(v.sel)
        v.handle(("click", v.rows, 5))
        v.handle(("drag", 5, 8))
        self.assertIsNone(v.sel)

    def test_a_drag_with_no_press_does_nothing(self):
        v = self.make()
        self.drag(v, 2, 3)
        self.assertIsNone(v.sel)

    def test_the_wheel_still_scrolls(self):
        v = self.make()
        v.handle(("wheel", 3))
        self.assertEqual(v.target, 3)

    def test_a_reload_clears_the_selection(self):
        v = self.make()
        self.press(v, 0, 0)
        self.drag(v, 0, 5)
        v.reload()
        self.assertIsNone(v.sel)

    def test_shift_with_the_mouse_is_left_to_the_terminal(self):
        # With Shift, Ghostty selects itself and sends nothing. A report with a modifier is no drag of ours.
        self.assertEqual(pager.keys_of(b"\033[<36;5;5M\033[<4;5;5M\033[<4;5;5m"), [])

    def test_without_the_header_the_rows_start_at_row_one(self):
        with mock.patch.dict(os.environ, {"HOPEN_BREADCRUMBS": "off"}):
            v = self.make()
        self.assertEqual(v.head, 0)
        v.handle(("click", 1, v.number_width + 3))
        v.handle(("drag", 1, v.number_width + 7))
        v.handle(("release", 1, v.number_width + 7))
        self.assertEqual(self.copied(), ["def f"])


class PseudoTerminalTest(Base):
    def test_a_drag_in_a_terminal_sends_the_text_as_osc_52(self):
        path = test_viewer.write(os.path.join(self.dir, "a.py"), "".join(f"value_{n} = {n}\n" for n in range(1, 61)))
        pid, fd = pty.fork()
        if pid == 0:
            signal.signal(signal.SIGINT, signal.SIG_DFL)
            os.environ["HOME"] = self.home
            os.environ["SSH_CONNECTION"] = "test"
            os.environ["HOPEN_BREADCRUMBS"] = "on"
            for key in [k for k in os.environ if k.startswith("HERDR_")]:
                del os.environ[key]
            os.execv(str(helpers.BIN), [str(helpers.BIN), "--view", path])
        import fcntl
        import termios
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 20, 80, 0, 0))
        number_width = 2
        col = number_width + 3  # The first cell of the text.
        # Line 3 is on screen row 4 (the header is row 1), and line 5 on row 6.
        steps = [f"\033[<0;{col};4M".encode(), f"\033[<32;{col + 3};5M".encode(), f"\033[<32;{col + 4};6M".encode(),
                 f"\033[<0;{col + 4};6m".encode(), b"q"]
        out, start = b"", time.time()
        try:
            while time.time() - start < 10:
                if select.select([fd], [], [], 0.1)[0]:
                    try:
                        chunk = os.read(fd, 65536)
                    except OSError:
                        chunk = b""
                    if not chunk:
                        break
                    out += chunk
                elif steps and b"\033[?2026l" in out:
                    os.write(fd, steps.pop(0))
                    time.sleep(0.15)
                if not steps and os.waitpid(pid, os.WNOHANG)[0]:
                    pid = 0
                    break
        finally:
            if pid:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
            os.close(fd)
        found = [base64.b64decode(m).decode() for m in OSC52.findall(out)]
        self.assertEqual(found, ["value_3 = 3\nvalue_4 = 4\nvalue"], out[-300:])


if __name__ == "__main__":
    unittest.main()
