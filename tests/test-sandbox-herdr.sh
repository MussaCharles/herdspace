#!/usr/bin/env bash
# test-sandbox-herdr.sh checks that tests/sandbox-herdr.sh and
# tests/sandbox-guard.sh keep a sandbox away from the Herdr server of the
# person. A stub herdr stands in for Herdr, so it needs no Herdr and no network.
# Usage: tests/test-sandbox-herdr.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d /tmp/shs.XXXXXX)"
tmp="$(cd "$tmp" && pwd -P)"
trap 'rm -rf "$tmp"' EXIT
failures=0
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; failures=$((failures + 1)); }
contains() { case "$1" in *"$2"*) pass "$3" ;; *) fail "$3: wanted [$2] in [${1:0:400}]" ;; esac; }
lacks() { case "$1" in *"$2"*) fail "$3: found [$2]" ;; *) pass "$3" ;; esac; }

# The stub prints the socket that Herdr would use, or STUB_SOCKET, and logs
# each other command with its HERDR_* variables.
mkdir -p "$tmp/bin"
cat > "$tmp/bin/herdr" <<'STUB'
#!/usr/bin/env bash
if [ "$1" = status ]; then
  echo "server:"
  echo "  socket: ${STUB_SOCKET:-$HERDR_SOCKET_PATH}"
  exit 0
fi
echo "ran: $* | $(env | grep '^HERDR_' | sort | tr '\n' ' ')" >> "$STUB_LOG"
STUB
chmod +x "$tmp/bin/herdr"
export PATH="$tmp/bin:$PATH" STUB_LOG="$tmp/log"
real="/real/home/.config/herdr/sessions/work/herdr.sock"
box="$tmp/box"

# A pane of the person's Herdr: these variables point at the real server.
out="$(HERDR_SOCKET_PATH="$real" HERDR_ENV=1 HERDR_PANE_ID=w1:p1 "$ROOT/tests/sandbox-herdr.sh" "$box" pane list 2>&1; cat "$tmp/log")"
contains "$out" "HERDR_SOCKET_PATH=$box/.config/herdr/herdr.sock" "the socket is the socket of the sandbox"
lacks "$out" "$real" "the socket of the pane is gone"
lacks "$out" "HERDR_PANE_ID" "the pane variables are gone"
: > "$tmp/log"

HERDR_SOCKET_PATH="$real" "$ROOT/tests/sandbox-herdr.sh" "$box" server stop >/dev/null 2>&1
contains "$(cat "$tmp/log")" "ran: server stop" "a stop of the sandbox server runs"
: > "$tmp/log"

for cmd in "server stop" "session stop work" "session delete work"; do
  # shellcheck disable=SC2086
  err="$(STUB_SOCKET="$real" "$ROOT/tests/sandbox-herdr.sh" "$box" $cmd 2>&1)"
  code=$?
  [ "$code" -eq 3 ] && pass "$cmd is refused for a socket outside the sandbox" || fail "$cmd exit $code: $err"
  contains "$err" "refused" "$cmd says why"
done
[ -s "$tmp/log" ] && fail "a refused command ran: $(cat "$tmp/log")" || pass "no refused command ran"

"$ROOT/tests/sandbox-herdr.sh" "$(eval "echo ~$(id -un)")" pane list >/dev/null 2>&1
[ $? -eq 2 ] && pass "the real home folder is not a sandbox" || fail "the real home folder was used as a sandbox"

# sandbox-guard.sh removes the inherited HERDR_* variables.
left="$(HOME="$tmp" HERDR_SOCKET_PATH="$real" HERDR_ENV=1 HERDR_ACTIVE_PANE_ID=w1:p1 \
  bash -c ". '$ROOT/tests/sandbox-guard.sh'; env | grep '^HERDR_' || true")"
[ -z "$left" ] && pass "sandbox-guard removes the HERDR_* variables" || fail "sandbox-guard left: $left"

echo "RESULT failures=$failures"
[ "$failures" -eq 0 ]
