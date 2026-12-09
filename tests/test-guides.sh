#!/usr/bin/env bash
# test-guides.sh checks the index of the task guides: each file of the guides
# folder (except the index) must be linked from the index with a line of text,
# and each file that the index links must exist. It also checks that the
# documentation index, the README, and the user skill link or name the guides.
# Usage: tests/test-guides.sh [ROOT]   ROOT is the repository (default: this one).
ROOT="${1:-$(cd "$(dirname "$0")/.." && pwd)}"
cd "$ROOT" || exit 1
python3 -I - <<'PY'
import os, re, sys

failures = 0
def result(ok, text):
    global failures
    print(("PASS " if ok else "FAIL ") + text)
    if not ok:
        failures += 1

folder = "docs/guides"
index = os.path.join(folder, "README.md")
if not os.path.isfile(index):
    result(False, f"{index} exists")
    sys.exit(1)
text = open(index, encoding="utf-8").read()
listed = {}
for line in text.splitlines():
    match = re.match(r"^- \[([^\]]+)\]\(([^)#\s]+\.md)\)(.*)$", line)
    if match:
        listed[match.group(2)] = match.group(3)

files = sorted(f for f in os.listdir(folder) if f.endswith(".md") and f != "README.md")
for name in files:
    result(name in listed, f"{name} is listed in the index")
    if name in listed:
        result(listed[name].startswith(": ") and len(listed[name]) > 12, f"{name} has a line of text in the index")
    result(re.match(r"^[a-z0-9]+\.md$", name) is not None, f"{name} is named <area>.md")
    result(open(os.path.join(folder, name), encoding="utf-8").read().startswith("# Working with "), f"{name} has a title that starts with Working with")
for name in sorted(listed):
    result(os.path.isfile(os.path.join(folder, name)), f"{name}, which the index names, exists")

def has(path, needle):
    return os.path.isfile(path) and needle in open(path, encoding="utf-8").read()

result(has("docs/README.md", "guides/README.md"), "docs/README.md links the index")
result(has("README.md", "docs/guides/README.md"), "README.md links the index")
skill = "skills/herdspace/SKILL.md"
result(has(skill, "docs/guides/"), "the user skill points to docs/guides/")
for name in files:
    result(has(skill, name), f"the user skill names {name}")
sys.exit(1 if failures else 0)
PY
