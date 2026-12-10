"""hopen --tree-here and hopen --tree: the parsers of git, the colors and
letters of the rows, branch mode, a repository with no commit, the folders
that are read, the refresh, the keys, the pane toggle with a fake Herdr, and a
run in a pseudo terminal."""
import os
import pty
import re
import select
import shlex
import shutil
import struct
import subprocess
import tempfile
import time
import unittest
from unittest import mock

import helpers
from hopen import completion, core, folder, mode, panes, tree, treepane
from hopen.palette import layout as palette_layout

PLAIN = re.compile(r"\033\[[0-9;?]*[A-Za-z]")
GIT = shutil.which("git")


def touch(path, text=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def git(where, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
    subprocess.run(["git", "-C", where, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                    "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main", *args],
                   check=True, capture_output=True, env=env)


def screen(t, rows=20, cols=60):
    """A tree with a fake terminal of ROWS x COLS, and no output."""
    t.fd_out = os.open(os.devnull, os.O_WRONLY)
    t.rows, t.cols, t.height = rows, cols, rows - 1
    return t


def git_now(t, want_branch=False):
    """Run git for the tree now, as the thread does after the first frame."""
    t.git_result = tree.load_git(t.root, t.names_for_ignore(), want_branch)
    t.apply_git()
    return t


def rows_of(t):
    """The plain text of each row."""
    return [PLAIN.sub("", t.row(k)).rstrip() for k in range(len(t.rows_list))]


def fit(left, counts="", letter="", cols=60):
    """A row as the tree draws it: LEFT, then the COUNTS and the LETTER at the right edge."""
    return left + " " * (cols - 2 - len(left) - len(counts)) + counts + (" " + letter if letter else "")


class Base(unittest.TestCase):
    def setUp(self):
        # A test never talks to the Herdr of the person who runs it.
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        for name in [n for n in os.environ if n.startswith("HERDR_")]:
            del os.environ[name]
        os.environ["HOPEN_ICONS"] = "off"  # The rows of these tests have no icons.
        self.dir = tempfile.mkdtemp()
        self.home = os.path.join(self.dir, "home")
        os.makedirs(self.home)
        self.work = os.path.join(self.dir, "work")
        os.makedirs(self.work)
        self.addCleanup(shutil.rmtree, self.dir, True)

    def tree(self, path=None, **kw):
        return screen(tree.Tree(path or self.work, self.home, **kw))


class ParserTest(unittest.TestCase):
    def test_status(self):
        out = "\0".join([" M a.py", "?? new.txt", "A  added.go", " D gone.c", "UU both.c", "?? fresh/",
                         "R  to.py", "from.py", ""])
        self.assertEqual(tree.parse_status(out), {"a.py": " M", "new.txt": "??", "added.go": "A ", "gone.c": " D",
                                                  "both.c": "UU", "fresh/": "??", "to.py": "R "})

    def test_the_kind_of_a_code(self):
        kinds = {code: tree.kind_of(code) for code in (" M", "M ", "A ", "??", " D", "D ", "UU", "AA", "DU", "R ", "!!")}
        self.assertEqual(kinds, {" M": "mod", "M ": "mod", "A ": "add", "??": "new", " D": "del", "D ": "del",
                                 "UU": "conflict", "AA": "conflict", "DU": "conflict", "R ": "mod", "!!": "ignored"})

    def test_numstat(self):
        out = "\0".join(["3\t1\ta.py", "-\t-\timage.png", "0\t5\tgone.c", "2\t0\t", "old.txt", "new.txt", ""])
        self.assertEqual(tree.parse_numstat(out), {"a.py": (3, 1), "image.png": (0, 0), "gone.c": (0, 5),
                                                   "new.txt": (2, 0)})

    def test_name_status(self):
        out = "\0".join(["M", "a.py", "A", "b.py", "D", "c.py", "R087", "old.py", "new.py", ""])
        self.assertEqual(tree.parse_name_status(out), {"a.py": "M", "b.py": "A", "c.py": "D", "new.py": "M"})


@unittest.skipUnless(GIT, "git is missing")
class GitTest(Base):
    def repo(self):
        touch(os.path.join(self.work, ".gitignore"), "*.log\nbuild/\n")
        touch(os.path.join(self.work, "a.py"), "x = 1\n")
        touch(os.path.join(self.work, "gone.txt"), "bye\n")
        touch(os.path.join(self.work, "lib", "b.py"), "y = 2\n")
        touch(os.path.join(self.work, "lib", "deep", "d.py"), "z = 3\n")
        git(self.work, "init", "-q")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "first")

    def change(self):
        touch(os.path.join(self.work, "a.py"), "x = 2\nx = 3\n")
        os.remove(os.path.join(self.work, "gone.txt"))
        touch(os.path.join(self.work, "lib", "deep", "new.py"), "new\n")
        touch(os.path.join(self.work, "run.log"), "log\n")
        touch(os.path.join(self.work, "build", "out.o"), "o\n")

    def test_colors_letters_and_counts(self):
        self.repo()
        self.change()
        t = self.tree()
        self.assertEqual(t.git, None, "the first frame has no git")
        git_now(t)
        self.assertEqual(rows_of(t), [
            fit("▸ build/", "", "!"),
            fit("▸ lib/", "", "•"),
            "  .gitignore",
            fit("  a.py", "+2 −1", "M"),
            fit("  gone.txt", "−1", "D"),
            fit("  run.log", "", "!"),
        ])
        self.assertEqual(t.kind(t.rows_list[1]), "mod", "a folder with a change inside")

    def test_a_deleted_file_shows_although_it_is_not_on_disk(self):
        self.repo()
        self.change()
        t = git_now(self.tree())
        gone = [n for n in t.rows_list if n.name == "gone.txt"][0]
        self.assertTrue(gone.ghost)
        self.assertEqual(t.kind(gone), "del")

    def test_an_untracked_file_inside_an_open_folder(self):
        self.repo()
        self.change()
        t = git_now(self.tree())
        t.cursor = 1
        t.handle("l")  # lib
        t.handle("j")
        t.handle("l")  # lib/deep
        git_now(t)
        new = [r for r in rows_of(t) if "new.py" in r][0]
        self.assertTrue(new.endswith("?"), new)

    def test_an_untracked_folder_colors_what_is_inside(self):
        self.repo()
        touch(os.path.join(self.work, "fresh", "one.txt"), "1\n")
        t = git_now(self.tree())
        fresh = [n for n in t.rows_list if n.name == "fresh"][0]
        self.assertEqual(t.kind(fresh), "new")
        t.cursor = t.rows_list.index(fresh)
        t.handle("l")
        one = [n for n in t.rows_list if n.name == "one.txt"][0]
        self.assertEqual(t.kind(one), "new", "a file in an untracked folder")

    def test_the_ignored_entries_of_open_folders_only(self):
        self.repo()
        self.change()
        touch(os.path.join(self.work, "lib", "x.log"), "l\n")
        t = git_now(self.tree())
        self.assertEqual(t.git["ignored"], {"build", "run.log"}, "lib is not open, so x.log is not asked")
        t.cursor = 1
        t.handle("l")
        git_now(t)
        self.assertIn("lib/x.log", t.git["ignored"])

    def test_a_repository_with_no_commit(self):
        touch(os.path.join(self.work, "a.py"), "x = 1\nx = 2\n")
        touch(os.path.join(self.work, "b.py"), "y\n")
        git(self.work, "init", "-q")
        git(self.work, "add", "a.py")
        t = git_now(self.tree())
        self.assertEqual(rows_of(t), [fit("  a.py", "+2", "A"), fit("  b.py", "", "?")])
        with mock.patch.object(tree.Tree, "start_git"):
            t.handle("b")
        git_now(t, want_branch=True)
        self.assertFalse(t.branch_mode, "no commit: nothing to compare with")
        self.assertEqual(t.message, tree.NO_BASE)

    def test_outside_a_repository(self):
        touch(os.path.join(self.work, "a.txt"))
        t = git_now(self.tree())
        self.assertFalse(t.in_repo)
        self.assertEqual(t.git, None)
        self.assertEqual(rows_of(t), ["  a.txt"])
        t.handle("b")
        self.assertEqual(t.message, "This folder is not in a git repository.")

    def test_branch_mode_shows_only_the_files_the_branch_changed(self):
        self.repo()
        git(self.work, "checkout", "-q", "-b", "feature")
        touch(os.path.join(self.work, "lib", "deep", "d.py"), "z = 3\nz = 4\nz = 5\n")
        touch(os.path.join(self.work, "added.py"), "a\nb\n")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "branch")
        os.remove(os.path.join(self.work, "a.py"))
        touch(os.path.join(self.work, "untracked.txt"), "u\n")
        t = git_now(self.tree())
        with mock.patch.object(tree.Tree, "start_git") as started:
            t.handle("b")
        started.assert_called_once()
        self.assertTrue(t.branch_mode)
        self.assertFalse(t.git["wanted"], "the first run did not ask for the branch")
        git_now(t, want_branch=True)
        self.assertEqual(rows_of(t), [
            fit("▾ lib/", "", "•"),
            fit("  ▾ deep/", "", "•"),
            fit("      d.py", "+2", "M"),
            fit("  a.py", "−1", "D"),
            fit("  added.py", "+2", "A"),
            fit("  untracked.txt", "", "?"),
        ])
        names = [n.rel for n in t.rows_list]
        self.assertEqual(names, ["lib", "lib/deep", "lib/deep/d.py", "a.py", "added.py", "untracked.txt"])
        self.assertEqual(t.counts_of("lib/deep/d.py"), (2, 0))
        self.assertEqual(t.counts_of("a.py"), (0, 1))
        self.assertEqual(t.kind([n for n in t.rows_list if n.rel == "added.py"][0]), "add")
        self.assertIn("against main: 4 files", PLAIN.sub("", t.status()))
        t.handle("b")
        self.assertFalse(t.branch_mode)
        self.assertIn(".gitignore", [n.name for n in t.rows_list])

    def test_the_default_branch_comes_from_origin_or_a_known_name(self):
        self.repo()
        g = tree.Git(self.work)
        self.assertEqual(g.default_branch(), "main")
        git(self.work, "branch", "-m", "master")
        self.assertEqual(tree.Git(self.work).default_branch(), "master")
        git(self.work, "branch", "-m", "odd")
        self.assertEqual(tree.Git(self.work).default_branch(), "")

    def test_the_directory_is_a_subfolder_of_the_repository(self):
        self.repo()
        self.change()
        t = git_now(self.tree(os.path.join(self.work, "lib", "deep")))
        self.assertEqual(t.root, self.work)
        self.assertEqual(t.chosen().rel, "lib/deep", "the cursor is on the start folder")
        self.assertTrue(t.is_open("lib/deep"))
        self.assertIn("d.py", [n.name for n in t.rows_list])


