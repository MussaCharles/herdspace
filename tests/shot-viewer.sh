#!/usr/bin/env bash
# shot-viewer.sh takes screenshots of hopen --view in real Ghostty, in a Herdr
# pane on a throwaway server, with a sample git repository: the syntax colors
# and the marks of the changes, a search, the next change with ], and the light
# mode. Then the folder list of hopen --view FOLDER: the marks of the changes,
# a file shown from the list, and the ignored entries. The files go to
# tests/.work/shots, and their names start with viewer, reader, or folder.
# D in the viewer shows the three modes of the git changes (viewer-diff-colors, viewer-diff-strip).
# It also drags the mouse in the viewer, and takes the screenshots viewer-select and viewer-select-word.
# gs, go, and zM in the viewer give viewer-symbols, viewer-outline, and viewer-folds.
# The syntax styles give viewer-style-* (the viewer, in both styles, a dark and a light theme), and the folder list, the tree, and the reader in the Neovim style.
# Usage: tests/shot-viewer.sh           All the screenshots.
#        SHOTS=folder tests/shot-viewer.sh   Only the folder list.
#        SHOTS=symbols tests/shot-viewer.sh  Only the symbols, the outline, and the folds.
#        SHOTS=style tests/shot-viewer.sh    Only the two syntax styles, in a dark and a light theme.
OPEN_CMD=/home/tester/repo/tests/open-shell.sh
# shellcheck source=tests/lib-pair.sh
source "$(dirname "$0")/lib-pair.sh"
mkdir -p tests/.work/shots
pair_setup
# A sample repository: a module of hopen, committed, and then changed: a
# changed line, added lines, and removed lines, near each other.
# shellcheck disable=SC2016 # The script runs in the server container.
srv_user bash -c '
  set -e
  mkdir -p ~/sample && cd ~/sample && git init -q
  cp ~/repo/lib/hopen/pager.py app.py
  git add app.py && git -c user.name=demo -c user.email=demo@example.invalid commit -qm first
  python3 - <<PY
lines = open("app.py").read().split("\n")
lines[271] = lines[271].replace("settings.get", "settings.pop")
lines[266:266] = ["        # A short glide still moves one row each frame.", "        steps = max(1, abs(left) // 2)"]
del lines[276:278]
open("app.py", "w").write("\n".join(lines))
PY
  printf "def hello(name):\n    return f\"Hello, {name}!\"\n" > new.py
  mkdir -p lib docs build
  cp ~/repo/lib/hopen/cells.py lib/cells.py
  cp ~/repo/lib/hopen/ui.py lib/ui.py
  cp ~/repo/docs/files.md docs/files.md
  mkdir -p docs/guides/administration/configuration/environments/production/regional-clusters
  cp ~/repo/lib/hopen/cells.py docs/guides/administration/configuration/environments/production/regional-clusters/deployment_settings.py
  printf "build/\n*.log\n" > .gitignore
  printf "# Sample\n\nA sample project.\n" > README.md
  git add .gitignore README.md lib docs && git -c user.name=demo -c user.email=demo@example.invalid commit -qm more
  echo "# A new line." >> lib/ui.py
  : > build/out.o
  echo log > run.log'
