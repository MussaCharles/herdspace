"""hopen --read: the Markdown renderer, the images, and the keys of the reader."""
import os
import struct
import tempfile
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
        self.assertIn(markdown.bg(markdown.CODE_BG), colored)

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
    def reader(self, text, rows=20, cols=80):
        tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: (os.remove(os.path.join(tmp, "doc.md")), os.rmdir(tmp)))
        with open(os.path.join(tmp, "doc.md"), "w") as f:
            f.write(text)
        r = reader.Reader(os.path.join(tmp, "doc.md"), tmp)
        r.load()
        with mock.patch.object(reader, "terminal_size", lambda fd: (rows, cols, None)):
            r.layout()
        return r

    def test_the_keys_of_the_terminal(self):
        self.assertEqual(reader.keys_of(b"jk\x1b[A\x1b[6~\x1bOB\x1b"), ["j", "k", "up", "pgdn", "down", "esc"])
        self.assertEqual(reader.keys_of(b"\x1b[<64;5;5M\x1b[<65;5;5M\x1b[<0;3;7M"),
                         [("wheel", -3), ("wheel", 3), ("click", 7, 3)])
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
        self.assertEqual(r.top, r.height - 5)
        self.assertFalse(r.handle("q"))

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