class ReadTest(Base):
    def test_only_open_folders_are_read(self):
        for name in ("a/x.txt", "b/y.txt", "b/c/z.txt", "top.txt"):
            touch(os.path.join(self.work, name))
        with mock.patch.object(folder, "read_folder", wraps=folder.read_folder) as read:
            t = self.tree()
            self.assertEqual([c.args[0] for c in read.call_args_list], [self.work])
            t.handle("l")  # a
            t.handle("j")
            t.handle("j")
            t.handle("l")  # b
        self.assertEqual(sorted(os.path.basename(c.args[0]) for c in read.call_args_list), ["a", "b", "work"])

    def test_the_first_frame_draws_with_no_git_and_no_thread(self):
        touch(os.path.join(self.work, "a.txt"))
        with mock.patch.object(tree.Tree, "start_git") as started:
            t = self.tree()
            t.draw()
        started.assert_not_called()

    def test_a_name_with_a_control_character_cannot_send_terminal_codes(self):
        touch(os.path.join(self.work, "a\033[31mb"))
        self.assertEqual(rows_of(self.tree()), ["  a?[31mb"])

    def test_a_narrow_pane_drops_the_counts_before_the_name(self):
        touch(os.path.join(self.work, "averyveryverylongname.py"))
        t = self.tree()
        t.git = {"status": {"averyveryverylongname.py": " M"}, "counts": {"averyveryverylongname.py": (12, 3)},
                 "dirty": {}, "ignored": set(), "branch": None, "git_dir": "", "wanted": False, "asof": 0}
        t.cols = 60
        self.assertIn("+12 −3 M", rows_of(t)[0])
        t.cols = 32
        self.assertEqual(rows_of(t)[0], fit("  averyveryverylongname.py", "", "M", 32))
        t.cols = 14
        self.assertEqual(rows_of(t)[0], "  averyveryv  M")

    def test_an_empty_folder(self):
        t = self.tree()
        t.draw()
        self.assertIsNone(t.chosen())
        for key in ("\r", "j", "l", "h", "d", "o"):
            self.assertTrue(t.handle(key))


