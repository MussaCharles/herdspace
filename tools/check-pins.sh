#!/usr/bin/env bash
# check-pins.sh compares the pinned downloads in tools/versions.tsv and
# tools/versions.env with the latest releases. It runs tools/update-versions.sh
# on a copy, so the files of the repository do not change.
# A git pin of the shell (Oh My Zsh, Powerlevel10k, the zsh plugins) counts
# as old when its commit is more than SHELL_PIN_MAX_AGE_DAYS days old (30).
#
# Usage: tools/check-pins.sh [--issue]
#   With no option, it prints a report, and it exits 1 if a pin is old.
#   --issue opens an issue with the report, or updates the open one, with gh.
#   The weekly workflow .github/workflows/pins.yml uses it.
# Set GITHUB_TOKEN if GitHub limits the number of requests.
set -euo pipefail
cd "$(dirname "$0")/.."
ISSUE=0
[ "${1:-}" = "--issue" ] && ISSUE=1
TITLE="Pinned tools have newer releases"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cp tools/update-versions.sh tools/versions.tsv tools/versions.env "$work/"
"$work/update-versions.sh" >/dev/null

report="$(python3 -I - tools "$work" <<'PY'
import datetime, json, os, re, sys, urllib.request

old_dir, new_dir = sys.argv[1], sys.argv[2]

def releases(path):
    found = {}
    for line in open(f"{path}/versions.tsv", encoding="utf-8"):
        name, version = line.split("\t")[:2]
        found[name] = version
    return found

def refs(path):
    found = {}
    for line in open(f"{path}/versions.env", encoding="utf-8"):
        if "=" in line and not line.startswith("#"):
            key, value = line.strip().split("=", 1)
            found[key] = value
    return found

# These git pins follow a branch that changes almost each day. A new commit
# there is listed for information. It counts as an old pin only when the
# pinned commit is more than SHELL_PIN_MAX_AGE_DAYS days old (30 by default),
# so that a herdspace release brings the updates of the shell, and the shell
# itself never asks.
INFO_ONLY = {"OHMYZSH_REF", "POWERLEVEL10K_REF", "ZSH_AUTOSUGGESTIONS_REF", "ZSH_SYNTAX_HIGHLIGHTING_REF"}
MAX_AGE = datetime.timedelta(days=int(os.environ.get("SHELL_PIN_MAX_AGE_DAYS", "30")))
REPOS = dict(re.findall(r'\("([A-Z0-9_]+_REF)", "([^"]+)"', open(f"{old_dir}/update-versions.sh", encoding="utf-8").read()))

def commit_date(key, sha):
    """The date of the commit SHA of the pin KEY, or None."""
    request = urllib.request.Request(f"https://api.github.com/repos/{REPOS[key]}/commits/{sha}")
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            date = json.load(response)["commit"]["committer"]["date"]
    except (OSError, ValueError, KeyError):
        return None
    return datetime.datetime.fromisoformat(date.replace("Z", "+00:00"))

def too_old(key, sha):
    date = commit_date(key, sha)
    return bool(date) and datetime.datetime.now(datetime.timezone.utc) - date > MAX_AGE
old_rel, new_rel = releases(old_dir), releases(new_dir)
old_ref, new_ref = refs(old_dir), refs(new_dir)
rows, info = [], []
for name in sorted(new_rel):
    if old_rel.get(name) != new_rel[name]:
        rows.append(f"| {name} | {old_rel.get(name, '-')} | {new_rel[name]} |")
for key in sorted(new_ref):
    if old_ref.get(key) != new_ref[key]:
        line = f"| {key} | {old_ref.get(key, '-')[:12]} | {new_ref[key][:12]} |"
        (info if key in INFO_ONLY and not too_old(key, old_ref.get(key, "")) else rows).append(line)
if rows:
    print("These pins have a newer release or commit:\n")
    print("| Pin | Pinned | Latest |\n|-----|--------|--------|")
    print("\n".join(rows))
    if info:
        print("\nThese git pins follow a branch that changes often. They are here for information:\n")
        print("| Pin | Pinned | Latest |\n|-----|--------|--------|")
        print("\n".join(info))
    print("\nTo update, run `tools/update-versions.sh`, review the result, run the tests, and open a pull request. See the herdspace-bootstrap skill.")
PY
)"

if [ -z "$report" ]; then
  echo "Each pin is the latest release that is at least ${PIN_MIN_AGE_DAYS:-7} days old."
  exit 0
fi
printf '%s\n' "$report"
[ "$ISSUE" -eq 1 ] || exit 1

number="$(gh issue list --state open --search "\"${TITLE}\" in:title" --json number,title -q ".[] | select(.title == \"${TITLE}\") | .number" | head -n 1)"
if [ -n "$number" ]; then
  gh issue edit "$number" --body "$report" >/dev/null
  echo "Updated issue #${number}."
else
  gh issue create --title "$TITLE" --body "$report"
fi
