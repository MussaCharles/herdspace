#!/usr/bin/env bash
# shot-workspaces.sh takes screenshots of the workspace icons in real Ghostty,
# in a Herdr pane on a throwaway server, with sample projects
# (tests/demo-projects.sh): the sidebar with a list, a VS Code workspace file,
# and one folder, hopen --list, and the picker. The files go to
# tests/.work/shots, and their names start with workspaces.
# Usage: tests/shot-workspaces.sh
OPEN_CMD=/home/tester/repo/tests/open-shell.sh
# shellcheck source=tests/lib-pair.sh
source "$(dirname "$0")/lib-pair.sh"
mkdir -p tests/.work/shots
pair_setup
# A list with its own icons: one project with an emoji, one with no icon.
srv_user bash -c 'mkdir -p ~/team && cat >~/team/herdspace.toml <<TOML
parent_workspace = false

[[project]]
name = "website"
path = "~/projects/website"
icon = "🌐"

[[project]]
name = "api"
path = "~/projects/api"

[[project]]
name = "docs"
path = "~/projects/docs"
icon = "none"
TOML'
open_ghostty
WAIT=6 type_text 'herdr'
WAIT=2 type_text 'hopen team --no-attach'
WAIT=4 type_text 'hopen my-projects --no-attach'
WAIT=3 type_text 'cd ~/projects/docs && hopen .'
shot workspaces-sidebar
WAIT=2 type_text 'clear; hopen --list'
shot workspaces-list
key alt+space
WAIT=3 key shift+o
shot workspaces-picker
echo "RESULT exit=${status:-0}"
exit "${status:-0}"