class KeysTest(Base):
    def setUp(self):
        super().setUp()
        for name in ("sub/inner.txt", "sub/deeper/x.txt", "a.txt", "b.txt"):
            touch(os.path.join(self.work, name))

    def test_expand_collapse_and_the_parent(self):
        t = self.tree()
        self.assertEqual([n.rel for n in t.rows_list], ["sub", "a.txt", "b.txt"])
        t.handle("right")
        self.assertEqual([n.rel for n in t.rows_list], ["sub", "sub/deeper", "sub/inner.txt", "a.txt", "b.txt"])
        t.handle("right")
        self.assertEqual(t.chosen().rel, "sub/deeper", "right on an open folder goes in")
        t.handle("j")
        t.handle("left")
        self.assertEqual(t.chosen().rel, "sub", "left on a file goes to its folder")
        t.handle("left")
        self.assertEqual([n.rel for n in t.rows_list], ["sub", "a.txt", "b.txt"], "left on an open folder closes it")
        t.handle("\r")
        self.assertEqual(len(t.rows_list), 5, "Enter opens a folder")

    def test_the_tree_and_the_folder_view_page_with_the_same_control_keys(self):
        """Ctrl+F and Ctrl+B (a page), Ctrl+D and Ctrl+U (half a page) move
        the same number of rows in the tree and in the folder view."""
        for n in range(60):
            touch(os.path.join(self.work, f"f{n:02}.txt"))
        views = {"tree": self.tree(), "folder": screen(folder.FolderView(self.work, self.home), 20, 60)}
        for name, v in views.items():
            where = (lambda v=v: v.cursor)
            start = where()
            v.handle("\x06")
            page = where() - start
            self.assertGreater(page, 5, name)
            v.handle("\x02")
            self.assertEqual(where(), start, name)
            v.handle("\x04")
            half = where() - start
            self.assertEqual(half, page // 2, name)
            v.handle("\x15")
            self.assertEqual(where(), start, name)

    def test_enter_on_a_file_opens_it_next_to_the_tree(self):
        t = self.tree()
        t.handle("j")
        with mock.patch("hopen.panes.open_target") as opened, mock.patch.object(
                tree.Tree, "place", return_value=panes.Place("w1:p9", "w1", "w1:t1")), mock.patch(
                "hopen.panes.editor_pane", return_value="w1:p5"):
            t.handle("\r")
        path, root = opened.call_args.args[1], opened.call_args.args[2]
        self.assertEqual((path, root), (os.path.join(self.work, "a.txt"), self.work))
        self.assertEqual(opened.call_args.args[0].where, "", "a Neovim in the tab takes the file, as in quick open")

    def test_with_no_neovim_the_viewer_opens_on_the_right_of_the_pane_beside_the_tree(self):
        t = self.tree()
        t.handle("j")
        with mock.patch("hopen.panes.open_target") as opened, mock.patch.object(
                tree.Tree, "place", return_value=panes.Place("w1:p9", "w1", "w1:t1")), mock.patch(
                "hopen.panes.editor_pane", return_value=""), mock.patch.object(tree.Tree, "beside", return_value="w1:p2"):
            t.handle("\r")
        place = opened.call_args.args[0]
        self.assertEqual((place.pane, place.where), ("w1:p2", "right"))

    def test_o_asks_where(self):
        t = self.tree()
        t.handle("j")
        with mock.patch("hopen.panes.open_target") as opened, mock.patch.object(
                tree.Tree, "place", return_value=panes.Place("w1:p9", "w1", "w1:t1")), mock.patch.object(
                tree.Tree, "menu", return_value="down"):
            t.handle("o")
        self.assertEqual(opened.call_args.args[0].where, "down")

    def test_outside_herdr_the_file_does_not_open(self):
        t = self.tree()
        t.handle("j")
        with mock.patch("hopen.panes.open_target") as opened:
            t.handle("\r")
        opened.assert_not_called()
        self.assertIn("no other pane", t.message)

    def test_the_help_keys(self):
        t = screen(tree.Tree(self.work, self.home), 30, 60)
        for key in ("?", "f1"):
            t.helping = False
            t.handle(key)
            self.assertTrue(t.helping)
            self.assertIn("this help", PLAIN.sub("", t.help_over()))
            t.handle("j")
            self.assertFalse(t.helping, "any key closes the help")
        t.handle("G")
        last = t.cursor
        t.handle("g")
        self.assertEqual(t.cursor, 0)
        t.handle("?")
        self.assertTrue(t.helping)
        self.assertEqual(t.cursor, last, "g? shows the help and does not move the cursor")

    def test_moves_and_the_mouse(self):
        t = self.tree()
        t.handle("G")
        self.assertEqual(t.chosen().rel, "b.txt")
        t.handle("g")
        self.assertEqual(t.chosen().rel, "sub")
        with mock.patch.object(tree.Tree, "open_file") as opened:
            t.mouse(("click", 3, 1))
        self.assertEqual(t.chosen().rel, "b.txt")
        opened.assert_called_once()
        self.assertFalse(t.handle("q"))

    def test_one_click_opens_and_closes_a_folder(self):
        t = self.tree()
        t.mouse(("click", 1, 1))
        self.assertEqual(t.chosen().rel, "sub")
        self.assertIn("sub", t.open, "one click on a closed folder opens it")
        self.assertIn("sub/inner.txt", [n.rel for n in t.rows_list])
        t.mouse(("click", 1, 1))
        self.assertNotIn("sub", t.open, "one click on an open folder closes it")

    def test_a_click_below_the_last_row_does_nothing(self):
        t = self.tree()
        before = (t.cursor, set(t.open), len(t.rows_list))
        with mock.patch.object(tree.Tree, "open_file") as opened:
            t.mouse(("click", 15, 1))
        self.assertEqual((t.cursor, set(t.open), len(t.rows_list)), before)
        opened.assert_not_called()

    def test_the_diff_command_of_each_kind(self):
        t = self.tree()
        node = tree.Node("a b.txt", "a b.txt", False, 0)
        t.git = {"status": {"a b.txt": " M"}, "counts": {}, "dirty": {}, "ignored": set(), "branch": None,
                 "git_dir": "", "wanted": False, "asof": 0}
        words = shlex.split(t.diff_command(node))
        self.assertEqual(words[:3], ["exec", "sh", "-c"])
        self.assertIn("git --no-pager diff --color=always HEAD -- 'a b.txt' | ", words[3])
        t.git["status"]["a b.txt"] = "??"
        self.assertIn("--no-index --color=always -- /dev/null 'a b.txt'", shlex.split(t.diff_command(node))[3])

    def test_d_runs_the_diff_in_a_pane_and_says_when_there_is_none(self):
        t = self.tree()
        t.handle("j")
        t.handle("d")
        self.assertEqual(t.message, "No change to show.")
        t.git = {"status": {"a.txt": " M"}, "counts": {}, "dirty": {}, "ignored": set(), "branch": None,
                 "git_dir": "", "wanted": False, "asof": 0}
        with mock.patch("hopen.panes.run_at") as ran, mock.patch.object(
                tree.Tree, "place", return_value=panes.Place("w1:p9", "w1", "w1:t1")):
            t.handle("d")
        place, default, _, folder_, command = ran.call_args.args
        self.assertEqual((default, folder_), ("right", self.work))
        self.assertIn("a.txt", command)


class RefreshTest(Base):
    def test_a_burst_of_changes_makes_one_refresh(self):
        touch(os.path.join(self.work, "a.txt"))
        t = self.tree()
        t.idle()  # The first look only remembers what is there.
        refreshed = []
        with mock.patch.object(t, "refresh", side_effect=lambda force=False: refreshed.append(1)), \
                mock.patch("hopen.tree.time.monotonic") as clock:
            for n, now in enumerate((10.0, 10.1, 10.2, 10.3)):
                clock.return_value = now
                touch(os.path.join(self.work, f"f{n}.txt"))
                os.utime(self.work, ns=(n + 1, (n + 1) * 10**9))
                self.assertFalse(t.idle(), "a change that goes on does not refresh")
            self.assertEqual(refreshed, [])
            clock.return_value = 10.7
            self.assertTrue(t.idle())
            self.assertEqual(len(refreshed), 1)
            clock.return_value = 11.5
            self.assertFalse(t.idle(), "nothing changed after the refresh")
        self.assertEqual(len(refreshed), 1)

    def test_a_steady_stream_refreshes_after_the_longest_wait(self):
        t = self.tree()
        t.idle()
        refreshed = []
        with mock.patch.object(t, "refresh", side_effect=lambda force=False: refreshed.append(1)), \
                mock.patch("hopen.tree.time.monotonic") as clock:
            now = 100.0
            for n in range(1, 30):
                now += 0.1
                clock.return_value = now
                os.utime(self.work, ns=(n, n * 10**9))
                t.idle()
        self.assertGreaterEqual(len(refreshed), 1)
        self.assertLessEqual(len(refreshed), 2)

    def test_only_the_folders_that_changed_are_read_again(self):
        for name in ("a/x.txt", "b/y.txt"):
            touch(os.path.join(self.work, name))
        t = self.tree()
        t.handle("l")  # a
        t.handle("j")
        t.handle("j")
        t.handle("l")  # b
        os.utime(os.path.join(self.work, "b"), ns=(5, 5 * 10**9))
        touch(os.path.join(self.work, "b", "new.txt"))
        with mock.patch.object(folder, "read_folder", wraps=folder.read_folder) as read:
            t.refresh()
        self.assertEqual([os.path.basename(c.args[0]) for c in read.call_args_list], ["b"])
        self.assertIn("b/new.txt", [n.rel for n in t.rows_list])

    def test_a_folder_that_went_away_closes(self):
        touch(os.path.join(self.work, "a", "x.txt"))
        t = self.tree()
        t.handle("l")
        shutil.rmtree(os.path.join(self.work, "a"))
        t.refresh()
        self.assertEqual(t.rows_list, [])
        self.assertNotIn("a", t.open)

    def test_a_file_newer_than_git_starts_a_refresh(self):
        touch(os.path.join(self.work, "a.txt"))
        t = self.tree()
        t.git = {"status": {}, "counts": {}, "dirty": {}, "ignored": set(), "branch": None, "git_dir": "",
                 "wanted": False, "asof": 0}
        t.asof = time.time_ns() + 10**10
        quiet = t.probe()
        t.asof = 0
        self.assertNotEqual(t.probe(), quiet)


class WiringTest(unittest.TestCase):
    def test_the_options_are_known(self):
        self.assertIn("--tree", completion.completion_script("bash"))
        self.assertIn("--tree-here", completion.completion_script("zsh"))

    def test_the_palette_has_an_action_for_the_toggle(self):
        ctx = mock.Mock(home="/h", pane="w1:p1")
        ctx.add = mock.Mock()
        with mock.patch("hopen.palette.layout.templates.show_templates", return_value=["h"]), \
                mock.patch("hopen.palette.layout.prefix.now", return_value="Alt+Space"):
            palette_layout.items(ctx)
        added = {c.args[0]: c.args for c in ctx.add.call_args_list}
        self.assertEqual(added["tree"][3], "Cmd+B, Alt+Space E")
        self.assertIn("tree", palette_layout.ACTIONS)

    def test_the_herdr_key_is_in_the_configuration(self):
        text = (helpers.ROOT / "config" / "herdr" / "config.toml").read_text()
        self.assertIn('key = ["cmd+b", "ctrl+shift+b", "prefix+e"]', text)
        self.assertIn('--tree"', text)

    def test_the_colors_have_a_style_for_each_kind(self):
        for look in ("dark", "light", "auto"):
            self.assertEqual({tree.STYLES[k] for k in tree.LETTERS} - set(mode.tree_colors(look)), set())

    def test_with_no_terminal_it_prints_the_top(self):
        with tempfile.TemporaryDirectory() as d:
            touch(os.path.join(d, "work", "a.txt"))
            touch(os.path.join(d, "work", "sub", "b.txt"))
            out = helpers.launch("--tree-here", os.path.join(d, "work"), home=d)
        self.assertEqual((out.returncode, out.stdout), (0, "sub/\na.txt\n"), out.stderr)

    def test_a_missing_folder(self):
        with tempfile.TemporaryDirectory() as d:
            out = helpers.launch("--tree-here", os.path.join(d, "none"), home=d)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("No folder", out.stderr)


class FakeHerdr:
    """Panes of one tab, left to right, and the calls that the toggle makes."""

    def __init__(self):
        self.tabs = {"w1:t1": ["w1:p1", "w1:p2"]}
        self.next_pane = 3
        self.calls, self.focus, self.names = [], "w1:p1", {}

    def __call__(self, *args):
        args = list(args)
        self.calls.append(args)
        verb = args[:2]
        if verb == ["pane", "get"]:
            for tab, panes_ in self.tabs.items():
                if args[2] in panes_:
                    return {"pane": {"pane_id": args[2], "tab_id": tab}}
            return None
        if verb == ["pane", "layout"]:
            pane = args[args.index("--pane") + 1]
            tab = next(t for t, p in self.tabs.items() if pane in p)
            return {"layout": {"panes": [{"pane_id": p} for p in self.tabs[tab]]}}
        if verb == ["pane", "rename"]:
            self.names[args[2]] = args[3]
            return {}
        if verb == ["pane", "close"]:
            for panes_ in self.tabs.values():
                if args[2] in panes_:
                    panes_.remove(args[2])
            return {}
        raise AssertionError(f"unexpected Herdr call: {args}")


class ToggleTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, True)
        self.herdr = FakeHerdr()
        self.splits, self.focused, self.notes = [], [], []

        def split_run(place, direction, folder_, command="", ratio=""):
            pane = f"w1:p{self.herdr.next_pane}"
            self.herdr.next_pane += 1
            self.herdr.tabs[place.tab].insert(0, pane)
            self.splits.append((place.pane, direction, folder_, command, ratio))
            return pane

        def focus_pane(pane):
            self.focused.append(pane)
            return True

        patches = [mock.patch.object(treepane.terminal, "call", self.herdr),
                   mock.patch.object(treepane.terminal, "notify", lambda text: self.notes.append(text)),
                   mock.patch.object(treepane.panes, "split_run", split_run),
                   mock.patch.object(treepane.panes, "focus_pane", focus_pane),
                   mock.patch.dict(os.environ, {"HERDR_SOCKET_PATH": "/run/herdr.sock", "XDG_STATE_HOME": "",
                                                "HOPEN_SELF": "/opt/hopen"})]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def press(self, pane="w1:p1", tab="w1:t1"):
        return treepane.toggle(self.home, panes.Place(pane, "w1", tab), "/work/my project")

    def test_the_first_press_opens_the_tree_on_the_left(self):
        self.assertEqual(self.press(), 0)
        self.assertEqual(self.splits, [("w1:p1", "left", "/work/my project",
                                        "exec /opt/hopen --tree-here '/work/my project'", "0.25")])
        self.assertEqual(self.herdr.names, {"w1:p3": "tree"})
        self.assertEqual(self.herdr.tabs["w1:t1"][0], "w1:p3")

    def test_the_second_press_focuses_the_tree(self):
        self.press()
        self.assertEqual(self.press(pane="w1:p1"), 0)
        self.assertEqual(self.focused, ["w1:p3"])
        self.assertEqual(len(self.splits), 1)

    def test_a_press_in_the_tree_closes_it(self):
        self.press()
        self.assertEqual(self.press(pane="w1:p3"), 0)
        self.assertEqual(self.herdr.tabs["w1:t1"], ["w1:p1", "w1:p2"])
        self.press()
        self.assertEqual(len(self.splits), 2, "the next press opens a new tree")

    def test_a_tree_that_quit_gives_a_new_one(self):
        self.press()
        self.herdr.tabs["w1:t1"].remove("w1:p3")
        self.press()
        self.assertEqual(len(self.splits), 2)

    def test_the_only_pane_stays(self):
        self.press()
        self.herdr.tabs["w1:t1"] = ["w1:p3"]
        self.assertEqual(self.press(pane="w1:p3"), 1)
        self.assertTrue(self.notes)

    def test_each_tab_has_its_own_tree(self):
        self.herdr.tabs["w1:t9"] = ["w1:p9"]
        self.press()
        treepane.toggle(self.home, panes.Place("w1:p9", "w1", "w1:t9"), "/work")
        self.assertEqual(len(self.splits), 2)

    def test_another_session_does_not_reuse_the_pane(self):
        self.press()
        with mock.patch.dict(os.environ, {"HERDR_SOCKET_PATH": "/run/other.sock"}):
            self.press()
        self.assertEqual(len(self.splits), 2)

    def test_outside_herdr_it_fails(self):
        with self.assertRaises(core.Fail):
            treepane.toggle(self.home, panes.Place(), "/work")

    def test_a_broken_state_line_is_skipped(self):
        path = treepane.state_file(self.home)
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as f:
            f.write("junk\n")
        self.assertEqual(self.press(), 0)
        self.assertEqual(len(treepane.read_state(path)), 1)


