#!/usr/bin/env bash
# release.sh builds the files of a hopen release in dist/<tag>.
#
# Usage: tools/release.sh <tag> [--repo owner/name] [--publish|--preflight [--no-tour]]
#
# The files are herdspace-<tag>.tar.gz (the scripts and configuration,
# without the tests and the media), bootstrap.sh and install.sh with the tag and
# the repository filled in, hopen-<tag>.tar.gz (hopen and the templates), and
# SHA256SUMS. With --publish, the
# script creates the GitHub release and uploads the files. Before that, it makes
# sure that the commit is the head of main, that the CI checks of its pull
# request passed, that the tag has no release yet, and that the signing key is
# in .github/release-signers. It makes a signed tag and pushes it. --preflight
# runs only these checks. Then it builds the files, and runs the tour of the
# release (tests/run-release-check.sh --dist) on them in Linux containers, so
# that a tour that fails shows before the tag exists: the tour of 0.32.0 failed
# after the publish. --no-tour leaves the tour out. --publish refuses a commit
# that has no passed tour (the file dist/<tag>.tour-ok). A tag with a dash,
# for example 0.2.0-alpha.1, becomes a pre-release. A tag has no v in front.
set -euo pipefail
cd "$(dirname "$0")/.."

TAG=""
REPO=""
PUBLISH=0
PREFLIGHT=0
TOUR=1
while [ "$#" -gt 0 ]; do
  case "$1" in
    --repo) REPO="$2"; shift 2 ;;
    --publish) PUBLISH=1; shift ;;
    --preflight) PREFLIGHT=1; shift ;;
    --no-tour) TOUR=0; shift ;;
    -*) echo "Unknown option: $1" >&2; exit 2 ;;
    *) TAG="$1"; shift ;;
  esac
done
[ -n "$TAG" ] || { echo "Usage: tools/release.sh <tag> [--repo owner/name] [--publish|--preflight [--no-tour]]" >&2; exit 2; }
case "$TAG" in
  [0-9]*) ;;
  *) echo "A tag is a version with no v in front, for example 0.1.1." >&2; exit 2 ;;
esac
if [ -z "$REPO" ]; then
  REPO="$(gh repo view --json nameWithOwner -q .nameWithOwner 2>/dev/null)" || true