open_ghostty
WAIT=6 type_text 'herdr'
if [ "${SHOTS:-all}" = all ]; then
WAIT=4 type_text 'cd ~/sample && hopen --view app.py:248'
shot viewer-dark
WAIT=2 key shift+d
shot viewer-diff-colors
WAIT=2 key shift+d
shot viewer-diff-strip
WAIT=2 key shift+d
# A drag with the left button selects text, and the release copies it. The mouse
# goes through Ghostty and Herdr to the viewer, as it does for a person.
drag() { # FROM_X FROM_Y TO_X TO_Y: pixels in the window (a screenshot of the window can be smaller)
  cli_user xdotool mousemove --window "$win" "$1" "$2" mousedown 1; sleep 0.4
  cli_user xdotool mousemove --window "$win" "$(( ($1 + $3) / 2 ))" "$(( ($2 + $4) / 2 ))"; sleep 0.4
  cli_user xdotool mousemove --window "$win" "$3" "$4"; sleep 0.4
  cli_user xdotool mouseup 1; sleep 1.5
}
drag 406 208 644 250
shot viewer-select
cli_user xdotool mousemove --window "$win" 575 331 click --repeat 2 --delay 120 1; sleep 1.5
shot viewer-select-word
key Escape
WAIT=2 key shift+g
shot viewer-end
WAIT=2 key g
WAIT=2 key bracketright
WAIT=2 key bracketright
shot viewer-next-change
WAIT=1 key slash
TYPE_DELAY=60 WAIT=3 type_text 'glide'
shot viewer-search
WAIT=2 key q
WAIT=3 type_text 'hopen --view new.py'
shot viewer-untracked
WAIT=2 key q
WAIT=3 type_text 'hopen --view lib/ui.py'
shot viewer-path
WAIT=2 key q
WAIT=3 type_text 'hopen --view docs/guides/administration/configuration/environments/production/regional-clusters/deployment_settings.py'
shot viewer-path-shrunk
WAIT=2 key q
WAIT=3 type_text 'hopen --read docs/files.md'
shot reader-path
drag 560 180 760 198
shot reader-select
WAIT=2 key Escape
WAIT=3 key m
shot reader-source
WAIT=3 key m
WAIT=2 key q
WAIT=4 type_text 'herdspace mode light'
WAIT=4 type_text 'clear; hopen --view app.py:248'
shot viewer-light
WAIT=2 key q
WAIT=4 type_text 'herdspace mode dark'
fi
if [ "${SHOTS:-all}" = all ] || [ "${SHOTS:-all}" = symbols ]; then
WAIT=4 type_text 'clear; cd ~/sample && hopen --view app.py:1'
WAIT=2 key g
WAIT=2 key s
cli_user xdotool type --delay 60 'glide'; sleep 2
shot viewer-symbols
WAIT=2 key Escape
WAIT=2 key g
WAIT=2 key o
shot viewer-outline
WAIT=2 key g
WAIT=2 key o
WAIT=2 key z
WAIT=2 key shift+m
shot viewer-folds
WAIT=2 key q
fi
if [ "${SHOTS:-all}" = all ] || [ "${SHOTS:-all}" = style ]; then
for theme in tokyo-night tokyo-night-day; do
  WAIT=4 type_text "clear; cd ~/sample && hopen --theme $theme >/dev/null && hopen --syntax-style herdspace >/dev/null && hopen --view app.py:248"
  shot viewer-style-herdspace-$theme
  WAIT=2 key q
  WAIT=4 type_text "clear; hopen --syntax-style neovim >/dev/null && hopen --view app.py:248"
  shot viewer-style-neovim-$theme
  WAIT=1 key slash
  TYPE_DELAY=60 WAIT=3 type_text 'glide'
  shot viewer-style-neovim-search-$theme
  WAIT=2 key Escape
  WAIT=2 key z
  WAIT=2 key shift+m
  shot viewer-style-neovim-folds-$theme
  WAIT=2 key q
done
WAIT=4 type_text "clear; hopen --theme tokyo-night >/dev/null && hopen --view ."
shot folder-style-neovim
WAIT=2 key q
WAIT=4 type_text "clear; hopen --read docs/files.md"
shot reader-style-neovim
WAIT=2 key q
WAIT=4 type_text "clear; hopen --tree-here ."
shot tree-style-neovim
WAIT=2 key q
WAIT=4 type_text "clear; hopen --syntax-style herdspace >/dev/null; hopen --theme herdr >/dev/null"
fi
if [ "${SHOTS:-all}" != symbols ] && [ "${SHOTS:-all}" != style ]; then
WAIT=4 type_text 'clear; cd ~/sample && hopen --view .'
shot folder-list
WAIT=1 key j
WAIT=1 key j
WAIT=1 key j
WAIT=3 key Return
shot folder-file
WAIT=3 key q
shot folder-back
WAIT=3 key i
shot folder-ignored
WAIT=2 key q
fi
echo "RESULT exit=${status:-0}"
exit "${status:-0}"
