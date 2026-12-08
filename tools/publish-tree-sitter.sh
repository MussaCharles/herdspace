#!/usr/bin/env bash
# publish-tree-sitter.sh publishes the tree-sitter files of one run of the
# workflow .github/workflows/tree-sitter.yml as the release
# tree-sitter-cli-VERSION, and prints the rows for tools/versions.tsv.
#
# Usage: tools/publish-tree-sitter.sh RUN_ID [--repo owner/name] [--dry-run]
#
# It downloads the files of the run, makes sure that each file has a build
# attestation of that workflow (gh attestation verify), and makes sure that the
# version in the file names is the version of tools/tree-sitter-cli.version.
# Then it creates the release as a pre-release, so that it never becomes the
# latest release of herdspace, and uploads the files. A published release does
# not change, so a new build needs a new release: raise the number after the
# version, for example tree-sitter-cli-0.27.2-2, with --revision 2.
# --dry-run stops before the release, and prints the rows.
# The release workflow skips a tag that starts with tree-sitter-cli-.
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck source=tools/tree-sitter-cli.version
source tools/tree-sitter-cli.version

RUN=""
REPO=""
DRY=0
REVISION=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --repo) REPO="$2"; shift 2 ;;
    --revision) REVISION="$2"; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    -*) echo "Unknown option: $1" >&2; exit 2 ;;
    *) RUN="$1"; shift ;;
  esac
done
[ -n "$RUN" ] || { echo "Usage: tools/publish-tree-sitter.sh RUN_ID [--repo owner/name] [--revision N] [--dry-run]" >&2; exit 2; }
if [ -z "$REPO" ]; then
  REPO="$(gh repo view --json nameWithOwner -q .nameWithOwner)"
fi
TAG="tree-sitter-cli-${TREE_SITTER_CLI_VERSION}${REVISION:+-${REVISION}}"
WORKFLOW="${REPO}/.github/workflows/tree-sitter.yml"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
for arch in x86_64 aarch64; do
  gh run download "$RUN" --repo "$REPO" -n "tree-sitter-${arch}" -D "${work}/${arch}"
done
files=("${work}"/*/tree-sitter-*)
[ "${#files[@]}" -eq 2 ] || { echo "Expected 2 files, found ${#files[@]}." >&2; exit 1; }
mkdir "${work}/release"
for file in "${files[@]}"; do
  name="$(basename "$file")"
  case "$name" in
    "tree-sitter-${TREE_SITTER_CLI_VERSION}-linux-"*"-glibc2.35") ;;
    *) echo "The file ${name} does not match the version ${TREE_SITTER_CLI_VERSION}." >&2; exit 1 ;;
  esac
  gh attestation verify "$file" --repo "$REPO" --signer-workflow "$WORKFLOW" >/dev/null
  echo "attested: ${name}"
  mv "$file" "${work}/release/${name}"
done

for arch in x86_64 aarch64; do
  name="tree-sitter-${TREE_SITTER_CLI_VERSION}-linux-${arch}-glibc2.35"
  sha="$({ sha256sum "${work}/release/${name}" 2>/dev/null || shasum -a 256 "${work}/release/${name}"; } | cut -d ' ' -f 1)"
  printf 'tree-sitter\t%s\t%s\thttps://github.com/%s/releases/download/%s/%s\t%s\n' \
    "$TREE_SITTER_CLI_VERSION" "$arch" "$REPO" "$TAG" "$name" "$sha"
done | tee "${work}/rows.tsv"
[ "$DRY" -eq 0 ] || exit 0

gh release create "$TAG" --repo "$REPO" --prerelease --title "tree-sitter CLI ${TREE_SITTER_CLI_VERSION} for Linux" \
  --notes "The tree-sitter CLI ${TREE_SITTER_CLI_VERSION}, built from the crates.io release with --locked in an Ubuntu 22.04 container (glibc 2.35) by run ${RUN} of .github/workflows/tree-sitter.yml. It runs on Debian 12, Ubuntu 22.04, and newer systems. Check a file with: gh attestation verify FILE --repo ${REPO} --signer-workflow ${WORKFLOW}. The setup of herdspace installs it only on a system with glibc older than 2.39. This is not a release of herdspace." \
  "${work}/release"/*
echo "Add these rows to tools/versions.tsv, in place of the old tree-sitter rows."
