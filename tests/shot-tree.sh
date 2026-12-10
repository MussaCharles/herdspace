#!/usr/bin/env bash
# shot-tree.sh takes screenshots of the project tree in real Ghostty, in a
# Herdr pane on a throwaway server, with a sample project: the tree next to a
# viewer, and the search (/) of the tree. It presses the real keys: Ctrl+Shift+B
# opens the tree. The files go to tests/.work/shots, and their names start with
# tree-. Run it in the background with a log, and look at each file.
# SHOTS=search, SHOTS=click, or SHOTS=reveal takes only that part.
# Usage: tests/shot-tree.sh
OPEN_CMD=/home/tester/repo/tests/open-shell.sh
# shellcheck source=tests/lib-pair.sh
source "$(dirname "$0")/lib-pair.sh"
mkdir -p tests/.work/shots
pair_setup
# A sample project with folders that are deeper than the tree pane is wide.
srv_user bash -c 'cd ~/projects/website && mkdir -p src/components/navigation src/components/forms src/services/payments docs/guides &&
  for f in src/components/navigation/main-menu.js src/components/navigation/breadcrumbs.js src/components/forms/contact-form.js src/components/forms/newsletter-signup.js src/services/payments/checkout-session.js docs/guides/deploying-the-website.md; do printf "export const name = \"%s\";\n" "$f" >"$f"; done'
open_ghostty
# type_only types text and does not press Enter.
type_only() { cli_user xdotool type --delay 80 "$1"; sleep 2; }
WAIT=6 type_text 'herdr'
WAIT=2 type_text 'cd ~/projects/website'
WAIT=4 key ctrl+shift+b
shot tree-open
if [ "${SHOTS:-all}" = all ] || [ "${SHOTS:-all}" = search ]; then
WAIT=2 key slash
type_only 'menu'
shot tree-search
WAIT=2 key Escape
shot tree-search-closed
fi
# click_row ROW clicks once on a row of the tree. The first row of the tree is at the top of the window, 18 pixels apart.
click_row() { cli_user xdotool mousemove --window "$win" 340 $((108 + 18 * ($1 - 1))) click 1; sleep 3; }
if [ "${SHOTS:-all}" = all ] || [ "${SHOTS:-all}" = click ]; then
  # One click opens a folder: the tree shows its entries at once.
  click_row 2
  shot tree-click-folder
  # One click on a file shows it in the viewer next to the tree.
  click_row 5
  shot tree-click-file
  # One click on an open folder closes it.
  click_row 2
  shot tree-click-close
fi
if [ "${SHOTS:-all}" = all ] || [ "${SHOTS:-all}" = reveal ]; then
  # Quick open shows a file that is deep in the project: the tree opens the folders down to it.
  WAIT=2 key alt+space
  WAIT=2 key f
  type_only 'checkout'
  WAIT=3 key Return
  shot tree-reveal
fi
echo "RESULT exit=${status:-0}"
exit "${status:-0}"
