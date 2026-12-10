#!/bin/sh
# apt-retry.sh ARGS... runs "apt-get ARGS" for a test image or a test container.
# It keeps the progress quiet, as "apt-get -qq ... >/dev/null" did, but it shows
# the errors: when apt-get fails, it prints the end of its output and a line
# that says it will try again. It tries APT_TRIES times (3 by default) and
# waits APT_WAIT seconds between tries (5 by default). It also prints each
# warning (W:) and error (E:) line of a run that passed, so that a mirror in the
# middle of a sync, or a package source that fails, leaves a trace.
#
# Why: three Linux server jobs of CI failed in the quiet "apt-get install" of
# the test base image, and the logs held no cause. Each passed on a re-run.
#
# Usage: tests/apt-retry.sh update
#        tests/apt-retry.sh install -y --no-install-recommends PACKAGE...
set -u
tries="${APT_TRIES:-3}"
pause="${APT_WAIT:-5}"
[ "$#" -gt 0 ] || { echo "Usage: $0 ARGS..." >&2; exit 2; }
try=1
while :; do
  out="$(mktemp)"
  apt-get -o Acquire::Retries=3 -o Dpkg::Use-Pty=0 -qq "$@" >"$out" 2>&1
  code=$?
  if [ "$code" -eq 0 ]; then
    grep -E '^(W|E):' "$out" >&2 || true
    rm -f "$out"
    exit 0
  fi
  echo "apt-get $* failed (exit ${code}, try ${try} of ${tries}). The end of its output:" >&2
  tail -n 30 "$out" >&2
  rm -f "$out"
  if [ "$try" -ge "$tries" ]; then
    echo "apt-get $* failed ${tries} times. Giving up." >&2
    exit "$code"
  fi
  echo "apt-get: trying again in ${pause} seconds." >&2
  sleep "$pause"
  try=$((try + 1))
done
