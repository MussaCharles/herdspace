"""The entry point of the hopen package.

It loads the package from the folder of this file by its path, with no change
to sys.path, so that no other folder and no other package named hopen can
take its place.

bin/hopen starts the first python3 that it finds. When that Python is older
than 3.11, this file starts a python3.N of 3.11 or later in its place, if
there is one. "hopen --view", "--tree-here", and "--open" load only the modules
of their screen, so that the screen starts fast.
"""
import importlib.machinery
import os
import sys
import types

NEWER = ("python3.14", "python3.13", "python3.12", "python3.11")


# Homebrew installs Python here, also when PATH does not have the folder.
BREW = ("/opt/homebrew/bin", "/usr/local/bin")


def newer_python():
    """The path of a Python 3.11 or later, or None. The folders of PATH come
    first, then the folders of Homebrew."""
    folders = os.environ.get("PATH", "").split(os.pathsep) + list(BREW)
    for name in NEWER:
        for folder in folders:
            path = os.path.join(folder or ".", name)
            if os.path.isfile(path) and os.access(path, os.X_OK):
                return path
    return None


if sys.version_info < (3, 11) and not os.environ.get("HOPEN_OLD_PYTHON"):
    newer = newer_python()
    if newer:
        os.environ["HOPEN_OLD_PYTHON"] = "1"  # Start the newer Python only once.
        flags = ["-I"] + (["-B"] if sys.dont_write_bytecode else [])
        if getattr(sys, "pycache_prefix", None):
            flags += ["-X", f"pycache_prefix={sys.pycache_prefix}"]
        os.execv(newer, [newer, *flags, os.path.abspath(__file__), *sys.argv[1:]])
os.environ.pop("HOPEN_OLD_PYTHON", None)

HERE = os.path.dirname(os.path.realpath(__file__))
# Not importlib.util: on Python 3.12 it loads threading, which the viewer does
# not need. importlib.machinery has all that this load needs, and is faster.
INIT = os.path.join(HERE, "__init__.py")
spec = importlib.machinery.ModuleSpec(
    "hopen", importlib.machinery.SourceFileLoader("hopen", INIT), origin=INIT, is_package=True)
spec.submodule_search_locations = [HERE]
spec.has_location = True
package = types.ModuleType("hopen")
package.__spec__ = spec
package.__loader__ = spec.loader
package.__file__ = INIT
package.__path__ = [HERE]
package.__package__ = "hopen"
sys.modules["hopen"] = package
spec.loader.exec_module(package)

if sys.argv[1:2] == ["hopen"] and sys.argv[4:5] == ["--view"]:
    from hopen import viewer  # noqa: E402
    sys.exit(viewer.main(sys.argv[5:]))

if sys.argv[1:2] == ["hopen"] and sys.argv[4:5] == ["--tree-here"]:
    from hopen import tree  # noqa: E402
    sys.exit(tree.main(sys.argv[5:]))

if sys.argv[1:2] == ["hopen"] and sys.argv[4:5] == ["--open"]:
    from hopen import opener  # noqa: E402
    sys.exit(opener.main(sys.argv[5:], sys.argv[3]))

from hopen import cli  # noqa: E402

sys.exit(cli.main(sys.argv[1:]))
