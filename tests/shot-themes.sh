#!/usr/bin/env bash
# shot-themes.sh takes screenshots of the viewer, the project tree, and the
# Markdown reader in a theme of Herdr, in real Ghostty, in a Herdr pane on a
# throwaway server, with a sample project. Ghostty gets the background and the
# text color of the theme, because Herdr does not paint the background of a
# pane. The files go to tests/.work/shots, and their names start with themes.
# Usage: tests/shot-themes.sh THEME        For example catppuccin or one-light.
#        tests/shot-themes.sh live FROM TO The viewer in the theme FROM, and
#                                          after "herdspace theme TO" in a pane
#                                          next to it: the open viewer draws again.
theme="${1:?Usage: tests/shot-themes.sh THEME | live FROM TO}"
from="$theme"
[ "$theme" = live ] && from="${2:?FROM}"
to="${3:-}"
colors="$(cd "$(dirname "$0")/.." && python3 -B -c "
import sys
sys.path.insert(0, 'lib')
from hopen import mode
p = mode.palette('$from')
print(p['bg'], p['fg'])")"
GHOSTTY_EXTRA="--background=${colors% *} --foreground=${colors#* }"
OPEN_CMD=/home/tester/repo/tests/open-shell.sh
# shellcheck source=tests/lib-pair.sh
source "$(dirname "$0")/lib-pair.sh"
mkdir -p tests/.work/shots
pair_setup
# A sample project: a module of hopen with a changed, an added, and a removed
# block, a few folders, and a Markdown guide.
# shellcheck disable=SC2016 # The script runs in the server container.
srv_user bash -c '
  set -e
  mkdir -p ~/sample && cd ~/sample && git init -q
  cp ~/repo/lib/hopen/pager.py app.py
  git add app.py && git -c user.name=demo -c user.email=demo@example.invalid commit -qm first
  python3 - <<PY
lines = open("app.py").read().split("\n")
lines[252] = lines[252].replace("start + lines", "start + lines * 2")
lines[266:266] = ["        # A short glide still moves one row each frame.", "        steps = max(1, abs(left) // 2)"]
del lines[282:285]
open("app.py", "w").write("\n".join(lines))
PY
  mkdir -p src tests docs build scripts
  cp ~/repo/lib/hopen/cells.py src/cells.py
  cp ~/repo/lib/hopen/ui.py src/ui.py
  printf "import cells\n" > tests/test_cells.py
  printf "#!/bin/sh\necho build\n" > scripts/build.sh
  cp ~/repo/docs/files.md docs/guide.md
  cp ~/repo/docs/files.md README.md
  printf "build/\n*.log\n" > .gitignore
  printf "{\"name\": \"sample\"}\n" > package.json
  printf "FROM alpine\n" > Dockerfile
  git add .gitignore README.md src docs tests scripts package.json Dockerfile && git -c user.name=demo -c user.email=demo@example.invalid commit -qm more
  echo "# A new line." >> src/ui.py
  : > build/out.o
  echo log > run.log'
open_ghostty
WAIT=6 type_text 'herdr'
if [ "$theme" = live ]; then
  WAIT=4 type_text "herdspace theme $from"
  WAIT=4 type_text 'clear; cd ~/sample && hopen --view app.py:248'
  shot "themes-live-$from"
  # Split the pane on the right with the prefix, and change the theme there.
  WAIT=2 key alt+space
  WAIT=3 key v
  WAIT=4 type_text "herdspace theme $to"
  WAIT=4 key alt+Left
  shot "themes-live-$to"
else
  WAIT=4 type_text "herdspace theme $theme"
  WAIT=4 type_text 'clear; cd ~/sample && hopen --view app.py:248'
  shot "themes-viewer-$theme"
  WAIT=2 key q
  WAIT=4 type_text 'clear; hopen --tree-here'
  # Open the folders from the bottom up, so that the rows above stay in place:
  # tests, src, and docs.
  WAIT=1 key j j j j
  WAIT=1 key l
  WAIT=1 key k
  WAIT=1 key l
  WAIT=1 key k k
  WAIT=1 key l
  WAIT=1 key j j
  shot "themes-tree-$theme"
  WAIT=2 key q
  WAIT=4 type_text 'clear; hopen --read README.md --line 60 --no-images'
  shot "themes-reader-$theme"
  WAIT=2 key q
fi
echo "RESULT exit=${status:-0}"
exit "${status:-0}"
