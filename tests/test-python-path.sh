#!/usr/bin/env bash
# test-python-path.sh checks how the setup and hopen find a Python 3.11 or
# later when an older python3 comes first on PATH, for example from pyenv or
# conda. Fake Python programs answer the version check, so it needs no real
# Python of a given version, and no network.
# Usage: tests/test-python-path.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; failures=$((failures + 1)); }
same() { if [ "$1" = "$2" ]; then pass "$3"; else fail "$3: wanted [$2], got [$1]"; fi; }
contains() { case "$1" in *"$2"*) pass "$3" ;; *) fail "$3: wanted [$2] in [${1:0:400}]" ;; esac; }
lacks() { case "$1" in *"$2"*) fail "$3: found [$2]" ;; *) pass "$3" ;; esac; }

# fake_python PATH OK makes a Python that passes the version check when OK is
# 1. It prints its own path for sys.executable, and its arguments otherwise.
fake_python() {
  mkdir -p "$(dirname "$1")"
  cat >"$1" <<SH
#!/bin/sh
case "\$*" in
  *version_info*) exit $([ "$2" = 1 ] && echo 0 || echo 1) ;;
  *sys.executable*) echo "${3:-$1}" ;;
  *) echo "FAKEPY \$*" ;;
esac
SH
  chmod 755 "$1"
}

# A folder with only the programs that the functions use, so that the real
# Pythons of this machine stay out of the test.
tools="$tmp/tools"
mkdir -p "$tools"
for t in uname cat mv mkdir rm sh dirname sed cp grep; do ln -s "$(command -v "$t")" "$tools/$t"; done

# run PATH_DIRS CODE loads prereqs.sh and server.sh's save function, and runs CODE.
run() {
  env -i HOME="$tmp/home" PATH="$1:$tools" HS_BREW_DIRS="$tmp/brew" HOMEBREW_PREFIX= \
    "$(command -v bash)" -c "set -u; MODE=ask; UI_COLOR=0; TODO=0; STATE_DIR=\$HOME/.local/share/herdspace
      ok() { echo \"[ok] \$*\"; }; warn() { echo \"[warn] \$*\"; }; info() { :; }; step() { :; }; die() { echo \"[die] \$*\"; exit 1; }
      have() { command -v \"\$1\" >/dev/null 2>&1; }
      source '$ROOT/bootstrap/lib/prereqs.sh'
      eval \"\$(sed -n '/^save_hopen_python()/,/^}/p' '$ROOT/bootstrap/lib/server.sh')\"
      $2" 2>&1
}

old="$tmp/pyenv/shims"
fake_python "$old/python3" 0
fake_python "$tmp/brew/bin/python3" 1

same "$(run "$old" 'find_python')" "$tmp/brew/bin/python3" 'an older python3 first on PATH: the Homebrew Python is found'
same "$(run "$old" 'python_ready && echo ready')" "ready" 'the check passes with a newer Python in the Homebrew folder'

rm "$tmp/brew/bin/python3"
same "$(run "$old" 'python_ready || echo missing')" "missing" 'only an older python3: the check fails'

# brew install python puts a new Python in the Homebrew folder. The check after
# the install must find it, though PATH still has the older python3 first.
mkdir -p "$tmp/fakebrew"
cat >"$tmp/fakebrew/brew" <<SH
#!/bin/sh
[ "\$1" = install ] && { mkdir -p "$tmp/brew/bin"; cp "$tmp/new-python" "$tmp/brew/bin/python3"; exit 0; }
[ "\$1" = --prefix ] && { echo "$tmp/brew"; exit 0; }
SH
chmod 755 "$tmp/fakebrew/brew"
fake_python "$tmp/new-python" 1
same "$(run "$old:$tmp/fakebrew" 'install_python && python_ready && echo installed')" "installed" 'after brew install python, the check finds the new Python'

# A failed brew install says why, and does not repeat the command.
rm -rf "$tmp/brew"
cat >"$tmp/fakebrew/brew" <<SH
#!/bin/sh
[ "\$1" = --prefix ] && { echo "$tmp/brew"; exit 0; }
exit 1
SH
out="$(run "$old:$tmp/fakebrew" 'prereq_add "Python 3.11 or later for hopen" necessary python_ready install_python no "Run: brew install python"; run_prereqs')"
contains "$out" "brew install python failed. Read the brew output above" 'a failed install names the cause'
lacks "$out" "Could not install Python 3.11 or later for hopen. Run: brew install python" 'a failed install does not repeat the command that failed'

# A newer python3.12 later on PATH is found, also with no Homebrew.
fake_python "$tmp/other/python3.12" 1
same "$(run "$old:$tmp/other" 'find_python')" "$tmp/other/python3.12" 'a python3.12 on PATH is found after an older python3'

# save_hopen_python keeps the real program behind a pyenv shim.
fake_python "$tmp/shims2/shims/python3" 1 "$tmp/pyenv/versions/3.12.1/bin/python3"
run "$tmp/shims2/shims" 'save_hopen_python' >/dev/null
same "$(cat "$tmp/home/.local/share/herdspace/python" 2>/dev/null)" "$tmp/pyenv/versions/3.12.1/bin/python3" 'a pyenv shim is saved as the Python behind it'
run "$tmp/other" 'save_hopen_python' >/dev/null
same "$(cat "$tmp/home/.local/share/herdspace/python")" "$tmp/other/python3.12" 'the saved Python follows the next setup'
run "$old" 'save_hopen_python' >/dev/null
[ -e "$tmp/home/.local/share/herdspace/python" ] && fail 'no new enough Python: the saved path goes' || pass 'no new enough Python: the saved path goes'
run "$tmp/other" 'MODE=check; save_hopen_python' >/dev/null
[ -e "$tmp/home/.local/share/herdspace/python" ] && fail 'the check mode writes nothing' || pass 'the check mode writes nothing'

# bin/hopen starts the saved Python, not the older python3 first on PATH.
mkdir -p "$tmp/home/.local/share/herdspace" "$tmp/inst/bin" "$tmp/inst/lib/hopen"
cp "$ROOT/bin/hopen" "$tmp/inst/bin/hopen"
: >"$tmp/inst/lib/hopen/__main__.py"
fake_python "$tmp/good/python3" 1
echo "$tmp/good/python3" >"$tmp/home/.local/share/herdspace/python"
out="$(env -i HOME="$tmp/home" PATH="$old:$tools" "$(command -v bash)" "$tmp/inst/bin/hopen" --version 2>&1)"
contains "$out" "FAKEPY" 'bin/hopen starts a Python'
contains "$(env -i HOME="$tmp/home" PATH="$old:$tools" "$(command -v bash)" -x "$tmp/inst/bin/hopen" --version 2>&1)" "exec $tmp/good/python3" 'bin/hopen starts the saved Python'
echo "$tmp/gone/python3" >"$tmp/home/.local/share/herdspace/python"
contains "$(env -i HOME="$tmp/home" PATH="$old:$tools" "$(command -v bash)" -x "$tmp/inst/bin/hopen" --version 2>&1)" "exec python3" 'a saved Python that is gone: bin/hopen falls back to python3'

echo "RESULT failures=$failures"
[ "$failures" -eq 0 ]
