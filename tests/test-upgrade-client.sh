#!/usr/bin/env bash
# test-upgrade-client.sh installs the client setup of an older release with
# --server, as the README of that release said, and then runs the setup of this
# folder with the saved options, as "herdspace update" does. The update must
# finish with no question and no connection to the server, and the saved setup
# must drop --server. A release from 0.19.0 on does not save --server.
# Usage: tests/test-upgrade-client.sh TAG   It runs in a test container.
set -uo pipefail
# shellcheck source=tests/sandbox-guard.sh
. "$(dirname "$0")/sandbox-guard.sh"
cd "$(dirname "$0")/.." || exit 1
failures=0
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; failures=$((failures + 1)); }
TAG="$1"
REPO="${HS_REPO:-MussaCharles/herdspace}"
SAVED="${HOME}/.local/share/herdspace/last-setup"
export PATH="${HOME}/.local/bin:${PATH}"

echo "== install the client of ${TAG} with --server"
command -v curl >/dev/null || { sudo tests/apt-retry.sh update && sudo tests/apt-retry.sh install -y curl; } >/tmp/upgrade-client-curl.log 2>&1 || cat /tmp/upgrade-client-curl.log
if ! curl -fsSL "https://github.com/${REPO}/releases/download/${TAG}/bootstrap.sh" |
  HS_NO_TTY=1 bash -s -- client --server old-server.invalid --no-ghostty --yes >/tmp/upgrade-client-old.log 2>&1; then
  tail -n 20 /tmp/upgrade-client-old.log
  fail "${TAG} client installs"
  echo "RESULT upgrade-client-${TAG} failures=${failures}"
  exit 1
fi
pass "${TAG} client installs"
# Since 0.19.0, the client setup ignores --server and does not save it. For
# such a release, the update has no --server to drop and prints no note.
old_saved=0
if grep -qx 'arg=--server' "$SAVED"; then
  old_saved=1
  pass "${TAG} saved --server"
else
  pass "${TAG} did not save --server, so the update has nothing to drop"
fi

echo "== update to this folder with the saved options"
# herdspace update passes each saved arg line. The fake ssh fails the test if
# the setup connects to a server.
args=()
while IFS= read -r line; do
  case "$line" in arg=*) args+=("${line#arg=}") ;; esac
done <"$SAVED"
mkdir -p /tmp/no-ssh
printf '#!/bin/sh\necho "ssh $*" >>/tmp/no-ssh/calls\nexit 255\n' >/tmp/no-ssh/ssh
chmod 755 /tmp/no-ssh/ssh
if PATH="/tmp/no-ssh:${PATH}" ./bootstrap.sh client "${args[@]}" </dev/null >/tmp/upgrade-client-new.log 2>&1; then
  pass "the update with the saved --server runs"
else
  tail -n 20 /tmp/upgrade-client-new.log
  fail "the update with the saved --server runs"
fi
if [ "$old_saved" = 1 ]; then
  grep -q 'does not need --server' /tmp/upgrade-client-new.log && pass "the update says that --server is not needed" || fail "the update says that --server is not needed"
fi
[ ! -s /tmp/no-ssh/calls ] && pass "the update does not connect to a server" || fail "the update does not connect to a server: $(cat /tmp/no-ssh/calls)"
grep -q -- '--server\|old-server' "$SAVED" && fail "the saved setup drops --server: $(cat "$SAVED")" || pass "the saved setup drops --server"
grep -qx 'arg=--no-ghostty' "$SAVED" && pass "the saved setup keeps the other options" || fail "the saved setup keeps the other options: $(cat "$SAVED")"
out="$(./bootstrap.sh client --no-ghostty --check 2>&1 | sed -n 's/^ *\[diff\] \(.*\) differs from this repository$/\1/p')"
[ -z "$out" ] && pass "after the update, a check finds no changed file" || fail "after the update, a check finds no changed file: ${out}"

echo "RESULT upgrade-client-${TAG} failures=${failures}"
exit $((failures > 0))
