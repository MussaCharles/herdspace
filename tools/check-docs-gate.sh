#!/usr/bin/env bash
# check-docs-gate.sh is the mechanical part of the docs gate of AGENTS.md. If a
# file that a person sees (bin/hopen, bin/herdspace, lib/hopen/, lib/herdspace/,
# or config/) changed between two commits, a reference page (docs/*.md) and a
# task guide (docs/guides/) must have changed in the same range. It cannot know
# that the change is right, so the release steps also list a manual check of
# each CHANGELOG entry against the docs.
# Usage: tools/check-docs-gate.sh FROM [TO]   TO is HEAD by default.
set -uo pipefail
from="${1:-}"
to="${2:-HEAD}"
[ -n "$from" ] || { echo "Usage: tools/check-docs-gate.sh FROM [TO]" >&2; exit 2; }
code="$(git diff --name-only "$from" "$to" -- bin/hopen bin/herdspace lib/hopen lib/herdspace config)"
[ -n "$code" ] || { echo "Docs gate: no file of a feature changed since ${from}."; exit 0; }
reference="$(git diff --name-only "$from" "$to" -- ':(glob)docs/*.md')"
guides="$(git diff --name-only "$from" "$to" -- 'docs/guides/*.md')"
status=0
if [ -z "$reference" ]; then
  echo "Docs gate: features changed since ${from}, but no reference page in docs/ did." >&2
  status=1
fi
if [ -z "$guides" ]; then
  echo "Docs gate: features changed since ${from}, but no guide in docs/guides/ did." >&2
  status=1
fi
[ "$status" -eq 0 ] && echo "Docs gate: features, reference pages, and guides all changed since ${from}. Now check each CHANGELOG entry by hand."
exit "$status"
