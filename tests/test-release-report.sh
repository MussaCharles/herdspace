#!/usr/bin/env bash
# test-release-report.sh tests report() of tests/run-release-check.sh: a run that
# fails with no PASS line (the "pass=0 exit=1" of the Release check of 0.34.0)
# prints the step that failed and the end of its log, a run that fails with a FAIL
# line prints only the FAIL line, and a run that passes prints one RESULT line.
# Usage: tests/test-release-report.sh
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
failures=0
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; failures=1; }

# shellcheck source=tests/lib-release-report.sh
source tests/lib-release-report.sh
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
# shellcheck disable=SC2034 # report sets them.
status=0
ran=0

printf 'STEP install the packages (apt-get)\nSTEP run the option of the README, and the tour\n  [info] Installing: git\nE: Failed to fetch http://security.ubuntu.com/x.deb  404  Not Found\n  [err]  apt-get could not install the packages.\n' >"$tmp/early.log"
out="$(report "linux both" "$tmp/early.log" 1)"
case "$out" in *'The step that failed: STEP run the option of the README, and the tour'*'E: Failed to fetch'*'RESULT linux both pass=0 exit=1'*) pass 'a run that stops early shows its last step and the end of its log' ;; *) fail "a run that stops early shows its last step and the end of its log: [$out]" ;; esac

printf 'PASS one\nFAIL two is wrong\n' >"$tmp/fail.log"
out="$(report "linux server" "$tmp/fail.log" 1)"
case "$out" in *'FAIL two is wrong'*'RESULT linux server pass=1 exit=1'*) pass 'a run with a FAIL line shows the FAIL line' ;; *) fail "a run with a FAIL line shows the FAIL line: [$out]" ;; esac
case "$out" in *'The step that failed'*) fail 'a run with a PASS line shows no step' ;; *) pass 'a run with a PASS line shows no step' ;; esac

printf 'PASS one\nPASS two\n' >"$tmp/ok.log"
out="$(report "linux hopen" "$tmp/ok.log" 0)"
[ "$out" = "RESULT linux hopen pass=2 exit=0 log=$tmp/ok.log" ] && pass 'a run that passes prints one RESULT line' || fail "a run that passes prints one RESULT line: [$out]"

echo "RESULT failures=${failures}"
exit "$failures"
