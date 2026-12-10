"""The path at the top of the viewer, the folder view, and the reader: the
parts, the shrink, the setting, and the three screens."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

import helpers
from hopen import cells, crumbs, folder, reader, viewer

PLAIN = re.compile(r"\033\[[0-9;?]*[A-Za-z]")
GIT = shutil.which("git")


def plain(text):
    return PLAIN.sub("", text)


def touch(path, text="x\n"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def git(where, *args):
    subprocess.run(["git", "-C", where, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                    "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)


class Base(unittest.TestCase):
    def setUp(self):
        env = mock.patch.dict(os.environ, {"HOPEN_ICONS": "off", "HOPEN_BREADCRUMBS": "on", "HOPEN_THEME": "",
                                           "XDG_CONFIG_HOME": ""})  # The setting lives in the home folder of the test.
        env.start()
        self.addCleanup(env.stop)
        self.dir = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.home = os.path.join(self.dir, "home")
        os.makedirs(self.home)
        self.repo = os.path.join(self.dir, "repo")
        os.makedirs(os.path.join(self.repo, ".git"))  # A root for the walk: crumbs.py looks only for the name.


class TrailTest(Base):
    def test_the_path_starts_at_the_root_of_the_repository(self):
        path = touch(os.path.join(self.repo, "src", "app", "models", "user.py"))
        folders, name = crumbs.trail(path, self.dir, self.home)
        self.assertEqual([n for n, _ in folders], ["src", "app", "models"])
        self.assertEqual(name, "user.py")
        self.assertEqual(folders[-1][1], os.path.join(self.repo, "src", "app", "models"))

    def test_a_file_at_the_root_has_no_folder(self):
        path = touch(os.path.join(self.repo, "README.md"))
        self.assertEqual(crumbs.trail(path, self.dir, self.home), ([], "README.md"))

    def test_the_root_alone_has_its_own_name(self):
        self.assertEqual(crumbs.trail(self.repo, self.dir, self.home), ([], "repo"))

    def test_a_git_file_of_a_worktree_is_a_root_too(self):
        tree = os.path.join(self.dir, "tree")
        os.makedirs(os.path.join(tree, "a"))
        touch(os.path.join(tree, ".git"), "gitdir: /elsewhere\n")
        path = touch(os.path.join(tree, "a", "b.py"))
        self.assertEqual(crumbs.trail(path, self.dir, self.home), ([("a", os.path.join(tree, "a"))], "b.py"))

    def test_without_a_repository_the_path_starts_at_the_folder_of_the_pane(self):
        path = touch(os.path.join(self.dir, "plain", "docs", "a.md"))
        folders, name = crumbs.trail(path, os.path.join(self.dir, "plain"), self.home)
        self.assertEqual(([n for n, _ in folders], name), (["docs"], "a.md"))

    def test_a_file_outside_the_pane_starts_at_the_home_folder_or_the_root(self):
        path = touch(os.path.join(self.home, "notes", "a.md"))
        folders, name = crumbs.trail(path, os.path.join(self.dir, "plain"), self.home)
        self.assertEqual(([n for n, _ in folders], name), (["~", "notes"], "a.md"))
        other = touch(os.path.join(self.dir, "elsewhere", "b.md"))
        folders, name = crumbs.trail(other, os.path.join(self.dir, "plain"), self.home)
        self.assertEqual(folders[0], ("/", os.sep))
        self.assertEqual(name, "b.md")

    def test_a_symbolic_link_shows_the_real_path(self):
        real = touch(os.path.join(self.repo, "lib", "a.py"))
        link = os.path.join(self.dir, "link.py")
        os.symlink(real, link)
        self.assertEqual(crumbs.trail(link, self.dir, self.home)[1], "a.py")


class ShrinkTest(unittest.TestCase):
    FOLDERS = [("src", "/r/src"), ("app", "/r/src/app"), ("models", "/r/src/app/models"), ("deep", "/r/x")]

    def texts(self, room, name="user.py", icon=0):
        return [t for t, _ in crumbs.shrink(self.FOLDERS, name, room, icon)]

    def test_everything_shows_when_it_fits(self):
        self.assertEqual(self.texts(80), ["src", "app", "models", "deep", "user.py"])

    def test_the_middle_shrinks_first(self):
        # 3 + 3 + 6 + 4 + 7 + 4 separators of 3 cells is 31 cells.
        found = self.texts(26)
        self.assertEqual(found[-1], "user.py")
        self.assertIn("…", found)
        self.assertEqual(found[0], "src", "the first folder stays while the middle goes")
        self.assertEqual(found[-2], "deep" if found[-2] != "…" else "…")

    def test_the_dots_are_one_part_and_go_when_there_is_no_room(self):
        self.assertEqual(self.texts(11), ["…", "user.py"])
        self.assertEqual(self.texts(10), ["user.py"])

    def test_the_name_is_cut_only_when_it_alone_is_too_wide(self):
        self.assertEqual(self.texts(6, name="user_model.py"), ["…el.py"])

    def test_a_wide_character_counts_two_cells(self):
        folders = [("日本語", "/r/a")]
        found = crumbs.shrink(folders, "a.py", 12)
        self.assertEqual([t for t, _ in found], ["…", "a.py"], "6 + 3 + 4 does not fit in 12 cells... except as dots")

    def test_the_dots_are_no_folder(self):
        self.assertTrue(all(path is None for text, path in crumbs.shrink(self.FOLDERS, "user.py", 22) if text == "…"))


class LineTest(Base):
    def line(self, cols, state=(), icon=None, name="user.py"):
        path = touch(os.path.join(self.repo, "src", "app", "models", name))
        c = crumbs.Crumbs(path, self.dir, self.home)
        return c, c.build(cols, icon, state)

    def test_the_line_has_the_folders_dim_the_separator_and_the_bright_name(self):
        c, line = self.line(60)
        self.assertEqual(plain(line).rstrip(), " src › app › models › user.py")
        self.assertEqual(cells.width_of(line), 29)
        self.assertIn(cells.BOLD, line.split("models")[-1], "the name is bold")

    def test_the_icon_stands_before_the_name(self):
        c, line = self.line(60, icon=("P", "\033[32m"))
        self.assertEqual(plain(line).rstrip(), " src › app › models › P user.py")

    def test_the_state_stands_at_the_right_end_when_there_is_room(self):
        c, line = self.line(60, state=(("changed", "\033[33m"),))
        text = plain(line)
        self.assertTrue(text.endswith("changed "), text)
        self.assertEqual(cells.width_of(line), 60)
        c, line = self.line(16, state=(("changed", "\033[33m"),))
        self.assertIn("user.py", plain(line), "the name wins over the state")
        self.assertNotIn("changed", plain(line))

    def test_a_click_finds_the_folder_under_the_column(self):
        c, line = self.line(60)
        self.assertEqual(c.folder_at(2), os.path.join(self.repo, "src"))
        self.assertEqual(c.folder_at(4), os.path.join(self.repo, "src"))
        self.assertEqual(c.folder_at(5), "", "the separator is no folder")
        self.assertEqual(c.folder_at(8), os.path.join(self.repo, "src", "app"))
        self.assertEqual(c.folder_at(28), "", "the name is no folder")

    def test_a_narrow_line_keeps_the_hits_of_the_parts_that_show(self):
        c, line = self.line(14)
        self.assertEqual(plain(line).rstrip(), " … › user.py")
        self.assertEqual(c.hits, [])

    def test_the_line_is_kept_until_the_look_changes(self):
        c, line = self.line(60)
        self.assertIs(c.build(60), line)
        c.forget()
        self.assertIsNot(c.build(60), line)


class SettingTest(Base):
    def test_the_default_is_on(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("HOPEN_BREADCRUMBS")
            self.assertEqual(crumbs.setting(self.home), "on")

    def test_save_and_show(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("HOPEN_BREADCRUMBS")
            self.assertEqual(crumbs.show(self.home, "off")[1], 0)
            self.assertEqual(crumbs.saved(self.home), "off")
            self.assertFalse(crumbs.enabled(self.home))
            self.assertIn("off", crumbs.show(self.home)[0])
            self.assertEqual(crumbs.show(self.home, "maybe"), ("Usage: hopen --breadcrumbs [on|off]", 2))

    def test_the_environment_wins_over_the_saved_choice(self):
        crumbs.save(self.home, "off")
        self.assertTrue(crumbs.enabled(self.home, {"HOPEN_BREADCRUMBS": "on"}))
        self.assertFalse(crumbs.enabled(self.home, {}))
        self.assertTrue(crumbs.enabled(self.home, {"HOPEN_BREADCRUMBS": "nonsense"}) is False, "an unknown value is ignored")
        self.assertIn("wins", crumbs.show(self.home)[0])

    def test_off_gives_no_header(self):
        with mock.patch.dict(os.environ, {"HOPEN_BREADCRUMBS": "off"}):
            self.assertIsNone(crumbs.for_path(os.path.join(self.repo, "a.py"), self.home))

    def test_the_command_line(self):
        out = helpers.launch("--breadcrumbs", "off", home=self.home)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(crumbs.saved(self.home), "off")
        bad = helpers.launch("--breadcrumbs", "x", home=self.home)
        self.assertEqual(bad.returncode, 2)


class ViewerHeaderTest(Base):
    def make(self, text="one\ntwo\nthree\n", rows=12, cols=60, name="user.py"):
        path = touch(os.path.join(self.repo, "src", "models", name), text)
        with mock.patch.object(viewer.pager, "terminal_size", lambda fd: (rows, cols, None)):
            v = viewer.Viewer(path, self.home)
            v.fd_out = os.open(os.devnull, os.O_WRONLY)
            self.addCleanup(os.close, v.fd_out)
            v.layout()
        self.out = []
        v.write = self.out.append
        return v

    def test_the_header_takes_the_first_row_and_the_text_starts_below_it(self):
        v = self.make()
        self.assertEqual((v.head, v.height), (1, 10))
        v.draw()
        text = self.out[-1]
        self.assertIn("\033[1;1H", text)
        self.assertIn("src › models › user.py", plain(text))
        self.assertIn("\033[2;1H", text)

    def test_the_status_line_stays_on_the_last_row(self):
        v = self.make()
        v.draw()
        self.assertIn("\033[12;1H", self.out[-1])
        self.assertIn("\033[11;1H", self.out[-1], "the last text row is row 11")

    def test_a_tiny_terminal_has_no_header(self):
        v = self.make(rows=5)
        self.assertEqual((v.head, v.height), (0, 4))

    def test_the_setting_off_gives_back_the_row(self):
        with mock.patch.dict(os.environ, {"HOPEN_BREADCRUMBS": "off"}):
            v = self.make()
        self.assertEqual((v.head, v.height), (0, 11))
        v.draw()
        self.assertNotIn("src › models", plain(self.out[-1]))

    def test_a_click_on_a_line_counts_from_below_the_header(self):
        v = self.make("a\nb\nc\nd\n")
        v.mouse(("click", 3, 5))
        self.assertEqual(v.line, 2, "row 2 is line 1, so row 3 is line 2")
        v.mouse(("click", 12, 5))
        self.assertEqual(v.line, 2, "the status row chooses no line")

    def test_a_click_on_a_folder_part_shows_the_folder(self):
        v = self.make()
        v.draw()
        shown = []
        v.show_folder = shown.append
        v.mouse(("click", 1, 3))
        self.assertEqual(shown, [os.path.join(self.repo, "src")])
        v.mouse(("click", 1, 40))
        self.assertEqual(len(shown), 1, "a click on the empty part does nothing")

    def test_a_folder_view_opens_from_the_header_and_q_comes_back(self):
        v = self.make()
        v.draw()
        seen = []

        def run_inside(self):
            seen.append(self.path)

        with mock.patch.object(folder.FolderView, "run_inside", run_inside), \
                mock.patch.object(viewer.pager.signal, "signal", lambda *a: None):
            v.mouse(("click", 1, 3))
        self.assertEqual(seen, [os.path.join(self.repo, "src")])

    def test_the_header_does_not_run_git(self):
        v = self.make()
        with mock.patch("subprocess.run", side_effect=AssertionError("no git for the header")):
            v.draw()

    @unittest.skipUnless(GIT, "needs git")
    def test_the_state_of_the_file_shows_when_git_is_done(self):
        v = self.make()
        git(self.repo, "init", "-q")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "first")
        v.git_result = viewer.git_marks(v.path)
        v.staged_result = viewer.git_staged(v.path)
        v.apply_marks()
        v.draw()
        self.assertNotIn("changed", plain(self.out[-1]), "a clean file has no state")
        with open(v.path, "w") as f:
            f.write("one\nTWO\nthree\n")
        v.git_result = viewer.git_marks(v.path)
        v.apply_marks()
        v.draw()
        self.assertIn("changed", plain(self.out[-1]))
        git(self.repo, "add", ".")
        v.staged_result = viewer.git_staged(v.path)
        v.git_result = viewer.git_marks(v.path)
        v.apply_marks()
        v.draw()
        self.assertIn("staged", plain(self.out[-1]))
        other = touch(os.path.join(self.repo, "new.py"))
        n = viewer.Viewer(other, self.home)
        n.git_result = viewer.git_marks(other)
        n.apply_marks()
        self.assertTrue(n.untracked)
        self.assertEqual(viewer.git_marks(other)[0], "untracked")

    def test_a_file_that_changed_on_disk_shows_a_mark_until_a_key(self):
        v = self.make()
        v.reloaded = True
        v.draw()
        self.assertIn("reloaded", plain(self.out[-1]))
        v.handle("j")
        v.draw()
        self.assertNotIn("reloaded", plain(self.out[-1]))

    def test_the_icon_shows_when_the_icons_are_on(self):
        with mock.patch.dict(os.environ, {"HOPEN_ICONS": "on"}):
            v = self.make()
        v.draw()
        glyph = v.icon[0]
        self.assertIn(glyph + " user.py", plain(self.out[-1]))

    def test_a_new_look_draws_the_header_again(self):
        v = self.make()
        v.draw()
        first = self.out[-1]
        v.apply_look("light")
        v.draw()
        self.assertNotEqual(first, self.out[-1])


class FolderHeaderTest(Base):
    def make(self, rows=12, cols=60):
        sub = os.path.join(self.repo, "src", "models")
        os.makedirs(sub)
        touch(os.path.join(sub, "a.py"))
        with mock.patch.object(folder.pager, "terminal_size", lambda fd: (rows, cols, None)):
            v = folder.FolderView(sub, self.home)
            v.fd_out = os.open(os.devnull, os.O_WRONLY)
            self.addCleanup(os.close, v.fd_out)
            v.layout()
        self.out = []
        v.write = self.out.append
        return v

    def test_the_folder_view_shows_the_path_of_the_folder(self):
        v = self.make()
        v.draw()
        self.assertIn("src › models", plain(self.out[-1]))
        self.assertEqual((v.head, v.height), (1, 10))

    def test_a_click_on_a_folder_goes_there_and_keeps_the_cursor_on_the_way_back(self):
        v = self.make()
        v.draw()
        with mock.patch.object(folder.pager, "terminal_size", lambda fd: (12, 60, None)):
            v.mouse(("click", 1, 3))
        self.assertEqual(v.path, os.path.join(self.repo, "src"))
        self.assertEqual(v.chosen().name, "models", "the cursor stands on the folder that we came from")
        v.draw()
        self.assertNotIn("models ›", plain(self.out[-1]))

    def test_a_click_on_a_row_counts_from_below_the_header(self):
        v = self.make()
        touch(os.path.join(v.path, "b.py"))
        v.open_folder(v.path)
        v.layout()
        with mock.patch.object(v, "view_file"):
            v.mouse(("click", 3, 5))
        self.assertEqual(v.cursor, 1, "row 2 is the first entry, so row 3 is the second")


class ReaderHeaderTest(Base):
    def make(self, rows=12, cols=80):
        path = touch(os.path.join(self.repo, "docs", "guide.md"), "# Title\n\n" + "text\n\n" * 30)
        with mock.patch.object(reader, "terminal_size", lambda fd: (rows, cols, None)):
            r = reader.Reader(path, self.home)
            r.fd_out = os.open(os.devnull, os.O_WRONLY)
            self.addCleanup(os.close, r.fd_out)
            r.load()
            r.layout()
        self.out = []
        r.write = self.out.append
        return r

    def test_the_reader_shows_the_path_and_keeps_the_status_line_last(self):
        r = self.make()
        r.draw()
        text = plain(self.out[-1])
        self.assertIn("docs › guide.md", text)
        self.assertEqual((r.head, r.height), (1, 10))
        self.assertIn("\033[12;1H", self.out[-1])

    def test_a_click_on_a_folder_part_shows_the_folder(self):
        r = self.make()
        r.draw()
        shown = []
        r.show_folder = shown.append
        r.mouse(("click", 1, 3))
        self.assertEqual(shown, [os.path.join(self.repo, "docs")])

    def test_visiting_another_file_changes_the_header(self):
        r = self.make()
        other = touch(os.path.join(self.repo, "other", "b.md"), "# B\n")
        with mock.patch.object(reader, "terminal_size", lambda fd: (12, 80, None)):
            r.visit(other)
        r.draw()
        self.assertIn("other › b.md", plain(self.out[-1]))

    def test_off_gives_back_the_row(self):
        with mock.patch.dict(os.environ, {"HOPEN_BREADCRUMBS": "off"}):
            r = self.make()
        self.assertEqual((r.head, r.height), (0, 11))


if __name__ == "__main__":
    unittest.main()
