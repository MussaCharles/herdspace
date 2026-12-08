#!/usr/bin/env bash
# test-tree-sitter-binary.sh checks a tree-sitter CLI file that herdspace pins
# (see tools/tree-sitter-cli.version) in containers of the oldest systems that
# herdspace supports. In each image it checks that:
#   - `tree-sitter --version` prints the wanted version,
#   - the file needs no glibc symbol newer than GLIBC_MAX (2.35, the glibc of
#     Ubuntu 22.04), and
#   - `tree-sitter build` makes a parser from a tiny grammar, as nvim-treesitter
#     does. The CLI loads the new library to check it, which a static (musl)
#     binary cannot do: dlopen fails in it, and the build exits 1.
# It needs Docker, and a file for the processor type of the Docker host.
#
# Usage: tests/test-tree-sitter-binary.sh FILE VERSION [IMAGE...]
#   Default images: debian:12 ubuntu:22.04
# Set HS_DOCKER_PLATFORM to run the images for another platform.
set -uo pipefail
FILE="${1:-}"
VERSION="${2:-}"
[ -f "$FILE" ] && [ -n "$VERSION" ] || { echo "Usage: tests/test-tree-sitter-binary.sh FILE VERSION [IMAGE...]" >&2; exit 2; }
shift 2
[ "$#" -gt 0 ] || set -- debian:12 ubuntu:22.04
GLIBC_MAX="2.35"
FILE="$(cd "$(dirname "$FILE")" && pwd)/$(basename "$FILE")"
failures=0

for image in "$@"; do
  out="$(docker run --rm ${HS_DOCKER_PLATFORM:+--platform "$HS_DOCKER_PLATFORM"} -e "WANT=${VERSION}" -e "GLIBC_MAX=${GLIBC_MAX}" \
    -v "${FILE}:/usr/local/bin/tree-sitter:ro" "$image" bash -c '
      set -uo pipefail
      export DEBIAN_FRONTEND=noninteractive
      apt-get update -qq >/dev/null 2>&1
      apt-get install -y -qq --no-install-recommends gcc libc6-dev binutils >/dev/null 2>&1 || { echo "FAIL could not install gcc"; exit 1; }
      glibc="$(getconf GNU_LIBC_VERSION)"
      echo "INFO ${glibc}"
      got="$(tree-sitter --version 2>&1)"
      case "$got" in "tree-sitter ${WANT}"*) echo "PASS tree-sitter --version: ${got}" ;; *) echo "FAIL tree-sitter --version: ${got}"; exit 1 ;; esac
      top="$(objdump -T /usr/local/bin/tree-sitter | grep -o "GLIBC_[0-9.]*" | sed "s/GLIBC_//" | sort -uV | tail -n 1)"
      if [ -n "$top" ] && [ "$(printf "%s\n%s\n" "$top" "$GLIBC_MAX" | sort -V | tail -n 1)" != "$GLIBC_MAX" ]; then
        echo "FAIL the file needs glibc ${top}, newer than ${GLIBC_MAX}"
        exit 1
      fi
      echo "PASS glibc symbols: newest is ${top:-none}, limit ${GLIBC_MAX}"
      work="$(mktemp -d)"
      cd "$work" || exit 1
      printf "module.exports = grammar({ name: \"tiny\", rules: { source_file: \$ => /[a-z]+/ } });\n" >grammar.js
      tree-sitter generate --js-runtime native >gen.log 2>&1 || { echo "FAIL tree-sitter generate"; cat gen.log; exit 1; }
      tree-sitter build -o "$work/tiny.so" >build.log 2>&1 || { echo "FAIL tree-sitter build"; cat build.log; exit 1; }
      [ -s "$work/tiny.so" ] || { echo "FAIL tree-sitter build made no parser"; exit 1; }
      echo "PASS tree-sitter build made a parser"
    ' 2>&1)"
  rc=$?
  printf '%s\n' "$out" | sed "s|^|[${image}] |"
  if [ "$rc" -ne 0 ] || ! printf '%s\n' "$out" | grep -q 'PASS tree-sitter build made a parser'; then
    failures=$((failures + 1))
    echo "FAIL ${image}"
  else
    echo "RESULT tree-sitter-binary ${image} ok"
  fi
done
[ "$failures" -eq 0 ]
