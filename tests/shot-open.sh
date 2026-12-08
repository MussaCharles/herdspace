#!/usr/bin/env bash
# shot-open.sh takes screenshots of hopen --open in real Ghostty, in a Herdr
# pane on a throwaway server, with sample projects (tests/demo-projects.sh):
# the picker, a filter, a folder that opens as a workspace with the tree, the
# recent list, and a workspace file. It presses the real keys: the prefix
# Alt+Space, then Shift+O. The files go to tests/.work/shots, and their names
# start with open.
# Usage: tests/shot-open.sh
OPEN_CMD=/home/tester/repo/tests/open-shell.sh
# shellcheck source=tests/lib-pair.sh
source "$(dirname "$0")/lib-pair.sh"
mkdir -p tests/.work/shots
pair_setup
# A folder of 5,000 files, to try the speed by hand in the shots.
srv_user bash -c 'mkdir -p ~/projects/data && cd ~/projects/data && seq 1 5000 | sed "s/^/file_/; s/$/.txt/" | xargs touch'
open_ghostty
WAIT=6 type_text 'herdr'
# type_only types text and does not press Enter.
type_only() { cli_user xdotool type --delay 80 "$1"; sleep 1.5; }
WAIT=2 type_text 'cd ~/projects'
# The picker, from the real key of Herdr.
key alt+space
WAIT=3 key shift+o
shot open-picker
type_only 'we'
shot open-filter
WAIT=6 key Tab
shot open-folder
# The recent list, and a folder with many files.
key alt+space
WAIT=3 key shift+o
shot open-recent
# shellcheck disable=SC2088 # The tilde is typed into the picker.
type_only '~/projects/data/'
shot open-large
key Escape
key Escape
# A workspace file. Its session is not this one, so the picker says how to see it.
key alt+space
WAIT=3 key shift+o
# shellcheck disable=SC2088
type_only '~/my-pr'
shot open-workspace-filter
WAIT=8 key Return
shot open-workspace
echo "RESULT exit=${status:-0}"
exit "${status:-0}"
