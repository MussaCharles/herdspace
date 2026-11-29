#!/usr/bin/env bash
# run-client-linux.sh tests a Linux client with real Ghostty keys. One container
# is a server and one is a client with a virtual display. The test connects them
# with SSH, presses real keys, and saves screenshots in tests/.work/shots.
#
# Usage: tests/run-client-linux.sh
# Set FULL=1 for the Neovim language tools. Set CLIENT_BASE to test another image.
# shellcheck source=tests/lib-pair.sh
source "$(dirname "$0")/lib-pair.sh"

pair_setup
grep -E '\[(warn|err)\]' tests/.work/client.log | cut -c1-160
if cli_user grep -q 'ctrl+alt+shift+t=new_tab' /home/tester/.config/ghostty/config.ghostty; then pass 'ghostty configuration'; else fail 'ghostty configuration'; fi
# The client setup needs no server: it does not connect to one, and copies
# nothing to it. The key checks below run over SSH with TERM=xterm-256color.
if ! grep -qi 'terminal description\|SSH connection' tests/.work/client.log; then pass 'the client setup does not connect to a server'; else fail 'the client setup does not connect to a server'; fi
if cli_user grep -q 'BOOTSTRAP_PROMPT_COLOR=166' /home/tester/.config/herdspace/env.zsh; then pass 'client prompt color'; else fail 'client prompt color'; fi
if cli_user tests/test-idempotent.sh bootstrap.sh /home/tester/.config/herdspace/extras.zsh client --server my-server >tests/.work/client-idem.log 2>&1; then pass 'idempotent client, also with the old --server option'; else fail 'idempotent client, also with the old --server option'; fi
if cli_user grep -q -- '--server' /home/tester/.local/share/herdspace/last-setup; then fail 'the saved setup drops --server'; else pass 'the saved setup drops --server'; fi
grep -E '^(FAIL|RESULT)' tests/.work/client-idem.log | cut -c1-170

# Real Ghostty, real key presses, over SSH.
open_ghostty
# shellcheck disable=SC2016 # These commands run on the server.
tabs() { srv_user bash -c 'HERDR_SESSION=my-projects herdr tab list --workspace "$(HERDR_SESSION=my-projects herdr workspace list | python3 -c "import json,sys; print([w for w in json.load(sys.stdin)[\"result\"][\"workspaces\"] if w[\"focused\"]][0][\"workspace_id\"])")" | python3 -c "import json,sys; print(len(json.load(sys.stdin)[\"result\"][\"tabs\"]))"'; }
panes() { srv_user bash -c 'HERDR_SESSION=my-projects herdr pane list | python3 -c "import json,sys; print(len(json.load(sys.stdin)[\"result\"][\"panes\"]))"'; }
focused() { srv_user bash -c 'HERDR_SESSION=my-projects herdr workspace list | python3 -c "import json,sys; print([w[\"label\"] for w in json.load(sys.stdin)[\"result\"][\"workspaces\"] if w[\"focused\"]][0])"'; }
shot sessions

before="$(tabs)"
key ctrl+shift+t
after="$(tabs)"
if [ "$after" = "$((before + 1))" ]; then pass 'Ctrl+Shift+T opens a Herdr tab'; else fail "Ctrl+Shift+T opens a Herdr tab: ${before} ${after}"; fi
key ctrl+shift+w
now="$(tabs)"
if [ -n "$now" ] && [ "$now" = "$before" ]; then pass 'Ctrl+Shift+W closes a Herdr tab'; else fail "Ctrl+Shift+W closes a Herdr tab: ${before} ${now}"; fi
key super+t
after="$(tabs)"
if [ "$after" = "$((before + 1))" ]; then pass 'Super+T (the Cmd key path) reaches Herdr'; else fail "Super+T reaches Herdr: ${before} ${after}"; fi
key ctrl+shift+w
start="$(focused)"
key ctrl+Down
moved="$(focused)"
if [ -n "$moved" ] && [ "$start" != "$moved" ]; then pass 'Ctrl+Down changes the workspace'; else fail "Ctrl+Down changes the workspace: ${start}"; fi
[ "$moved" = website ] || { echo "focused workspace is ${moved}"; }

# The prefix: Alt+Space, then V, splits the pane. Alt+Space reaches Herdr
# through Ghostty and SSH. Herdr leaves the prefix mode after a short time, so
# the second key follows at once.
panes_before="$(panes)"
WAIT=0.3 key alt+space; key v
panes_after="$(panes)"
if [ -n "$panes_after" ] && [ "$panes_after" = "$((panes_before + 1))" ]; then pass 'Alt+Space, then V, splits the pane'; else fail "Alt+Space, then V, splits the pane: ${panes_before} ${panes_after}"; fi
type_text 'clear; cd src && ls'
WAIT=0.3 key alt+space; key h
type_text 'clear; git status --short'
sleep 1
shot panes
# herdspace prefix changes the key of the attached client at once.
srv_user herdspace prefix ctrl+s >/dev/null 2>&1
panes_before="$(panes)"
WAIT=0.3 key ctrl+s; key v
panes_after="$(panes)"
if [ -n "$panes_after" ] && [ "$panes_after" = "$((panes_before + 1))" ]; then pass 'herdspace prefix changes the key of the attached client'; else fail "herdspace prefix changes the key of the attached client: ${panes_before} ${panes_after}"; fi
WAIT=0.3 key ctrl+s; key x
srv_user herdspace prefix default >/dev/null 2>&1
WAIT=16 type_text 'clear; nvim .'
key j; key j; WAIT=4 key j
shot neovim
key colon; WAIT=3 type_text 'qa!'
WAIT=5 key ctrl+shift+g
shot lazygit
case "$(srv_user bash -c 'pgrep -c lazygit')" in 0|'') fail 'Ctrl+Shift+G opens lazygit' ;; *) pass 'Ctrl+Shift+G opens lazygit' ;; esac
key q
WAIT=5 key ctrl+shift+p
shot palette
case "$(srv_user bash -c 'pgrep -fc "[h]open.*palette"')" in 0|'') fail 'Ctrl+Shift+P opens the hopen palette' ;; *) pass 'Ctrl+Shift+P opens the hopen palette' ;; esac
key Escape
WAIT=3 key ctrl+shift+k
shot go-to
key Escape

# --keep-terminal-keys keeps the keys of Ghostty, and a later run keeps the choice.
cfg=/home/tester/.config/ghostty/config.ghostty
cli_user ./bootstrap.sh client --keep-terminal-keys >/dev/null 2>&1 || fail 'keys: terminal run'
if cli_user grep -q unbind "$cfg"; then fail 'keys: terminal keys in Ghostty'; else pass 'keys: terminal keys in Ghostty'; fi
if cli_user ./bootstrap.sh client --check >/dev/null 2>&1; then pass 'keys: a later check keeps the choice'; else fail 'keys: a later check keeps the choice'; fi
cli_user ./bootstrap.sh client --use-herdspace-keys >/dev/null 2>&1 || fail 'keys: herdspace run'
if cli_user grep -q 'ctrl+shift+t=unbind' "$cfg"; then pass 'keys: herdspace keys again'; else fail 'keys: herdspace keys again'; fi
echo "RESULT exit=${status}"
exit "$status"
