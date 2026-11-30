#!/usr/bin/env bash
# shot-reader.sh takes screenshots of hopen --read in real Ghostty, in a Herdr
# pane on a throwaway server: the README with its images, a page further down,
# and a guide with the contents on the left. The files go to tests/.work/shots.
# Usage: tests/shot-reader.sh
OPEN_CMD=/home/tester/repo/tests/open-shell.sh
# shellcheck source=tests/lib-pair.sh
source "$(dirname "$0")/lib-pair.sh"
mkdir -p tests/.work/shots
pair_setup
open_ghostty
WAIT=6 type_text 'herdr'
WAIT=6 type_text 'cd ~/repo && hopen --read README.md'
shot reader-readme
WAIT=3 key space
shot reader-readme-page
WAIT=2 key q
WAIT=4 type_text 'hopen --read docs/files.md'
WAIT=2 key bracketright
WAIT=2 key bracketright
shot reader-guide
WAIT=2 key slash
TYPE_DELAY=60 WAIT=3 type_text 'neovim'
shot reader-search
WAIT=2 key q
echo "RESULT exit=${status:-0}"
exit "${status:-0}"
