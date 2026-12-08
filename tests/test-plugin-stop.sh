#!/usr/bin/env bash
# test-plugin-stop.sh checks that the setup stops the plugin programs of the
# Herdr server that it started, and only those. Herdr starts a plugin (for
# example Auto Title) once and forgets it, so a plugin outlives its server.
# The test starts stub plugin programs (a bash with a plugin path as its name) for two sockets of one
# home, runs stop_setup_server for the first socket, and looks for leftovers.
# It needs bash, and no network. It never starts Herdr.
# Usage: tests/test-plugin-stop.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
pids=""
cleanup() {
  for p in $pids; do kill -KILL "$p" 2>/dev/null || true; done
  rm -rf "$tmp"
}
trap cleanup EXIT
failures=0
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; failures=$((failures + 1)); }
alive() { kill -0 "$1" 2>/dev/null; }

home="$tmp/home"
bin="$tmp/bin"
plug="$home/.config/herdr/plugins/github-installations/x/checkout"
mkdir -p "$bin" "$plug"
mkfifo "$tmp/fifo"
# A stub herdr: status names the socket of the sandbox, and a stop does nothing.
cat >"$bin/herdr" <<STUB
#!/bin/sh
case "\$1" in
  status) echo "  socket: $home/.config/herdr/herdr.sock" ;;
  workspace) exit 1 ;;
esac
exit 0
STUB
chmod 755 "$bin/herdr"

# start SOCKET VAR starts a bash that waits, with a command name that is a path
# in the plugin folder, as a plugin program shows in ps, and puts its pid in
# VAR. macOS hides the environment of a program that the system protects, for
# example /bin/bash, so the test skips there when it runs with that bash.
start() {
  FIFO="$tmp/fifo" HERDR_SOCKET_PATH="$1" bash -c 'exec -a "$0" "$1" -c "read -t 300 x <>\"\$FIFO\""' "$plug/herdr-auto-title" "$BASH" </dev/null >/dev/null 2>&1 &
  pids="$pids $!"
  disown "$!"
  printf -v "$2" %s "$!"
}
mine="" mine2="" other=""
start "$home/.config/herdr/herdr.sock" mine
start "$home/.config/herdr/herdr.sock" mine2
start "$home/.config/herdr/other.sock" other
sleep 0.5
case "$(ps eww -p "$mine" 2>/dev/null)" in
  *"HERDR_SOCKET_PATH="*) ;;
  *) echo "SKIP: ps cannot show the environment of $BASH"; exit 0 ;;
esac
alive "$mine" && alive "$other" || { fail "the stub plugins start"; exit 1; }

out="$(HOME="$home" PATH="$bin:/usr/bin:/bin" NO_COLOR=1 bash -c '
  export REPO_ROOT="$1"
  source "$1/bootstrap/lib/common.sh"
  source "$1/bootstrap/lib/server.sh"
  plugin_pids "$2/.config/herdr/herdr.sock" | sort | tr "\n" " "
  echo
  STARTED_SERVER=1
  stop_setup_server
  echo "STARTED=$STARTED_SERVER"
' _ "$ROOT" "$home" 2>&1)"
want="$(printf '%s\n' "$mine" "$mine2" | sort | tr '\n' ' ')"
case "$out" in
  "$want"*) pass "plugin_pids finds the plugins of the socket" ;;
  *) fail "plugin_pids finds the plugins of the socket: [$out] want [$want]" ;;
esac
sleep 0.3
! alive "$mine" && ! alive "$mine2" && pass "the setup stops the plugins of its server" || fail "the setup stops the plugins of its server"
alive "$other" && pass "a plugin of another socket of the same home keeps running" || fail "a plugin of another socket of the same home keeps running"

# The socket can name a folder through a link, while ps shows the real path of the
# plugin program (on macOS, /tmp is a link to /private/tmp).
real="$(cd "$tmp" && pwd -P)/real"
mkdir -p "$real/herdr/plugins/p"
ln -s "$real" "$tmp/link"
linked="$tmp/link/herdr/herdr.sock"
FIFO="$tmp/fifo" HERDR_SOCKET_PATH="$linked" bash -c 'exec -a "$0" "$1" -c "read -t 300 x <>\"\$FIFO\""' "$real/herdr/plugins/p/prog" "$BASH" </dev/null >/dev/null 2>&1 &
linkpid=$!
pids="$pids $linkpid"
disown "$linkpid"
sleep 0.5
out="$(HOME="$home" PATH="$bin:/usr/bin:/bin" NO_COLOR=1 bash -c '
  export REPO_ROOT="$1"
  source "$1/bootstrap/lib/common.sh"
  source "$1/bootstrap/lib/server.sh"
  plugin_pids "$2"
' _ "$ROOT" "$linked" 2>&1)"
[ "$out" = "$linkpid" ] && pass "a socket through a link finds the plugin that ps shows by its real path" || fail "a socket through a link finds the plugin: [$out] want [$linkpid]"

echo "RESULT failures=${failures}"
[ "$failures" -eq 0 ]
