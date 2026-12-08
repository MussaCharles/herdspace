#!/usr/bin/env bash
# build-tree-sitter.sh builds the tree-sitter CLI of tools/tree-sitter-cli.version
# in an Ubuntu 22.04 container, for the processor type of this machine, and
# writes the file to dist/tree-sitter/. The glibc of Ubuntu 22.04 is 2.35, so
# the file runs on Debian 12 (2.36), Ubuntu 22.04, and newer systems. The files
# that tree-sitter publishes need glibc 2.39. The file is not static: a static
# (musl) tree-sitter cannot load the parser that it just built (dlopen fails),
# and then `tree-sitter build` exits 1.
# .github/workflows/tree-sitter.yml runs it on one runner for each processor
# type. Needs Docker and network. A build takes about 5 minutes.
#
# Usage: tools/build-tree-sitter.sh
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck source=tools/tree-sitter-cli.version
source tools/tree-sitter-cli.version
case "$(uname -m)" in
  x86_64 | amd64) arch=x86_64 ;;
  aarch64 | arm64) arch=aarch64 ;;
  *) echo "No build for $(uname -m)." >&2; exit 1 ;;
esac
out="dist/tree-sitter"
name="tree-sitter-${TREE_SITTER_CLI_VERSION}-linux-${arch}-glibc2.35"
mkdir -p "$out"
rm -f "${out}/${name}"
docker run --rm -v "$PWD/${out}:/out" -e "VERSION=${TREE_SITTER_CLI_VERSION}" -e "RUST=${RUST_VERSION}" -e "NAME=${name}" ubuntu:22.04 bash -euo pipefail -c '
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -q
  apt-get install -y -q --no-install-recommends ca-certificates curl build-essential
  curl -sSf --proto =https --tlsv1.2 https://sh.rustup.rs | sh -s -- -y -q --profile minimal --default-toolchain "$RUST"
  . /root/.cargo/env
  # --locked builds with the Cargo.lock of the release, so that the crates
  # are the ones that the authors tested. The default features hold the
  # JavaScript runtime that reads grammar.js, so `tree-sitter generate`
  # needs no Node.js.
  CARGO_PROFILE_RELEASE_STRIP=symbols CARGO_TARGET_DIR=/tmp/target \
    cargo install tree-sitter-cli --version "$VERSION" --locked --root /tmp/root
  install -m 755 /tmp/root/bin/tree-sitter "/out/${NAME}"
'
ls -l "${out}/${name}"
echo "${name}"
