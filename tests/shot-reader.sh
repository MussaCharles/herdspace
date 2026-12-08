#!/usr/bin/env bash
# shot-reader.sh takes screenshots of hopen --read in real Ghostty, in a Herdr
# pane on a throwaway server: the README with its images, a page further down,
# a guide with the contents on the left, the contents made wider with >, and a
# search, then tests/reader-images.md, a page with many images, during and
# after a fast scroll. The files go to tests/.work/shots. WIDE=1 opens a wide window, as on
# an external monitor, and the names of its files start with reader-wide.
# Usage: tests/shot-reader.sh
OPEN_CMD=/home/tester/repo/tests/open-shell.sh
# shellcheck source=tests/lib-pair.sh
source "$(dirname "$0")/lib-pair.sh"
mkdir -p tests/.work/shots
P=reader
if [ "${WIDE:-0}" = 1 ]; then
  export SCREEN_SIZE=2560x1000 WINDOW_COLS=300 WINDOW_ROWS=44
  P=reader-wide
fi
pair_setup
open_ghostty
WAIT=6 type_text 'herdr'
WAIT=6 type_text 'cd ~/repo && hopen --read README.md'
shot $P-readme
WAIT=3 key space
shot $P-readme-page
WAIT=2 key q
WAIT=4 type_text 'hopen --read docs/files.md'
WAIT=2 key bracketright
WAIT=2 key bracketright
shot $P-guide
WAIT=1 key greater
WAIT=2 key greater
shot $P-contents-wide
WAIT=1 key less
WAIT=2 key less
WAIT=2 key slash
TYPE_DELAY=60 WAIT=3 type_text 'viewer'
shot $P-search
WAIT=2 key q
WAIT=1 type_text 'hopen --read tests/reader-images.md'
shot $P-images-start
# A fast scroll: 80 lines down with no wait, as a held key or a fast wheel does.
down=()
for _ in $(seq 80); do down+=(j); done
cli_user xdotool key --clearmodifiers --delay 15 "${down[@]}"
WAIT=1 key --delay 15 space space b space
shot $P-images-fast
sleep 3
shot $P-images-after
WAIT=1 key --delay 15 G g G
sleep 3
shot $P-images-end
WAIT=2 key t
shot $P-images-hidden
WAIT=2 key q
echo "RESULT exit=${status:-0}"
exit "${status:-0}"
