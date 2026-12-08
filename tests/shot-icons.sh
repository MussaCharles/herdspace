#!/usr/bin/env bash
# shot-icons.sh takes screenshots of the file icons in real Ghostty, in a Herdr
# pane on a throwaway server, with a sample project: the folder list of the
# viewer, the project tree, and quick open, in the dark mode or in the light
# mode. The light mode also gives Ghostty a light background, because Herdr
# does not paint the background of a pane. The files go to tests/.work/shots,
# and their names start with icons.
# Usage: tests/shot-icons.sh [dark|light]   The default is dark.
look="${1:-dark}"
[ "$look" = light ] && GHOSTTY_EXTRA="--background=#eff1f5 --foreground=#4c4f69"
OPEN_CMD=/home/tester/repo/tests/open-shell.sh
# shellcheck source=tests/lib-pair.sh
source "$(dirname "$0")/lib-pair.sh"
mkdir -p tests/.work/shots
pair_setup
# A sample project with many kinds of files and folders. node_modules and the
# log are ignored by git, and a few files are changed.
# shellcheck disable=SC2016 # The script runs in the server container.
srv_user bash -c '
  set -e
  mkdir -p ~/sample && cd ~/sample && git init -q
  mkdir -p src tests docs .github/workflows scripts assets node_modules/left-pad
  printf "def main():\n    print(1)\n" > src/main.py
  printf "export const x = 1;\n" > src/util.ts
  printf "fn main() {}\n" > src/lib.rs
  printf "import main\n" > tests/test_main.py
  printf "# Guide\n" > docs/guide.md
  printf "name: ci\n" > .github/workflows/ci.yml
  printf "#!/bin/sh\necho hi\n" > scripts/build.sh
  : > assets/logo.png
  : > assets/photo.jpg
  printf "{\"name\": \"sample\"}\n" > package.json
  printf "[package]\nname = \"sample\"\n" > Cargo.toml
  printf "FROM alpine\n" > Dockerfile
  printf "all:\n\techo ok\n" > Makefile
  printf "# Sample\n\nA sample project.\n" > README.md
  printf "MIT\n" > LICENSE
  printf "a,b\n1,2\n" > data.csv
  printf "debug: true\n" > config.yaml
  printf "KEY=value\n" > .env
  printf "plain text\n" > notes.txt
  : > archive.tar.gz
  printf "node_modules/\n*.log\n" > .gitignore
  : > node_modules/left-pad/index.js
  git add -A && git -c user.name=demo -c user.email=demo@example.invalid commit -qm first
  echo "# changed" >> README.md
  echo "x = 2" >> src/main.py
  : > src/new.go
  echo log > run.log'
open_ghostty
WAIT=6 type_text 'herdr'
if [ "$look" = light ]; then WAIT=4 type_text 'herdspace mode light'; fi
WAIT=4 type_text "clear; cd ~/sample && hopen --view ."
shot "icons-folder-$look"
WAIT=2 key q
WAIT=4 type_text 'clear; hopen --tree-here'
# Open the folders from the bottom up, so that the rows above stay in place:
# tests, src, docs, and assets, in the order of the list.
WAIT=1 key j j j j j j
WAIT=1 key l
WAIT=1 key k
WAIT=1 key l
WAIT=1 key k k k
WAIT=1 key l
WAIT=1 key k
WAIT=1 key l
WAIT=1 key j j
shot "icons-tree-$look"
WAIT=2 key q
WAIT=3 type_text 'clear; hopen --quick-open'
WAIT=4 key a
shot "icons-quick-open-$look"
WAIT=2 key Escape
echo "RESULT exit=${status:-0}"
exit "${status:-0}"