fi
[ -n "$REPO" ] || { echo "Give the repository with --repo owner/name." >&2; exit 2; }
# A build for the tests can use files that are not committed yet. A published
# release must hold only committed files, so --publish needs a clean folder.
if [ "$PUBLISH" -eq 1 ] || [ "$PREFLIGHT" -eq 1 ]; then
  if [ -n "$(git status --porcelain)" ]; then
    echo "The folder has changes or untracked files. Commit or remove them before --publish:" >&2
    git status --short >&2
    exit 1
  fi
  # A release is the head of main, after CI, and a published tag never changes.
  # .github/workflows/release.yml compares the published files with the tag.
  git fetch -q origin main --tags
  head="$(git rev-parse HEAD)"
  if [ "$head" != "$(git rev-parse origin/main)" ]; then
    echo "The commit ${head} is not the head of origin/main. Switch to main, and pull." >&2
    exit 1
  fi
  if gh release view "$TAG" --repo "$REPO" >/dev/null 2>&1; then
    echo "The tag ${TAG} already has a release. A published release does not change. Release a new tag." >&2
    exit 1
  fi
  tagged="$(git rev-parse -q --verify "refs/tags/${TAG}^{commit}" 2>/dev/null)" || tagged=""
  if [ -n "$tagged" ] && [ "$tagged" != "$head" ]; then
    echo "The tag ${TAG} exists and points to ${tagged}, not to ${head}." >&2
    exit 1
  fi
  # The setup must know each older version of an installed file, the hopen of
  # this tag included.
  if ! grep -q "^## \[${TAG}\]" CHANGELOG.md || ! tools/known-hashes.sh --check >/dev/null; then
    echo "bootstrap/known-hashes.tsv does not list the files of ${TAG}. Add the CHANGELOG.md section, run tools/known-hashes.sh, and merge the change." >&2
    exit 1
  fi
  # Main gets each change from a pull request, and CI runs on the pull request.
  # Each check run of its last commit must pass.
  pr_head="$(gh api "repos/${REPO}/commits/${head}/pulls" -q '[.[] | select(.merged_at != null)][0].head.sha' 2>/dev/null)" || pr_head=""
  if [ -z "$pr_head" ]; then
    echo "No merged pull request has the commit ${head}. Merge the release change with a pull request." >&2
    exit 1
  fi
  runs="$(gh api --paginate "repos/${REPO}/commits/${pr_head}/check-runs" -q '.check_runs[] | "\(.conclusion // .status)\t\(.name)"')"
  bad="$(printf '%s\n' "$runs" | awk -F '\t' 'NF && $1 != "success" && $1 != "skipped" && $1 != "neutral"')"
  if [ -z "$runs" ] || [ -n "$bad" ]; then
    echo "The CI checks of the pull request did not all pass:" >&2
    printf '%s\n' "${bad:-no check ran}" >&2
    exit 1
  fi
  # Each release tag has an SSH signature of a key in .github/release-signers.
  tools/sign-tag.sh --check >/dev/null || exit 1
  # A reminder, not a stop: the skills went stale over four releases once.
  last="$(git describe --tags --abbrev=0 HEAD 2>/dev/null || true)"
  if [ -n "$last" ] && [ -n "$(git diff --name-only "$last" HEAD -- bin bootstrap bootstrap.sh config install.sh tools)" ]; then
    stale=""
    for skill in skills/*/SKILL.md .agents/skills/herdspace-*/SKILL.md; do
      [ -n "$(git diff --name-only "$last" HEAD -- "$skill")" ] || stale="${stale}  ${skill}"$'\n'
    done
    if [ -n "$stale" ]; then
      echo "Reminder: the code changed since ${last}, and these skills did not. Review them before the release (the herdspace-release skill, Review the skills):"
      printf '%s' "$stale"
    fi
  fi
  # The docs gate of AGENTS.md: a change of a feature needs a change of a
  # reference page and of a guide. Each CHANGELOG entry is checked by hand.
  if [ -n "$last" ]; then
    tools/check-docs-gate.sh "$last" HEAD || { echo "Update the docs and the guides, merge the change, and run --preflight again." >&2; exit 1; }
  fi
  echo "Preflight: ${head} is the head of main, its pull request passed $(printf '%s\n' "$runs" | grep -c .) checks, and ${TAG} has no release."
  if [ "$PREFLIGHT" -eq 1 ] && [ "$TOUR" -eq 1 ]; then
    # Build the files, and try the tour on them, in fresh containers. The tour
    # reads the files of dist/<tag>, as the Quick start reads a published release.
    rm -f "dist/${TAG}.tour-ok"
    tools/release.sh "$TAG" --repo "$REPO" >/dev/null || exit 1
    if tests/run-release-check.sh --dist "dist/${TAG}" --version "$TAG" server both hopen; then
      printf '%s\n' "$head" >"dist/${TAG}.tour-ok"
      echo "Tour: the release files of ${TAG} passed the tour in Linux containers."
    else
      echo "The tour failed on the release files of ${TAG}. Find the cause in tests/.work/release-check-*.log, and fix it before the release." >&2
      exit 1
    fi
  fi
  if [ "$PUBLISH" -eq 1 ] && [ "$(cat "dist/${TAG}.tour-ok" 2>/dev/null)" != "$head" ]; then
    echo "The tour of the release files has not passed for ${head}. Run tools/release.sh ${TAG} --preflight first." >&2
    exit 1
  fi
  [ "$PREFLIGHT" -eq 0 ] || exit 0
fi

out="dist/${TAG}"
stage="${out}/hopen-${TAG}"
rm -rf "$out"
mkdir -p "${stage}/templates" "${stage}/lib"
# Only the files that git tracks: a local run of Python can leave __pycache__
# folders in lib/hopen, and they must not go into the release.
git ls-files lib/hopen | while IFS= read -r file; do
  mkdir -p "${stage}/$(dirname "$file")"
  cp -p "$file" "${stage}/${file}"
done
sed "s|^HOPEN_VERSION=.*|HOPEN_VERSION=\"${TAG}\"|" bin/hopen >"${stage}/hopen"
chmod 755 "${stage}/hopen"
cp config/templates/*.layout "${stage}/templates/"
sed -e "s|@VERSION@|${TAG}|" -e "s|@REPO@|${REPO}|" install.sh >"${out}/install.sh"
chmod 755 "${out}/install.sh"
COPYFILE_DISABLE=1 tar -czf "${out}/hopen-${TAG}.tar.gz" -C "$out" "hopen-${TAG}"
# The full archive gets the same hopen, with the tag in it.
mv "${stage}/hopen" "${out}/hopen.tagged"
rm -rf "$stage"
sed -e "s|@VERSION@|${TAG}|" -e "s|@REPO@|${REPO}|" bootstrap.sh >"${out}/bootstrap.sh"
chmod 755 "${out}/bootstrap.sh"
# The full archive holds each file that git tracks or would track, so a test can
# build it before a commit. The release copies of bootstrap.sh and bin/hopen
# replace the ones in git.
git ls-files -co --exclude-standard | python3 -I -c '
import os, sys, tarfile
tag, out = sys.argv[1], sys.argv[2]
skip = ("tests/", "docs/media/", "dist/")
with tarfile.open(os.path.join(out, f"herdspace-{tag}.tar.gz"), "w:gz") as tar:
    for name in sorted(sys.stdin.read().splitlines()):
        if name.startswith(skip) or not os.path.isfile(name) or name in ("bootstrap.sh", "bin/hopen"):
            continue
        tar.add(name, arcname=f"herdspace-{tag}/{name}")
    tar.add(os.path.join(out, "bootstrap.sh"), arcname=f"herdspace-{tag}/bootstrap.sh")
    tar.add(os.path.join(out, "hopen.tagged"), arcname=f"herdspace-{tag}/bin/hopen")
' "$TAG" "$out"
rm -f "${out}/hopen.tagged"
(
  cd "$out"
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum ./*.tar.gz ./*.sh | sed 's|  ./|  |' >SHA256SUMS
  else
    shasum -a 256 ./*.tar.gz ./*.sh | sed 's|  ./|  |' >SHA256SUMS
  fi
)
ls -1 "$out"

# tools/release-notes.sh writes the notes: the link to the install steps, the
# section of CHANGELOG.md for this tag, and the list of the merged pull requests.
notes="dist/${TAG}.notes.md"
notes_status=0
tools/release-notes.sh "$TAG" --repo "$REPO" >"$notes" || notes_status=$?
case "$notes_status" in
  0) ;;
  3)
    if [ "$PUBLISH" -eq 1 ]; then
      echo "${HS_CHANGELOG:-CHANGELOG.md} has no section for ${TAG}. Add \"## [${TAG}] - <date>\" with the changes, and commit it." >&2
      exit 1
    fi
    echo "Note: ${HS_CHANGELOG:-CHANGELOG.md} has no section for ${TAG}, so ${notes} has no changes." >&2
    ;;
  *) exit 1 ;;
esac
echo "$notes"

if [ "$PUBLISH" -eq 1 ]; then
  pre=""
  case "$TAG" in *-*) pre="--prerelease" ;; esac
  # gh creates a draft, uploads the files, and then publishes it, so the
  # release works with immutable releases turned on.
  # The signed tag goes to GitHub first, and the release uses it.
  tools/sign-tag.sh "$TAG" "$head" || exit 1
  git push origin "refs/tags/${TAG}" || exit 1
  gh release create "$TAG" --repo "$REPO" --verify-tag $pre --title "$TAG" --notes-file "$notes" "${out}"/*
fi
