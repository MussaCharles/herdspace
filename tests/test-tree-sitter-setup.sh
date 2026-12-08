#!/usr/bin/env bash
# test-tree-sitter-setup.sh checks when the Linux server setup installs the
# pinned tree-sitter (bootstrap/lib/linux-tools.sh), with stub commands and no
# network, and checks the pin in tools/versions.tsv: both processor types, the
# version of tools/tree-sitter-cli.version, and a checksum for each. The setup
# installs the file only when the glibc is older than 2.39 and no working
# tree-sitter 0.26.1 or later exists.
# Usage: tests/test-tree-sitter-setup.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; failures=$((failures + 1)); }

# needed GLIBC [STUB_VERSION]: prints yes or no. The stub tree-sitter on the
# PATH prints STUB_VERSION, or there is no tree-sitter with no STUB_VERSION.
needed() {
  local dir="$tmp/n$RANDOM"
  mkdir -p "$dir"
  if [ -n "${2:-}" ]; then
    printf '#!/bin/sh\necho "tree-sitter %s (abc 2026-01-01)"\n' "$2" >"$dir/tree-sitter"
  elif [ "${2-x}" = "" ]; then
    printf '#!/bin/sh\necho "version GLIBC_2.39 not found" >&2\nexit 1\n' >"$dir/tree-sitter"
  fi
  [ ! -f "$dir/tree-sitter" ] || chmod 755 "$dir/tree-sitter"
  for c in grep awk head sort cat printf; do ln -s "$(command -v "$c")" "$dir/$c" 2>/dev/null; done
  HS_GLIBC_VERSION="$1" PATH="$dir" "$BASH" -c '
    source "$1/bootstrap/lib/common.sh"
    source "$1/bootstrap/lib/linux-tools.sh"
    if tree_sitter_needed; then echo yes; else echo no; fi' _ "$ROOT" 2>/dev/null
}

[ "$(needed 2.36)" = yes ] && pass "Debian 12 (glibc 2.36), no tree-sitter: needed" || fail "Debian 12, no tree-sitter: needed"
[ "$(needed 2.35)" = yes ] && pass "Ubuntu 22.04 (glibc 2.35), no tree-sitter: needed" || fail "Ubuntu 22.04, no tree-sitter: needed"
[ "$(needed 2.39)" = no ] && pass "Ubuntu 24.04 (glibc 2.39): not needed" || fail "Ubuntu 24.04: not needed"
[ "$(needed 2.41)" = no ] && pass "a newer glibc: not needed" || fail "a newer glibc: not needed"
[ "$(needed 2.9)" = yes ] && pass "glibc 2.9 is older than 2.39 (numbers, not text)" || fail "glibc 2.9: needed"
[ "$(needed 2.36 0.26.1)" = no ] && pass "a working tree-sitter 0.26.1: not needed" || fail "a working tree-sitter 0.26.1: not needed"
[ "$(needed 2.36 0.27.2)" = no ] && pass "a working tree-sitter 0.27.2: not needed" || fail "a working tree-sitter 0.27.2: not needed"
[ "$(needed 2.36 0.25.10)" = yes ] && pass "tree-sitter 0.25.10 is too old: needed" || fail "tree-sitter 0.25.10: needed"
[ "$(needed 2.36 0.9.1)" = yes ] && pass "tree-sitter 0.9.1 is older than 0.26.1 (numbers, not text): needed" || fail "tree-sitter 0.9.1: needed"
[ "$(needed 2.36 '')" = yes ] && pass "a tree-sitter that does not start (the file of Mason on Debian 12): needed" || fail "a tree-sitter that does not start: needed"

