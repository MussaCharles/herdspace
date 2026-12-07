#!/usr/bin/env bash
# test-ctrl-c.sh runs the macOS server setup the way that the quick start
# does, with curl piped to bash, in a pseudo terminal, and presses Ctrl-C at
# chosen points: at the first question, while brew installs Python, and never.
# The setup must stop at once, say how to finish or undo it, and print paths
# with ~/ that a person can copy. A temporary home folder and stub commands
# keep the real account as it is. The Python step fails on purpose: a stub
# python3 is too old, and the stub brew installs nothing.
# It needs macOS, bash, curl, and Python 3, and no network.
# Usage: tests/test-ctrl-c.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
[ "$(uname -s)" = Darwin ] || { echo 'PASS Ctrl-C: skipped, because this test runs only on macOS'; exit 0; }
PY="$(command -v python3)" || { echo 'FAIL Ctrl-C: this test needs Python 3'; exit 1; }
tmp="$(mktemp -d /tmp/hcc.XXXXXX)"
trap 'rm -rf "$tmp"' EXIT
failures=0
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; failures=$((failures + 1)); }
contains() { case "$1" in *"$2"*) pass "$3" ;; *) fail "$3: wanted [$2] in [${1: -900}]" ;; esac; }
lacks() { case "$1" in *"$2"*) fail "$3: found [$2]" ;; *) pass "$3" ;; esac; }

# A release archive of this copy, which bootstrap.sh downloads with a file URL,
# as it downloads a release from GitHub.
tag='test'
mkdir -p "$tmp/release/herdspace-${tag}"
tar -C "$ROOT" --exclude ./.git --exclude ./tests/.work -cf - . | tar -C "$tmp/release/herdspace-${tag}" -xf -
tar -C "$tmp/release" -czf "$tmp/release/herdspace-${tag}.tar.gz" "herdspace-${tag}"
(cd "$tmp/release" && shasum -a 256 "herdspace-${tag}.tar.gz") >"$tmp/release/SHA256SUMS"

# run_case NAME POINT: a fresh home folder and stubs, then the setup.
run_case() {
  local dir="$tmp/$1" stubs="$tmp/$1/stubs"
  mkdir -p "$stubs" "$dir/home" "$dir/brew/Cellar" "$dir/brew/bin"
  # A python3 that is too old.
  printf '#!/bin/sh\nexit 1\n' >"$stubs/python3"
  for name in defaults chsh launchctl ssh; do printf '#!/bin/sh\nexit 0\n' >"$stubs/$name"; done
  cat >"$stubs/brew" <<STUB
#!/bin/sh
case "\$1" in
  shellenv) exit 0 ;;
  --prefix) echo "$dir/brew"; exit 0 ;;
  list) exit 0 ;;
  install) touch "$dir/brew-running"; sleep 3; exit 0 ;;
esac
exit 0
STUB
  chmod 755 "$stubs"/*
  # /bin/bash is bash 3.2 on macOS, the bash that runs curl | bash.
  env -i HOME="$dir/home" USER="$(id -un)" LANG=en_US.UTF-8 TERM=xterm-256color \
    PATH="$stubs:/usr/bin:/bin:/usr/sbin:/sbin" HS_BREW_DIRS="$dir/brew" \
    HS_BASE_URL="file://$tmp/release" HS_VERSION="$tag" \
    "$PY" "$ROOT/tests/pty_ctrl_c.py" 10 "$2" /bin/bash -c "/bin/bash -s -- server <'$ROOT/bootstrap.sh'" 2>&1
}

# Ctrl-C at the first question.
out="$(run_case prompt prompt)"
contains "$out" 'Install the missing necessary items?' 'Ctrl-C: the setup asks its first question'
case "$out" in *'RESULT exit=130 seconds='*) pass 'Ctrl-C at the question stops the setup with exit 130' ;; *) fail "Ctrl-C at the question stops the setup with exit 130: ${out: -400}" ;; esac
contains "$out" 'The setup stopped before its end' 'Ctrl-C at the question says that the setup stopped'
# shellcheck disable=SC2088 # The output must show a literal ~/.
contains "$out" '~/.local/share/herdspace/' 'Ctrl-C at the question prints the undo command with ~/'
lacks "$out" '\~' 'Ctrl-C at the question prints no \~'

# Ctrl-C while brew installs Python.
out="$(run_case brew "file:$tmp/brew/brew-running")"
contains "$out" 'Python 3.11 or later for hopen' 'Ctrl-C: the setup reaches the Python step'
case "$out" in *'RESULT exit=130 seconds='*) pass 'Ctrl-C during brew stops the setup with exit 130' ;; *) fail "Ctrl-C during brew stops the setup with exit 130: ${out: -400}" ;; esac
if pgrep -f "$tmp/brew/" >/dev/null 2>&1; then fail 'Ctrl-C during brew leaves no process'; else pass 'Ctrl-C during brew leaves no process'; fi

# No Ctrl-C: the failed Python step ends the setup by itself, with no wait.
out="$(run_case none none)"
contains "$out" 'Could not install Python 3.11 or later for hopen' 'with no Ctrl-C, the Python step fails as planned'
contains "$out" 'A necessary item is missing' 'with no Ctrl-C, the setup says what is missing'
contains "$out" 'RESULT exit=1 early' 'with no Ctrl-C, the setup ends by itself after the error'

echo "RESULT failures=${failures}"
[ "$failures" -eq 0 ]
