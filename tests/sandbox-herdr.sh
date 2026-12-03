#!/usr/bin/env bash
# sandbox-herdr.sh DIR ARGS... runs "herdr ARGS" against the Herdr server of
# the sandbox DIR, and never against the Herdr server of the person.
#
# A pane of Herdr has HERDR_SOCKET_PATH, and Herdr uses it before HOME and the
# XDG folders. So "HOME=DIR herdr server stop" in a Herdr pane stops the server
# of that pane. This script removes every inherited HERDR_* variable, puts
# HOME and the XDG folders in DIR, and names the socket of DIR. Before a stop
# or a delete, it reads the socket from "herdr status", and it refuses when
# the socket is not inside DIR.
#
# Start a sandbox server:  tests/sandbox-herdr.sh /tmp/hs.1 server &
# Use it:                  tests/sandbox-herdr.sh /tmp/hs.1 pane list
# Stop it:                 tests/sandbox-herdr.sh /tmp/hs.1 server stop
#
# Keep DIR short, for example /tmp/hs.1: a Unix socket path has at most about
# 100 characters.
set -euo pipefail

if [ "$#" -lt 2 ]; then
  echo "Usage: $(basename "$0") DIR ARGS..." >&2
  exit 2
fi
mkdir -p "$1"
dir="$(cd "$1" && pwd -P)"
shift

real_home="$(eval "echo ~$(id -un)")"
real_home="$(cd "$real_home" 2>/dev/null && pwd -P || echo "$real_home")"
case "$dir/" in
  "$real_home/"|"/") echo "sandbox-herdr: $dir is not a sandbox folder." >&2; exit 2 ;;
esac

while IFS= read -r name; do
  unset "$name"
done < <(env | sed -n 's/^\(HERDR_[A-Za-z0-9_]*\)=.*/\1/p')

export HOME="$dir" XDG_CONFIG_HOME="$dir/.config" XDG_STATE_HOME="$dir/.state" \
  XDG_CACHE_HOME="$dir/.cache" XDG_RUNTIME_DIR="$dir/run"
export HERDR_SOCKET_PATH="$dir/.config/herdr/herdr.sock"

case "${1:-} ${2:-}" in
  "server stop"|"session stop"|"session delete")
    socket="$(herdr status 2>/dev/null | sed -n 's/^ *socket: //p' | head -1)"
    case "$socket" in
      "$dir"/*) ;;
      *)
        echo "sandbox-herdr: refused. herdr status shows the socket '${socket:-none}', which is not inside $dir." >&2
        exit 3 ;;
    esac ;;
esac

exec herdr "$@"
