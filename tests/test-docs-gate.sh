#!/usr/bin/env bash
# test-docs-gate.sh checks tools/check-docs-gate.sh in a temporary git repository:
# a feature change needs a reference page and a guide in the same range.
# Usage: tests/test-docs-gate.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0
cd "$tmp" || exit 1
git init -q && git config user.email t@example.com && git config user.name t && git config core.hooksPath /dev/null
mkdir -p lib/hopen docs/guides && echo a >lib/hopen/a.py && echo a >docs/a.md && echo a >docs/guides/g.md && git add . && git commit -qm base
base="$(git rev-parse HEAD)"

# run FILES... commits a change of FILES on top of base and prints the exit status.
run() {
  git checkout -q "$base" 2>/dev/null
  local f
  for f in "$@"; do echo "$RANDOM" >>"$f"; done
  git add -A . && git commit -qm change
  "$ROOT/tools/check-docs-gate.sh" "$base" HEAD >/dev/null 2>&1
  echo $?
}
check() {
  if [ "$1" = "$2" ]; then echo "PASS $3"; else echo "FAIL $3: got $1"; failures=$((failures + 1)); fi
}
check "$(run lib/hopen/a.py)" 1 "a feature change with no docs stops"
check "$(run lib/hopen/a.py docs/a.md)" 1 "a feature change with no guide stops"
check "$(run lib/hopen/a.py docs/guides/g.md)" 1 "a feature change with no reference page stops"
check "$(run lib/hopen/a.py docs/a.md docs/guides/g.md)" 0 "a feature change with both passes"
check "$(run docs/a.md)" 0 "a docs change alone passes"
echo "RESULT failures=${failures}"
[ "$failures" -eq 0 ]
