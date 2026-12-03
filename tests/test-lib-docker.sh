#!/usr/bin/env bash
# test-lib-docker.sh checks the parts of tests/lib-docker.sh that need no
# Docker: log_summary, which shows the cause of a failure in a CI log, and the
# clone that a git worktree gets before a container test.
# It needs bash, awk, git, and tar, and no network.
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

# A worktree with a changed, a new, and a deleted file runs the script from a
# clone that has the same files and a real .git folder.
repo="$tmp/repo"
mkdir -p "$repo/tests"
cp "$ROOT/tests/lib-docker.sh" "$repo/tests/"
printf '#!/usr/bin/env bash\ncd "$(dirname "$0")/.." || exit 1\nsource tests/lib-docker.sh\necho "RAN $PWD ARGS $*"\ncat changed.txt new.txt 2>&1\n[ -e gone.txt ] && echo GONE-STAYS\n[ -d .git ] && echo GIT-DIR\n' >"$repo/tests/fake.sh"
chmod 755 "$repo/tests/fake.sh"
printf 'old\n' >"$repo/changed.txt"
printf 'x\n' >"$repo/gone.txt"
git -C "$repo" init -q && git -C "$repo" config core.hooksPath /dev/null
git -C "$repo" -c user.name=t -c user.email=t@example.invalid add -A
git -C "$repo" -c user.name=t -c user.email=t@example.invalid commit -q -m first
git -C "$repo" worktree add -q "$tmp/wt" 2>/dev/null
printf 'new content\n' >"$tmp/wt/changed.txt"
printf 'a new file\n' >"$tmp/wt/new.txt"
rm "$tmp/wt/gone.txt"
out="$(env -u HS_STAGED "$tmp/wt/tests/fake.sh" one two 2>&1)"
contains "$out" 'A git worktree: the test runs from a clone' 'a worktree says that it runs from a clone'
lacks "$out" "RAN $tmp/wt " 'the script does not run in the worktree'
contains "$out" 'ARGS one two' 'the script keeps its arguments'
contains "$out" 'new content' 'the clone has the changed file'
contains "$out" 'a new file' 'the clone has the new file'
lacks "$out" 'GONE-STAYS' 'the clone has no deleted file'
contains "$out" 'GIT-DIR' 'the clone has a real .git folder'
out="$(env -u HS_STAGED "$repo/tests/fake.sh" 2>&1)"
contains "$out" "RAN $repo " 'a normal clone runs where it is'

echo "RESULT failures=${failures}"
[ "$failures" -eq 0 ]