class FakeWidths:
    """A tab of two panes side by side: the tree on the left, and a viewer.
    It answers "pane layout" and "pane resize" as Herdr does: the amount is a
    share of the whole width, and the boundary moves in the direction."""

    def __init__(self, tree_width=30, area=120):
        self.area, self.tree_width, self.calls = area, tree_width, []

    def layout(self):
        return {"area": {"width": self.area}, "panes": [
            {"pane_id": "w1:p1", "rect": {"x": 0, "width": self.tree_width}},
            {"pane_id": "w1:p2", "rect": {"x": self.tree_width, "width": self.area - self.tree_width}}]}

    def __call__(self, *args):
        self.calls.append(list(args))
        if args[:2] == ("pane", "layout"):
            return {"layout": self.layout()}
        if args[:2] == ("pane", "resize"):
            amount = float(args[args.index("--amount") + 1]) * self.area
            sign = 1 if args[args.index("--direction") + 1] == "right" else -1
            self.tree_width = max(5, min(self.area - 5, round(self.tree_width + sign * amount)))
            return {"resize": {"layout": self.layout()}}
        raise AssertionError(f"unexpected Herdr call: {args}")


class SearchRoomTest(Base):
    """/ in the tree: the pane gets wider for quick open, and has its old
    width again before the file opens."""

    def setUp(self):
        super().setUp()
        self.herdr = FakeWidths()
        patch = mock.patch.object(treepane.terminal, "call", self.herdr)
        patch.start()
        self.addCleanup(patch.stop)

    def test_widen_and_restore(self):
        was = treepane.widen("w1:p1")
        self.assertEqual(was, 30)
        self.assertEqual(self.herdr.tree_width, 84, "70% of the tab, as 100 cells are more")
        treepane.restore("w1:p1", was)
        self.assertEqual(self.herdr.tree_width, 30)

    def test_a_wide_tab_gives_100_cells(self):
        self.herdr.area = 300
        self.assertEqual(treepane.widen("w1:p1"), 30)
        self.assertEqual(self.herdr.tree_width, 100)

    def test_a_pane_that_is_wide_enough_does_not_change(self):
        self.herdr.tree_width = 90
        self.assertIsNone(treepane.widen("w1:p1"))
        self.assertEqual([c[1] for c in self.herdr.calls], ["layout"])

    def test_a_pane_with_no_neighbor_does_not_change(self):
        self.herdr.tree_width = 120
        self.assertIsNone(treepane.widen("w1:p1"))

    def test_herdr_that_does_not_answer(self):
        with mock.patch.object(treepane.terminal, "call", lambda *a: None):
            self.assertIsNone(treepane.widen("w1:p1"))
            treepane.restore("w1:p1", 30)

    def search(self, answer, on_open=None):
        t = self.tree()
        t.leave = t.enter = t.layout = lambda: None
        seen = []

        def choose(folder_, search_in, home):
            seen.append(self.herdr.tree_width)
            return answer

        with mock.patch.dict(os.environ, {"HERDR_PANE_ID": "w1:p1"}), \
                mock.patch("hopen.quickopen.choose", choose), mock.patch.object(tree.Tree, "open_path", side_effect=on_open) as opened:
            t.find_file()
        return seen, opened

    def test_the_menu_runs_in_the_wide_pane_and_the_file_opens_in_the_narrow_one(self):
        widths = []
        seen, _ = self.search((self.work, "", "a.py", panes.Place("w1:p1")),
                              lambda *a, **k: widths.append(self.herdr.tree_width))
        self.assertEqual((seen, widths, self.herdr.tree_width), ([84], [30], 30))

    def test_esc_gives_the_width_back_and_opens_nothing(self):
        seen, opened = self.search((self.work, "", "", panes.Place("w1:p1")))
        self.assertEqual((seen, self.herdr.tree_width), ([84], 30))
        opened.assert_not_called()

    def test_a_key_of_quick_open_gives_its_place(self):
        _, opened = self.search((self.work, "ctrl-v", "a.py", panes.Place("w1:p1")))
        opened.assert_called_once_with(os.path.join(self.work, "a.py"), False, where="right", read=True)
        _, opened = self.search((self.work, "ctrl-e", "a.py", panes.Place("w1:p1")))
        self.assertEqual(opened.call_args.kwargs, {"where": "", "read": False})


