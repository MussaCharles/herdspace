"""bin/hopen: the folder of the modules, the cache of the compiled modules,
and the start of a newer Python."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import helpers


class LauncherTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, True)

    def test_the_cache_is_outside_the_modules_and_drops_old_versions(self):
        cache = os.path.join(self.home, ".cache", "herdspace", "pycache")
        os.makedirs(os.path.join(cache, "0.1.0", "x"))
        out = helpers.launch("--version", home=self.home)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(os.listdir(cache), ["dev"], "the folder of the old version is gone")
        found = [root for root, _, files in os.walk(os.path.join(cache, "dev")) if any(f.endswith(".pyc") for f in files)]
        self.assertTrue(found, "Python keeps the compiled modules in the cache")
        lib = helpers.ROOT / "lib" / "hopen"
        stray = [root for root, dirs, _ in os.walk(lib) if "__pycache__" in dirs]
        self.assertEqual(stray, [], "no __pycache__ folder next to the modules")

    def test_a_link_to_hopen_finds_the_modules(self):
        link = os.path.join(self.home, "bin", "hopen")
        os.makedirs(os.path.dirname(link))
        os.symlink(helpers.BIN, link)
        os.symlink("hopen", os.path.join(self.home, "bin", "h"))  # A relative link to the link.
        env = helpers.launcher_env(self.home)
        for name in ("hopen", "h"):
            out = subprocess.run([os.path.join(self.home, "bin", name), "--version"], capture_output=True, text=True,
                                 env=env, stdin=subprocess.DEVNULL)
            self.assertEqual((out.returncode, out.stdout.strip()), (0, "hopen dev"), out.stderr)

    def test_an_old_python_starts_a_newer_one(self):
        """A python3 older than 3.11 starts python3.N in its place, once."""
        stub = os.path.join(self.home, "stub")
        os.makedirs(stub)
        newer = os.path.join(stub, "python3.14")
        with open(newer, "w") as f:
            f.write("#!/bin/sh\necho \"NEWER $HOPEN_OLD_PYTHON $*\"\n")
        os.chmod(newer, 0o755)
        code = ("import sys, runpy; sys.version_info = (3, 9, 0); sys.argv = [sys.argv[1], 'hopen', 'dev', 'x', "
                "'--version']; runpy.run_path(sys.argv[0], run_name='__main__')")
        env = dict(helpers.launcher_env(self.home), PATH=stub + os.pathsep + os.environ.get("PATH", ""))
        out = subprocess.run([sys.executable, "-B", "-c", code, str(helpers.MAIN)], capture_output=True, text=True, env=env)
        self.assertIn("NEWER 1 -I", out.stdout, out.stderr)
        self.assertIn("__main__.py hopen dev x --version", out.stdout)
        env["HOPEN_OLD_PYTHON"] = "1"
        out = subprocess.run([sys.executable, "-B", "-c", code, str(helpers.MAIN)], capture_output=True, text=True, env=env)
        self.assertEqual(out.stdout.strip(), "hopen dev", "no loop: the second start goes on")

    def test_newer_python_looks_in_the_homebrew_folders_after_path(self):
        """With no python3.N on PATH, the Homebrew folders still give one."""
        import ast
        from unittest import mock
        tree = ast.parse(helpers.MAIN.read_text())
        keep = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "newer_python"
                or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("NEWER", "BREW")]
        scope = {"os": os}
        exec(compile(ast.Module(body=keep, type_ignores=[]), "main", "exec"), scope)
        wanted = "/opt/homebrew/bin/python3.13"
        with mock.patch.dict(os.environ, {"PATH": self.home}), \
                mock.patch("os.path.isfile", lambda p: p == wanted), mock.patch("os.access", lambda p, m: True):
            self.assertEqual(scope["newer_python"](), wanted)


if __name__ == "__main__":
    unittest.main()
