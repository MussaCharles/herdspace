#!/usr/bin/env bash
# test-apt-retry.sh runs tests/apt-retry.sh with a stub apt-get: a run that passes
# prints nothing but its warnings, a run that fails twice and then passes tries
# again and says so, and a run that always fails shows the output of apt-get
# and ends with the code of apt-get.
# Usage: tests/test-apt-retry.sh
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
status=0
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; status=1; }

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
# The stub fails as many times as the file "fails" says, and then passes.
cat >"$tmp/apt-get" <<'STUB'
#!/bin/sh
echo "Reading package lists... Done"
echo "stub apt-get $*" >>"$STUB_DIR/calls"
n="$(cat "$STUB_DIR/fails")"
if [ "$n" -gt 0 ]; then
  echo $((n - 1)) >"$STUB_DIR/fails"
  echo "E: File has unexpected size (1 != 2). Mirror sync in progress?"
  exit 100
fi
[ -z "${STUB_WARN:-}" ] || echo "W: Failed to fetch something"
exit 0
STUB
chmod +x "$tmp/apt-get"
run() { STUB_DIR="$tmp" PATH="$tmp:$PATH" APT_WAIT=0 "$@" tests/apt-retry.sh install -y sudo 2>&1; echo "exit=$?"; }

echo 0 >"$tmp/fails"; : >"$tmp/calls"
out="$(run env)"
[ "$out" = "exit=0" ] && pass 'a run that passes prints nothing' || fail "a run that passes prints nothing: [$out]"
[ "$(wc -l <"$tmp/calls" | tr -d ' ')" = 1 ] && pass 'a run that passes calls apt-get once' || fail 'a run that passes calls apt-get once'
grep -q -- '-qq install -y sudo' "$tmp/calls" && pass 'apt-get gets the arguments, quiet' || fail 'apt-get gets the arguments, quiet'

out="$(run env STUB_WARN=1)"
case "$out" in *'W: Failed to fetch something'*'exit=0') pass 'a warning of a run that passes shows' ;; *) fail "a warning of a run that passes shows: [$out]" ;; esac

echo 2 >"$tmp/fails"; : >"$tmp/calls"
out="$(run env)"
case "$out" in *'try 1 of 3'*'Mirror sync in progress'*'trying again in 0 seconds'*'try 2 of 3'*'exit=0') pass 'two failures are shown, tried again, and the third run passes' ;; *) fail "two failures are shown, tried again, and the third run passes: [$out]" ;; esac
[ "$(wc -l <"$tmp/calls" | tr -d ' ')" = 3 ] && pass 'apt-get ran three times' || fail 'apt-get ran three times'

echo 9 >"$tmp/fails"
out="$(run env)"
case "$out" in *'failed 3 times. Giving up.'*'exit=100') pass 'a run that always fails gives up with the code of apt-get' ;; *) fail "a run that always fails gives up with the code of apt-get: [$out]" ;; esac

echo "RESULT failures=$status"
exit "$status"
