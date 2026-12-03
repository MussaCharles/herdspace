#!/usr/bin/env bash
# test-lib-docker.sh checks the helpers of tests/lib-docker.sh that need no
# Docker: log_summary, which shows the cause of a failure in a CI log.
# It needs bash and awk, and no network.
# Usage: tests/test-lib-docker.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; failures=$((failures + 1)); }
contains() { case "$1" in *"$2"*) pass "$3" ;; *) fail "$3: wanted [$2] in [${1:0:600}]" ;; esac; }
lacks() { case "$1" in *"$2"*) fail "$3: found [$2]" ;; *) pass "$3" ;; esac; }
# shellcheck source=tests/lib-docker.sh
source "$ROOT/tests/lib-docker.sh"

long="$(printf 'x%.0s' $(seq 1 600))"
{
  echo "PASS one"
  echo "FAIL complete: says that it is done: wanted [x] in [the start of the output"
  echo "  [todo] lib/hopen/__pycache__/x.pyc is missing"
  echo "  the end of the output]"
  echo "PASS two"
  echo "  a line after a pass"
  echo "FAIL a long line ${long}END"
  echo "RESULT failures=2"
  echo "  screen: the last screen"
} >"$tmp/log"
out="$(log_summary "$tmp/log")"
contains "$out" "[todo] lib/hopen/__pycache__/x.pyc is missing" 'the next lines of a failure show'
contains "$out" "the end of the output]" 'each line of the message shows'
lacks "$out" "PASS one" 'a passed check does not show'
lacks "$out" "a line after a pass" 'the lines after a passed check do not show'
contains "$out" "${long}END" 'a long FAIL line shows in full'
contains "$out" "RESULT failures=2" 'the RESULT lines show'
contains "$out" "  screen: the last screen" 'a screen line shows'

echo "RESULT failures=${failures}"
[ "$failures" -eq 0 ]