# ready GLIBC MARKER: prints yes or no for tree_sitter_ready. MARKER is the
# checksum in installed/tree-sitter, or empty for no file. A copy in
# ~/.local/bin works (a stub) when MARKER is set.
ready() {
  local home="$tmp/h$RANDOM" dir
  dir="$home/.local/bin"
  mkdir -p "$dir" "$home/.local/share/herdspace/installed"
  for c in grep awk head sort cat printf cut uname; do ln -s "$(command -v "$c")" "$dir/$c" 2>/dev/null; done
  if [ -n "$2" ]; then
    printf '%s' "$2" >"$home/.local/share/herdspace/installed/tree-sitter"
    printf '#!/bin/sh\necho "tree-sitter 0.27.2 (abc 2026-01-01)"\n' >"$dir/tree-sitter"
    chmod 755 "$dir/tree-sitter"
  fi
  HOME="$home" REPO_ROOT="$ROOT" HS_GLIBC_VERSION="$1" PATH="$dir" "$BASH" -c '
    source "$REPO_ROOT/bootstrap/lib/common.sh"
    source "$REPO_ROOT/bootstrap/lib/linux-tools.sh"
    if tree_sitter_ready; then echo yes; else echo no; fi' 2>/dev/null
}
pin_sha="$(awk -F '\t' -v a="$(uname -m | sed 's/arm64/aarch64/')" '$1 == "tree-sitter" && $3 == a {print $5}' "$ROOT/tools/versions.tsv")"
[ "$(ready 2.39 '')" = yes ] && pass "step: glibc 2.39, no copy: nothing to do" || fail "step: glibc 2.39, no copy: nothing to do"
[ "$(ready 2.36 '')" = no ] && pass "step: glibc 2.36, no tree-sitter: the setup installs it" || fail "step: glibc 2.36, no tree-sitter: the setup installs it"
if [ -n "$pin_sha" ]; then
  [ "$(ready 2.36 "$pin_sha")" = yes ] && pass "step: the installed copy has the pinned checksum: nothing to do" || fail "step: the installed copy has the pinned checksum: nothing to do"
  [ "$(ready 2.36 0000)" = no ] && pass "step: the installed copy has an old checksum: the setup installs the new pin" || fail "step: the installed copy has an old checksum"
fi

# The pin.
tsv="$ROOT/tools/versions.tsv"
# shellcheck source=tools/tree-sitter-cli.version
source "$ROOT/tools/tree-sitter-cli.version"
for arch in x86_64 aarch64; do
  row="$(awk -F '\t' -v a="$arch" '$1 == "tree-sitter" && $3 == a' "$tsv")"
  [ "$(printf '%s\n' "$row" | grep -c .)" = 1 ] && pass "versions.tsv has one tree-sitter row for ${arch}" || { fail "versions.tsv has one tree-sitter row for ${arch}"; continue; }
  [ "$(printf '%s' "$row" | cut -f2)" = "$TREE_SITTER_CLI_VERSION" ] && pass "${arch}: the version is ${TREE_SITTER_CLI_VERSION}, as in tools/tree-sitter-cli.version" || fail "${arch}: the version differs from tools/tree-sitter-cli.version"
  printf '%s' "$row" | cut -f5 | grep -Eq '^[0-9a-f]{64}$' && pass "${arch}: the checksum has 64 hex digits" || fail "${arch}: the checksum has 64 hex digits"
  url="$(printf '%s' "$row" | cut -f4)"
  case "$url" in
    "https://github.com/"*"/releases/download/tree-sitter-cli-${TREE_SITTER_CLI_VERSION}"*"/tree-sitter-${TREE_SITTER_CLI_VERSION}-linux-${arch}-glibc2.35") pass "${arch}: the address is a release file of this build" ;;
    *) fail "${arch}: the address is a release file of this build: ${url}" ;;
  esac
done
# tools/update-versions.sh must keep the rows: it rewrites the whole file.
grep -q 'pinned_lines.get("tree-sitter"' "$ROOT/tools/update-versions.sh" && pass "update-versions.sh keeps the tree-sitter rows" || fail "update-versions.sh keeps the tree-sitter rows"

if [ "$failures" -ne 0 ]; then echo "RESULT tree-sitter-setup failures=${failures}"; exit 1; fi
echo "RESULT tree-sitter-setup ok"
