import base64
import os
import shutil
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts lib/ on sys.path)
from hopen import markdown, reader


class RenderLinksTest(unittest.TestCase):
    def test_each_link_has_its_place_and_url(self):
        page = markdown.render("See [the setup](docs/setup.md) and [web](https://example.com/x) now.\n\n"
                               "- item [nested](#the-heading) end\n\n> a [quote](q.md)\n", 60)
        self.assertEqual(page.plain[0], "See the setup and web now.")
        self.assertEqual(page.links[0], [(4, 13, "docs/setup.md"), (18, 21, "https://example.com/x")])
        list_line = next(k for k, line in enumerate(page.plain) if "nested" in line)
        self.assertEqual(page.links[list_line], [(page.plain[list_line].index("nested"),
                                                  page.plain[list_line].index("nested") + 6, "#the-heading")])
        quote_line = next(k for k, line in enumerate(page.plain) if "quote" in line)
        self.assertEqual(page.links[quote_line][0][2], "q.md")

    def test_only_a_web_link_reaches_the_terminal(self):
        page = markdown.render("[web](https://example.com/x) and [file](a.md)", 60)
        self.assertIn("\033]8;;https://example.com/x\033\\", page.lines[0])
        self.assertNotIn("a.md", page.lines[0], "a file of the server cannot open on the computer of the person")
        self.assertEqual(markdown.width_of(page.lines[0]), len("web and file"))

    def test_a_wrapped_link_keeps_each_part(self):
        page = markdown.render("[a long link text that wraps](x.md)", 12)
        urls = [url for k in page.links for _, _, url in page.links[k]]
        self.assertGreater(len(urls), 1)
        self.assertEqual(set(urls), {"x.md"})

    def test_a_url_cannot_send_terminal_codes(self):
        self.assertNotIn("\033[2J", markdown.link_open("https://x.y/\033[2J"))
        self.assertNotIn("\x07", markdown.link_open("https://x.y/\x07"))

    def test_the_keys_of_back_and_forward(self):
        self.assertEqual(reader.keys_of(b"\x1b[1;3D\x1b[1;3C"), ["back", "forward"])
        self.assertEqual(reader.keys_of(b"\x1bb\x1bf"), ["back", "forward"])
        self.assertEqual(reader.keys_of(b"\x1b[<128;5;5M\x1b[<129;5;5M"), ["back", "forward"])
        self.assertEqual(reader.keys_of(b"\x1b[D"), ["left"], "a plain arrow stays an arrow")

    def test_slug_is_the_anchor_of_github(self):
        self.assertEqual(reader.slug("Set up the server (Linux)"), "set-up-the-server-linux")
        self.assertEqual(reader.slug("What's new?"), "whats-new")