class TerminalRunTest(Base):
    """Run hopen --tree-here in a pseudo terminal: the first frame, a move, an
    open folder, and q."""

    def read_until(self, fd, text, seconds=10):
        data, end = b"", time.time() + seconds
        while text not in data and time.time() < end:
            if select.select([fd], [], [], 0.2)[0]:
                try:
                    data += os.read(fd, 65536)
                except OSError:
                    break
        return data

    def test_first_frame_keys_and_quit(self):
        touch(os.path.join(self.work, "sub", "inner.txt"))
        touch(os.path.join(self.work, "a.txt"))
        env = helpers.launcher_env(self.home)
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(self.work)
            os.execve(str(helpers.BIN), [str(helpers.BIN), "--tree-here", self.work], env)
        import fcntl
        import termios
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 20, 70, 0, 0))
        first = self.read_until(fd, b"\033[?2026l")
        text = PLAIN.sub("", first.decode("utf-8", "replace"))
        self.assertIn("sub/", text)
        self.assertIn("a.txt", text)
        os.write(fd, b"l")
        again = PLAIN.sub("", self.read_until(fd, b"inner.txt").decode("utf-8", "replace"))
        self.assertIn("inner.txt", again)
        os.write(fd, b"q")
        end = time.time() + 5
        while time.time() < end:
            done, status = os.waitpid(pid, os.WNOHANG)
            if done:
                self.assertEqual(os.waitstatus_to_exitcode(status), 0)
                return
            time.sleep(0.1)
            try:
                os.read(fd, 65536)
            except OSError:
                pass
        os.kill(pid, 9)
        self.fail("the tree did not quit")


if __name__ == "__main__":
    unittest.main()
