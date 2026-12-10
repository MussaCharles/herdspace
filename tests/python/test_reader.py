"""hopen --read: the Markdown renderer, the images, and the keys of the reader."""
import base64
import os
import re
import shutil
import struct
import tempfile
import threading
import unittest
import zlib
from unittest import mock

import helpers  # noqa: F401  (puts lib/ on sys.path)
from hopen import images, markdown, reader

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def png(width, height):
    """A small valid PNG file of WIDTH x HEIGHT pixels."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    raw = b"".join(b"\0" + b"\0\0\0" * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def plain(text, width=60, **options):
    return markdown.render(text, width, color=False, **options).plain


class RenderTest(unittest.TestCase):
    def test_headings_go_to_the_contents(self):
        page = markdown.render("# Title\n\ntext\n\n## Part\n\nSetext\n------\n", 40, color=False)
        self.assertEqual([(level, title) for level, title, _ in page.headings], [(1, "Title"), (2, "Part"), (2, "Setext")])
        for _, title, line in page.headings:
            self.assertIn(title, page.plain[line])

    def test_inline_styles_keep_the_text(self):
        lines = plain("Some **bold**, *italic*, `code`, ~~gone~~, and a [link](http://x.org) \\*star\\*.")
        self.assertEqual(lines, ["Some bold, italic, code, gone, and a link *star*."])
        colored = markdown.render("**bold** `code`", 40).lines[0]
        self.assertIn(markdown.BOLD, colored)
        self.assertNotIn("\033[48;", colored)

    def test_inline_code_html_and_kbd_have_no_background_box(self):
        for text in ("`a/b.py`", "<code>a/b.py</code>", "<kbd>Ctrl</kbd>"):
            line = markdown.render(text, 40).lines[0]
            self.assertIn(markdown.ui.sgr(markdown.ORANGE), line)
            self.assertNotIn("\033[48;", line)

    def test_fenced_code_keeps_its_background_box(self):
        lines = markdown.render("```\nx = 1\n```", 40).lines
        self.assertTrue(any(markdown.bg(markdown.CODE_BG) in line for line in lines))

    def test_lists_nest_and_stay_tight(self):
        text = "- one\n- two\n  - nested\n- [x] done\n- [ ] open\n\n1. first\n2. second\n"
        self.assertEqual(plain(text), ["• one", "• two", "  • nested", "[x] done", "[ ] open", "", "1. first", "2. second"])

    def test_a_long_line_wraps_under_its_list_mark(self):
        lines = plain("- " + "word " * 20, width=30)
        self.assertTrue(lines[0].startswith("• word"))
        self.assertTrue(all(line.startswith("  word") for line in lines[1:]))

    def test_code_blocks_keep_their_spaces(self):
        lines = plain("```python\ndef f():\n    return 1\n```\n")
        self.assertEqual([line.rstrip() for line in lines], [" python", " def f():", "     return 1"])

    def test_tables_align_their_columns(self):
        lines = plain("| Key | Action |\n|-----|-------:|\n| q | quit |\n| `/` | search |\n")
        self.assertEqual(lines, ["Key │ Action", "────┼───────", "q   │   quit", "/   │ search"])

    def test_a_wide_table_fits_the_width(self):
        row = "| " + " | ".join(["a long cell with many words"] * 4) + " |"
        lines = plain(row + "\n|---|---|---|---|\n" + row + "\n", width=50)
        self.assertTrue(all(markdown.width_of(line) <= 50 for line in lines))

    def test_quotes_and_rules(self):
        self.assertEqual(plain("> a quote\n> more\n\n---\n", width=20), ["▎ a quote more", "", "─" * 20])

    def test_no_line_is_wider_than_the_page(self):
        for name in ("README.md", "docs/files.md", "docs/hopen.md", "CHANGELOG.md"):
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                page = markdown.render(f.read(), 72, os.path.join(ROOT, os.path.dirname(name)), color=False)
            for line in page.plain:
                self.assertLessEqual(markdown.width_of(line), 72, f"{name}: {line}")
            self.assertTrue(page.headings, name)

    def test_front_matter_and_comments_are_left_out(self):
        self.assertEqual(plain("---\ntitle: x\n---\n<!-- note -->\nText\n"), ["Text"])

    def test_html_is_text(self):
        self.assertEqual(plain("<p>Press <kbd>q</kbd> to quit.<br>Then go.</p>\n"), ["Press q to quit.", "Then go."])

    def test_a_file_cannot_send_terminal_codes(self):
        page = markdown.render("Text \x1b]52;c;eA==\x07 and &#27;[2J &#x9b;31m ![a&#27;b](x.png)\n", 60)
        for line in page.lines:
            self.assertNotIn("\x07", line)
            self.assertNotIn("\x9b", line)
            self.assertEqual(markdown.CODES.sub("", line).count("\x1b"), 0)

    def test_wide_characters_count_two_cells(self):
        self.assertEqual(markdown.width_of("日本"), 4)
        self.assertEqual(markdown.width_of("é"), 1)


class ImageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        with open(os.path.join(self.tmp, "pic.png"), "wb") as f:
            f.write(png(200, 100))

    def tearDown(self):
        for name in os.listdir(self.tmp):
            os.remove(os.path.join(self.tmp, name))
        os.rmdir(self.tmp)

    def test_size_and_box(self):
        self.assertEqual(images.size_of(os.path.join(self.tmp, "pic.png")), (200, 100))
        self.assertEqual(images.box((200, 100), 80, 30, (10, 20)), (20, 5))
        self.assertEqual(images.box((2000, 1000), 80, 30, (10, 20)), (80, 20))
        self.assertEqual(images.box((1000, 4000), 80, 10, (10, 20)), (5, 10))
        self.assertEqual(images.box((2000, 1000), 80, 30, (10, 20), px_width=400), (40, 10))
        self.assertIsNone(images.box(None, 80, 30, (10, 20)))

    def test_an_image_gets_its_rows(self):
        box = mock.Mock(return_value=(20, 5))
        page = markdown.render("Text\n\n![A picture](pic.png)\n\nMore\n", 60, self.tmp, box, color=False)
        self.assertEqual(len(page.images), 1)
        image = page.images[0]
        self.assertEqual((image.cols, image.rows, image.alt), (20, 5, "A picture"))
        self.assertEqual(page.plain[image.line:image.line + 5], [""] * 5)
        self.assertEqual(page.plain[image.line + 6], "More")

    def test_a_missing_or_remote_image_shows_its_name(self):
        lines = plain("![Gone](nope.png) ![Web](https://example.org/x.png)\n", image_box=lambda *a: (5, 5))
        self.assertEqual(lines, ["[image: Gone]", "[image: Web]"])

    def test_a_row_of_html_images_is_a_grid(self):
        cells = "".join(f'<td><img src="pic.png" alt="P{n}"><br><sub>Caption {n}</sub></td>' for n in range(4))
        page = markdown.render(f"<table>\n<tr>\n{cells}\n</tr>\n</table>\n", 60, self.tmp,
                               lambda path, width, px: (width, 3), color=False)
        self.assertEqual(len(page.images), 4)
        self.assertEqual(len({image.line for image in page.images}), 1)
        self.assertEqual([image.col for image in page.images], [0, 15, 30, 45])
        self.assertIn("Caption 0", page.plain[page.images[0].line + 3])
        self.assertIn("Caption 3", page.plain[page.images[0].line + 3])

    def test_placeholders_name_the_image_row_and_column(self):
        rows = images.rows_of(0x123456, 3, 2)
        for c in range(3):
            self.assertIn(images.PLACEHOLDER + images.DIACRITICS[1] + images.DIACRITICS[c], rows[1],
                          "each cell names its column, so a partial redraw keeps its place")
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[0].startswith("\033[38;2;18;52;86m"))
        self.assertEqual(rows[1].count(images.PLACEHOLDER), 3)
        self.assertIn(images.PLACEHOLDER + images.DIACRITICS[1] + images.DIACRITICS[0], rows[1])
        self.assertEqual(len(images.DIACRITICS), 297)

    def test_an_image_goes_to_the_terminal_once(self):
        sent = []
        term = images.Terminal(sent.append, self.tmp)
        first = term.image_id(os.path.join(self.tmp, "pic.png"), 20, 5)
        self.assertEqual(term.image_id(os.path.join(self.tmp, "pic.png"), 20, 5), first)
        self.assertEqual(len(sent), 1)
        self.assertIn(f"a=T,U=1,f=100,t=d,q=2,i={first},c=20,r=5", sent[0])
        term.clear()
        self.assertIn(f"a=d,d=I,q=2,i={first}", sent[-1])

    def test_a_large_image_goes_to_the_terminal_smaller(self):
        big = os.path.join(self.tmp, "big.png")
        with open(big, "wb") as f:
            f.write(png(2000, 1000))
        calls = []

        def run(command, **kwargs):
            calls.append(command)
            with open(command[-1], "wb") as f:
                f.write(png(200, 100))
        with mock.patch.object(images.shutil, "which", lambda name: "/bin/" + name if name == "magick" else None), \
                mock.patch.object(images.subprocess, "run", run):
            data = images.encoded(big, self.tmp, (200, 100))
            self.assertEqual(images.png_size(base64.standard_b64decode(data)), (200, 100))
            self.assertIn("200x100!", calls[0])
            images.encoded(big, self.tmp, (200, 100))
            self.assertEqual(len(calls), 1, "the small copy is kept")
            images.encoded(os.path.join(self.tmp, "pic.png"), self.tmp, (190, 100))
            self.assertEqual(len(calls), 1, "an image near its size goes as it is")

    def test_the_thread_prepares_the_wanted_images_first(self):
        for n in range(3):
            with open(os.path.join(self.tmp, f"p{n}.png"), "wb") as f:
                f.write(png(20, 10))
        done = []
        term = images.Terminal(lambda text: None, self.tmp, (10, 20))
        keys = [(os.path.join(self.tmp, f"p{n}.png"), 2, 1) for n in (2, 0, 1)]
        with mock.patch.object(images, "encoded", lambda path, cache, place: done.append(path) or b"AAAA"):
            woke = threading.Event()
            term.start(lambda kind: woke.set() if len(done) == 3 else None)
            self.assertIsNone(term.image_id(*keys[0], wait=False))
            term.want(keys)
            self.assertTrue(woke.wait(5))
        self.assertEqual(done, [key[0] for key in keys])
        self.assertTrue(all(term.is_ready(key) for key in keys))
        self.assertTrue(term.image_id(*keys[0], wait=False))

    def test_imagemagick_6_makes_the_copies_on_linux(self):
        def which(name):
            return "/usr/bin/convert" if name == "convert" else None
        with mock.patch("shutil.which", which):
            command = images.tool_command("in.jpg", "out.png", (400, 200))
            self.assertEqual(command, ["convert", "in.jpg[0]", "-resize", "400x200!", "out.png"])
            self.assertTrue(images.can_show(os.path.join(self.tmp, "missing.jpg")) is False)

    def test_a_format_with_no_converter_is_not_sent(self):
        path = os.path.join(self.tmp, "pic.jpg")
        with open(path, "wb") as f:
            f.write(b"\xff\xd8\xff\xe0\0\x10JFIF\0\1\1\0\0\1\0\1\0\0\xff\xc0\0\x11\x08\0\x40\0\x80\x03\1\x22\0\2\x11\1\3\x11\1")
        self.assertEqual(images.size_of(path), (128, 64))
        with mock.patch.object(images.shutil, "which", lambda name: None):
            self.assertIsNone(images.Terminal(lambda text: None, self.tmp).image_id(path, 10, 3))
            self.assertFalse(images.can_show(path))
            self.assertTrue(images.can_show(os.path.join(self.tmp, "pic.png")))


class ReaderTest(unittest.TestCase):
    def setUp(self):
        # These tests check the rows of the text, so they have no header. HeaderTest has one.
        env = mock.patch.dict(os.environ, {"HOPEN_BREADCRUMBS": "off"})
        env.start()
        self.addCleanup(env.stop)

    def reader(self, text, rows=20, cols=80, **options):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        with open(os.path.join(tmp, "doc.md"), "w") as f:
            f.write(text)
        r = reader.Reader(os.path.join(tmp, "doc.md"), tmp, **options)
        r.load()
        size = mock.patch.object(reader, "terminal_size", lambda fd: (rows, cols, None))
        size.start()
        self.addCleanup(size.stop)
        r.layout()
        return r

    def test_the_help_box(self):
        for key in ("f1", "?"):
            r = self.reader("# A\n\ntext\n")
            r.handle(key)
            self.assertTrue(r.helping)
            self.assertIn("this help", re.sub(r"\033\[[0-9;?]*[A-Za-z]", "", r.help_over()))
            r.handle("j")
            self.assertFalse(r.helping)

    def again(self, r):
        """A new reader of the same file, with the same home."""
        new = reader.Reader(r.path, r.home)
        new.load()
        new.layout()
        return new

    def test_the_keys_of_the_terminal(self):
        self.assertEqual(reader.keys_of(b"jk\x1b[A\x1b[6~\x1bOB\x1b"), ["j", "k", "up", "pgdn", "down", "esc"])
        self.assertEqual(reader.keys_of(b"\x1b[<64;5;5M\x1b[<65;5;5M\x1b[<0;3;7M"),
                         [("wheel", -3), ("wheel", 3), ("click", 7, 3)])
        self.assertEqual(reader.keys_of(b"\x1b[<32;9;2M\x1b[<0;9;2m"), [("drag", 2, 9), ("release", 2, 9)])
        self.assertEqual(reader.keys_of(b"\x1b_Gi=31;OK\x1b\\\x1b[?62;22cq"), ["q"])

    def test_search_finds_and_marks(self):
        found = reader.find(["Alpha beta", "no", "BETA"], "beta")
        self.assertEqual(found, [(0, 6, 10), (2, 0, 4)])
        self.assertEqual(reader.find(["Beta beta"], "Beta"), [(0, 0, 4)])
        line = "\033[1mAlpha\033[0m beta"
        self.assertEqual(markdown.CODES.sub("", reader.mark(line, [(6, 10)])), "Alpha beta")
        self.assertIn(reader.MATCH + "beta" + reader.NO_MATCH, reader.mark(line, [(6, 10)]))

    def test_moves(self):
        text = "\n\n".join(f"## Part {n}\n\n" + "line\n\n" * 10 for n in range(5))
        r = self.reader(text)
        r.handle("G")
        self.assertEqual(r.top, r.bottom())
        r.handle("g")
        self.assertEqual(r.top, 0)
        r.handle("]")
        self.assertEqual(r.top, r.page.headings[1][2] - 1)
        r.handle("[")
        self.assertEqual(r.top, 0)
        r.handle(" ")
        self.assertEqual(r.top, r.height - 2)
        r.handle(("wheel", -3))
        while r.moving():
            r.step()
        self.assertEqual(r.top, r.height - 5)
        self.assertFalse(r.handle("q"))

    def test_the_wheel_glides_in_even_frames(self):
        text = "".join(f"line {n}\n\n" for n in range(200))
        r = self.reader(text)
        for _ in range(10):
            r.handle(("wheel", 3))
        self.assertEqual(r.top, 0, "the wheel moves the text in the frames, not at once")
        steps, top = [], r.top
        while r.moving():
            r.step()
            steps.append(r.top - top)
            top = r.top
        self.assertEqual(r.top, 30)
        self.assertEqual(steps, sorted(steps, reverse=True), "the steps get smaller")
        self.assertEqual(steps[-1], 1, "the last step is one row")
        r.handle(("wheel", 3))
        r.step()
        r.handle("j")
        self.assertFalse(r.moving(), "a key stops the glide")
        r.handle(("wheel", -9999))
        while r.moving():
            r.step()
        self.assertEqual(r.top, 0)

    def test_a_moving_frame_sends_one_new_image(self):
        text = "".join(f"![p{n}](p{n}.png)\n\n" for n in range(4)) + "line\n\n" * 50
        r = self.reader(text)
        for n in range(4):
            with open(os.path.join(r.folder, f"p{n}.png"), "wb") as f:
                f.write(png(20, 10))
        r.show_images = True
        r.image_box = lambda path, width, px: (4, 2)
        r.layout()
        r.write = r.term.write = lambda text: None
        r.term.notify = lambda kind: None
        for image in r.page.images:
            key = (image.path, image.cols, image.rows)
            r.term.ready[key] = b"AAAA"
        r.target = 20
        r.draw()
        self.assertEqual(len(r.term.sent), 1, "a frame of a scroll sends one image")
        r.target = None
        r.draw()
        self.assertEqual(len(r.term.sent), 4, "a still frame sends the rest")

    def test_the_contents(self):
        text = "# A\n\n" + "x\n\n" * 30 + "## B\n\ny\n"
        wide = self.reader(text, cols=140)
        self.assertGreater(wide.side, 0)
        narrow = self.reader(text, cols=80)
        self.assertEqual(narrow.side, 0)
        narrow.handle("t")
        self.assertGreater(narrow.side, 0)
        narrow.handle("\t")
        self.assertEqual(narrow.focus, "toc")
        narrow.handle("j")
        narrow.handle("\r")
        self.assertEqual(narrow.focus, "text")
        self.assertEqual(narrow.top, min(narrow.page.headings[1][2] - 1, narrow.bottom()))

    def test_the_text_fills_the_window(self):
        text = "# A\n\n" + "word " * 200 + "\n"
        r = self.reader(text, cols=200)
        self.assertEqual(r.left + r.width, 198)
        self.assertGreater(max(markdown.width_of(line) for line in r.page.plain), 150)
        r.handle("w")
        self.assertEqual(r.width, reader.TEXT_WIDTH)
        self.assertTrue(self.again(r).narrow, "w is kept for the next file")

    def test_the_contents_change_their_width(self):
        text = "# A\n\nx\n\n## B\n\ny\n"
        r = self.reader(text, cols=120)
        before = r.side
        r.handle(">")
        self.assertEqual(r.side, before + reader.SIDE_STEP)
        r.handle("<")
        r.handle("<")
        self.assertEqual(r.side, before - reader.SIDE_STEP)
        for _ in range(20):
            r.handle("<")
        self.assertEqual(r.side, reader.SIDE_MIN)
        self.assertEqual(self.again(r).side, reader.SIDE_MIN, "the width is kept for the next file")

    def test_drag_the_line_beside_the_contents(self):
        r = self.reader("# A\n\nx\n\n## B\n\ny\n", cols=120)
        r.handle(("click", 5, r.side + 2))
        r.handle(("drag", 5, 40))
        r.handle(("release", 5, 40))
        self.assertEqual(r.side, 38)
        self.assertFalse(r.dragging)
        r.handle(("drag", 5, 60))
        self.assertEqual(r.side, 38, "a drag with no click on the line does nothing")

    def test_the_contents_show_a_title_and_cut_long_headings(self):
        text = "# Title\n\n## " + "long " * 20 + "\n\nx\n"
        r = self.reader(text, cols=120)
        rows = [markdown.CODES.sub("", r.side_line(y, 0, 0)) for y in range(4)]
        self.assertTrue(rows[0].startswith(" CONTENTS"))
        self.assertTrue(rows[0].endswith("1/2"))
        self.assertTrue(markdown.CODES.sub("", r.side_line(r.height - 1, 0, 0)).endswith(reader.HIDE))
        self.assertTrue(rows[2].startswith("▌"), "the current heading has a bar")
        self.assertTrue(rows[3].endswith("…"))
        self.assertLessEqual(markdown.width_of(rows[3]), r.side)

    def test_arrows_hide_and_show_the_contents(self):
        r = self.reader("# A\n\nx\n\n## B\n\ny\n", cols=120)
        self.assertTrue(r.side)
        r.handle(("click", r.height, r.side))
        self.assertEqual(r.side, 0, "the arrow at the bottom of the contents hides them")
        r.handle(("click", r.height, 1))
        self.assertTrue(r.side, "the arrow at the bottom left shows them again")

    def test_j_and_k_move_in_the_contents_and_the_text_follows(self):
        text = "".join(f"## Part {n}\n\n" + "line\n\n" * 30 for n in range(5))
        r = self.reader(text, cols=120)
        r.handle("h")
        self.assertEqual(r.focus, "toc")
        r.handle("j")
        r.handle("j")
        self.assertEqual(r.selected, 2)
        self.assertEqual(r.top, r.page.headings[2][2] - 1)
        r.handle("k")
        self.assertEqual(r.top, r.page.headings[1][2] - 1)
        r.handle("l")
        self.assertEqual(r.focus, "text")
        r.handle(("click", 1 + reader.SIDE_ROWS + 3, 4))
        self.assertEqual((r.focus, r.selected), ("toc", 3), "a click on a heading gives the contents the keys")
        r.handle("j")
        self.assertEqual(r.selected, 4)

    def test_h_opens_hidden_contents(self):
        r = self.reader("# A\n\nx\n\n## B\n\ny\n", cols=120)
        r.handle("t")
        self.assertEqual(r.side, 0)
        r.handle("h")
        self.assertTrue(r.side)
        self.assertEqual(r.focus, "toc")

    def test_a_mermaid_diagram_is_a_picture_or_its_source(self):
        text = "# A\n\n```mermaid\ngraph TD\n  A --> B\n```\n"
        r = self.reader(text, cols=120)
        r.show_images = True
        jobs = []
        r.term.job = jobs.append
        r.image_box = lambda path, width, px: (10, 4)
        with mock.patch.object(reader.shutil, "which", lambda name: None):
            r.layout()
        self.assertIn("graph TD", "\n".join(r.page.plain))
        self.assertTrue(any("Run herdspace add mermaid-cli" in line for line in r.page.plain))
        with mock.patch.object(reader.shutil, "which", lambda name: "/bin/mmdc"):
            r.layout()
            r.layout()
        self.assertEqual(len(jobs), 1, "one drawing per diagram")
        self.assertTrue(any("Drawing the diagram" in line for line in r.page.plain))

        def fake_mmdc(command, **kwargs):
            with open(command[command.index("-o") + 1], "wb") as f:
                f.write(png(200, 100))
        with mock.patch.object(reader.subprocess, "run", fake_mmdc):
            jobs[0]()
        with mock.patch.object(reader.shutil, "which", lambda name: "/bin/mmdc"):
            r.layout()
        self.assertEqual(len(r.page.images), 1)
        self.assertNotIn("graph TD", "\n".join(r.page.plain))
        self.assertEqual(r.page.images[0].alt, "Mermaid diagram")

    def test_a_mermaid_diagram_follows_the_mode(self):
        text = "```mermaid\ngraph TD\n  A --> B\n```\n"
        r = self.reader(text, cols=120)
        r.show_images = True
        r.image_box = lambda path, width, px: (10, 4)
        commands = []

        def fake_mmdc(command, **kwargs):
            commands.append(command)
            with open(command[command.index("-o") + 1], "wb") as f:
                f.write(png(200, 100))
        pictures = {}
        for look in ("dark", "light", "auto"):
            jobs = []
            r.term.job = jobs.append
            with mock.patch.object(reader.mode, "current", lambda home, look=look: look), \
                    mock.patch.object(reader.shutil, "which", lambda name: "/bin/mmdc"):
                r.layout()
                self.assertEqual(len(jobs), 1, f"{look}: a new picture for each mode")
                with mock.patch.object(reader.subprocess, "run", fake_mmdc):
                    jobs[0]()
                r.layout()
            pictures[look] = r.page.images[0].path
        self.assertEqual(commands[0][commands[0].index("-t") + 1:commands[0].index("-t") + 4], ["dark", "-b", "transparent"])
        self.assertEqual(commands[1][commands[1].index("-t") + 1:commands[1].index("-t") + 4], ["default", "-b", "transparent"])
        self.assertEqual(commands[2][commands[2].index("-t") + 1:commands[2].index("-t") + 4], ["default", "-b", "white"])
        self.assertEqual(len(set(pictures.values())), 3, "each mode has its own picture")

    def test_a_failed_diagram_is_not_drawn_again(self):
        text = "```mermaid\nnot a diagram\n```\n"
        r = self.reader(text)
        r.show_images = True
        jobs = []
        r.term.job = jobs.append

        def fail(command, **kwargs):
            raise reader.subprocess.CalledProcessError(1, command)
        with mock.patch.object(reader.shutil, "which", lambda name: "/bin/mmdc"):
            r.layout()
            with mock.patch.object(reader.subprocess, "run", fail):
                jobs[0]()
            r.layout()
        self.assertEqual(len(jobs), 1)
        self.assertTrue(any("mmdc could not draw" in line for line in r.page.plain))
        self.assertEqual([n for n in os.listdir(os.path.join(r.state_dir, "diagrams")) if not n.endswith(".failed")], [])

    def test_images_near_the_screen_go_first(self):
        text = "".join(f"![p{n}](p{n}.png)\n\n" + "line\n\n" * 30 for n in range(4))
        r = self.reader(text)
        for n in range(4):
            with open(os.path.join(r.folder, f"p{n}.png"), "wb") as f:
                f.write(png(20, 10))
        r.show_images = True
        r.image_box = lambda path, width, px: (4, 2)
        r.layout()
        r.go_line(r.page.images[2].line)
        order = [os.path.basename(key[0]) for _, key in r.near()]
        self.assertEqual(order[:2], ["p2.png", "p3.png"], "the image on the screen, then the next one below")

    def test_plus_and_minus_change_the_size_of_the_images(self):
        text = "![d](d.png)\n\n" + "line\n\n" * 40
        r = self.reader(text, rows=20, cols=100)
        with open(os.path.join(r.folder, "d.png"), "wb") as f:
            f.write(png(400, 800))  # A tall diagram: the height limit makes it small.
        r.show_images = True
        r.write = lambda text: None
        r.layout()
        small = (r.page.images[0].cols, r.page.images[0].rows)
        self.assertEqual(small[1], int(19 * reader.IMAGE_SHARE), "at 100%, at most 60% of the screen")
        r.handle("+")
        r.handle("+")
        big = (r.page.images[0].cols, r.page.images[0].rows)
        self.assertEqual(r.zoom, 2)
        self.assertGreater(big[1], 19, "at 200%, a tall diagram is taller than the screen")
        self.assertAlmostEqual(big[0] / big[1], small[0] / small[1], delta=0.1, msg="the shape stays")
        self.assertIn("Images at 200%", r.message)
        self.assertEqual(self.again(r).zoom, 2, "the size is kept for the next start")
        for _ in range(10):
            r.handle("-")
        self.assertEqual(r.zoom, reader.ZOOMS[0])
        self.assertIn("smallest", r.message)
        r.handle("=")
        self.assertEqual(r.zoom, reader.ZOOMS[1], "= works as +, with no Shift")

    def test_a_huge_image_keeps_its_shape(self):
        cols, rows = images.box((100, 10000), 80, 10000, (10, 20))
        self.assertEqual(rows, len(images.DIACRITICS))
        self.assertLess(cols, 80)

    def test_a_click_on_a_heading_goes_there(self):
        text = "# A\n\n" + "x\n\n" * 40 + "## B\n\ny\n" + "z\n\n" * 40
        r = self.reader(text, cols=120)
        r.handle(("click", 1 + reader.SIDE_ROWS + 1, 3))
        self.assertEqual(r.top, r.page.headings[1][2] - 1)

    def test_a_source_line_finds_its_heading(self):
        text = "# A\n\n```\n# not a heading\n```\n\n## B\n\ntext\n\n## B\n\nmore\n"
        heads = markdown.render(text, 60).headings
        self.assertEqual(reader.heading_at(text, 4, heads), 0)
        self.assertEqual(reader.heading_at(text, 9, heads), 1)
        self.assertEqual(reader.heading_at(text, 13, heads), 2)

    def test_line_and_search_set_the_start(self):
        text = "# A\n\n" + "x\n\n" * 40 + "## B\n\nfind me\n\n" + "z\n\n" * 40
        r = self.reader(text, line="84", query="find")
        r.go_place()
        self.assertEqual(len(r.matches), 1)
        self.assertLessEqual(r.top, r.matches[0][0])
        self.assertGreaterEqual(r.top, r.page.headings[1][2] - 1)

    def test_the_place_is_kept_for_the_next_time(self):
        text = "# A\n\n" + "x\n\n" * 40 + "## B\n\n" + "z\n\n" * 40
        r = self.reader(text)
        r.handle("]")
        r.scroll(2)
        r.keep_place()
        again = self.again(r)
        again.go_place()
        self.assertEqual(again.top, r.top)

    def test_a_space_after_code_has_no_color(self):
        line = markdown.render("a `code` b", 40).lines[0]
        self.assertIn("code" + markdown.RESET + " b", line)

    def test_a_pipe_gets_the_text(self):
        lines = []
        with mock.patch.dict(os.environ, {"COLUMNS": "40", "NO_COLOR": "1"}):
            reader.print_page(os.path.join(ROOT, "docs", "layout.md"), lines.append)
        self.assertEqual(lines[0], "# Panes and layout\n")
        self.assertNotIn("\033", "".join(lines))

    def test_images_need_a_terminal_that_shows_them(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertFalse(reader.images_wanted("auto", False))
            self.assertTrue(reader.images_wanted("auto", True))
            self.assertFalse(reader.images_wanted("off", True))
        with mock.patch.dict(os.environ, {"HERDR_ENV": "1"}, clear=True):
            self.assertTrue(reader.images_wanted("auto", False))


if __name__ == "__main__":
    unittest.main()