class FollowTest(unittest.TestCase):
    def setUp(self):
        env = mock.patch.dict(os.environ, {"HOPEN_BREADCRUMBS": "off"})  # These tests count the rows of the text.
        env.start()
        self.addCleanup(env.stop)
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        os.makedirs(os.path.join(self.tmp, "docs"))
        self.write("README.md", "# Top\n\n" + "line\n\n" * 30 + "See [the setup](docs/setup.md#second-part).\n\n"
                   "Also [web](https://example.com/) and [code](run.sh) and [gone](nope.md) and [down](#lower)\n\n"
                   + "line\n\n" * 30 + "## Lower\n\nend\n")
        self.write("docs/setup.md", "# Setup\n\n" + "text\n\n" * 40 + "## Second part\n\nhere, [back up](../README.md)\n")
        self.write("run.sh", "echo hi\n")
        size = mock.patch.object(reader, "terminal_size", lambda fd: (20, 80, None))
        size.start()
        self.addCleanup(size.stop)
        self.r = reader.Reader(os.path.join(self.tmp, "README.md"), self.tmp)
        self.r.write = self.out = mock.Mock()
        self.r.load()
        self.r.layout()

    def write(self, name, text):
        with open(os.path.join(self.tmp, name), "w") as f:
            f.write(text)

    def line_of(self, text):
        return next(k for k, line in enumerate(self.r.page.plain) if text in line)

    def click(self, text):
        """Click the word TEXT on the screen."""
        k = self.line_of(text)
        self.r.go_line(k + 1)
        self.r.top = k  # The line is the first row of the screen.
        col = self.r.left + 1 + self.r.page.plain[k].index(text) + 1
        self.r.handle(("click", 1, col))

    def test_a_click_opens_the_markdown_file_at_its_heading_and_back_returns(self):
        self.click("the setup")
        self.assertTrue(self.r.path.endswith(os.path.join("docs", "setup.md")))
        heading = next(line for _, title, line in self.r.page.headings if title == "Second part")
        self.assertEqual(self.r.top, max(0, min(heading - 1, self.r.bottom())))
        self.assertIn("‹", self.r.status())
        self.r.handle("\x7f")
        self.assertTrue(self.r.path.endswith("README.md"))
        self.assertEqual(self.r.top, self.line_of("the setup"), "back returns to the place")
        self.r.handle("forward")
        self.assertTrue(self.r.path.endswith("setup.md"), "forward opens the file again")
        self.r.handle("back")
        self.assertEqual(len(self.r.forward), 1)
        self.click("the setup")
        self.assertEqual(self.r.forward, [], "a new link drops the forward steps")

    def test_a_heading_link_goes_to_the_heading(self):
        self.click("down")
        lower = next(line for _, title, line in self.r.page.headings if title == "Lower")
        self.assertEqual(self.r.top, max(0, min(lower - 1, self.r.bottom())))
        self.assertEqual(self.r.back, [], "a heading of the same file is no new file")

    def test_a_missing_file_says_so(self):
        self.click("gone")
        self.assertTrue(self.r.path.endswith("README.md"))
        self.assertIn("No such file: nope.md", self.r.message)

    def test_a_web_link_over_ssh_is_copied(self):
        with mock.patch.dict(os.environ, {"SSH_CONNECTION": "1 2 3 4"}), mock.patch("subprocess.Popen") as popen:
            os.environ.pop("HERDR_PANE_ID", None)
            os.environ.pop("HERDR_ENV", None)
            self.click("web")
        popen.assert_not_called()
        sent = "".join(call.args[0] for call in self.out.call_args_list)
        self.assertIn("\033]52;c;" + base64.b64encode(b"https://example.com/").decode(), sent)
        self.assertIn("Cmd+click", self.r.message)
        with mock.patch.dict(os.environ, {"SSH_CONNECTION": "1 2 3 4", "HERDR_PANE_ID": "w1:p1"}):
            self.r.follow("https://example.com/")
        self.assertIn("Paste it in your browser", self.r.message, "in Herdr, a Cmd click does not reach the link")

    def test_a_web_link_on_the_mac_opens_the_browser(self):
        with mock.patch.dict(os.environ, {}, clear=False), mock.patch("sys.platform", "darwin"), \
                mock.patch("shutil.which", return_value="/usr/bin/open"), mock.patch("subprocess.Popen") as popen:
            os.environ.pop("SSH_CONNECTION", None)
            self.click("web")
        self.assertEqual(popen.call_args.args[0], ["open", "https://example.com/"])

    def test_another_file_opens_in_the_viewer_in_herdr(self):
        with mock.patch.dict(os.environ, {"HERDR_PANE_ID": "w1:p1"}), \
                mock.patch("hopen.panes.open_target") as open_target:
            self.click("code")
        self.assertEqual(open_target.call_args.args[1], os.path.join(self.tmp, "run.sh"))
        self.assertTrue(open_target.call_args.kwargs.get("read", True))

    def test_o_labels_the_links_and_a_label_opens_one(self):
        k = self.line_of("the setup")
        self.r.top = k
        self.r.handle("o")
        self.assertEqual(self.r.hints["a"][2], "docs/setup.md#second-part")
        self.r.draw()
        drawn = "".join(call.args[0] for call in self.out.call_args_list)
        self.assertIn("\033[7m\033[1ma", drawn)
        self.r.handle("a")
        self.assertTrue(self.r.path.endswith("setup.md"))
        self.r.handle("o")
        self.r.handle("esc")
        self.assertEqual(self.r.hints, {}, "another key cancels")

    def test_a_click_on_the_arrows_of_the_status_line(self):
        self.click("the setup")
        self.r.handle(("click", self.r.rows, 2))
        self.assertTrue(self.r.path.endswith("README.md"))
        self.r.handle(("click", self.r.rows, 4))
        self.assertTrue(self.r.path.endswith("setup.md"))


if __name__ == "__main__":
    unittest.main()
