#!/usr/bin/env bash
# run-macos.sh tests the macOS scripts on a Mac. A container cannot run macOS,
# so the test uses a temporary home folder and stub commands. Stubs replace the
# commands that change the system, so the real account does not change.
#
# The test needs Homebrew with the tools installed.
# Usage: tests/run-macos.sh [server|client|prereqs|keys|both|partial|upgrade]...   Default: server client prereqs keys both
# upgrade installs each older release (UPGRADE_TAGS, default "0.32.0 0.31.0 0.30.1"), changes one file
# of its Neovim configuration, and updates to this folder: the update must remove the
# Neovim of herdspace, and keep a Homebrew Neovim that was there before the first setup.
# It downloads the old releases, and their Neovim plugins, so it is not in the default list.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
[ "$(uname -s)" = Darwin ] || { echo 'This test runs only on macOS.'; exit 1; }
[ "$#" -gt 0 ] || set -- server client prereqs keys both

# A Unix socket path has a short limit, so the home folder must have a short path.
TEST_HOME="$(mktemp -d /tmp/hbt.XXXXXX)"
STUBS="${TEST_HOME}/stubs"
CALLS="${TEST_HOME}/calls.log"
mkdir -p "$STUBS" "${TEST_HOME}/home/.claude" "${TEST_HOME}/home/.pi/agent/extensions"
# hopen needs Python 3.11 or later. The test uses the newest Homebrew Python.
for py in /opt/homebrew/bin/python3.1[1-9]; do
  [ -x "$py" ] && ln -sf "$py" "${STUBS}/python3"
done
[ -e "${STUBS}/python3" ] || { echo "FAIL this test needs Python 3.11 or later from Homebrew: brew install python"; exit 1; }
# The Homebrew folder of the stub, so that the prerequisites step finds it writable.
mkdir -p "${TEST_HOME}/brew/Cellar" "${TEST_HOME}/brew/bin"

for name in defaults chsh activate-stub; do
  cat >"${STUBS}/${name}" <<STUB
#!/bin/sh
echo "${name} \$*" >>"${CALLS}"
exit 0
STUB
done
cat >"${STUBS}/launchctl" <<STUB
#!/bin/sh
echo "launchctl \$*" >>"${CALLS}"
[ "\$1" = bootstrap ] && touch "${TEST_HOME}/loaded"
if [ "\$1" = print ]; then [ -f "${TEST_HOME}/loaded" ]; exit \$?; fi
exit 0
STUB
# The client setup must not connect to a server. The stub ssh logs each call.
cat >"${STUBS}/ssh" <<STUB
#!/bin/sh
echo "ssh \$*" >>"${CALLS}"
exit 0
STUB
cat >"${STUBS}/brew" <<STUB
#!/bin/sh
echo "brew \$* NO_ASK=\${HOMEBREW_NO_ASK:-}" >>"${CALLS}"
case "\$1" in
  shellenv) exit 0 ;;
  --prefix) echo "${TEST_HOME}/brew"; exit 0 ;;
  list)
    if [ "\$2" = --formula ]; then cat "${TEST_HOME}/brew-installed" 2>/dev/null; fi
    if [ "\$2" = --cask ] && [ -n "\${STUB_NO_GHOSTTY:-}" ]; then exit 1; fi
    exit 0
    ;;
  install)
    shift
    for f in "\$@"; do echo "\$f" >>"${TEST_HOME}/brew-installed"; done
    ;;
  uninstall)
    shift
    for f in "\$@"; do
      case "\$f" in --*) ;; *) grep -vx "\$f" "${TEST_HOME}/brew-installed" >"${TEST_HOME}/brew-installed.new"; mv "${TEST_HOME}/brew-installed.new" "${TEST_HOME}/brew-installed" ;; esac
    done
    ;;
esac
exit 0
STUB
printf '#!/bin/sh\nexit 0\n' >"${STUBS}/claude"
cp "${STUBS}/claude" "${STUBS}/pi"
chmod 755 "${STUBS}"/*

run() {
  env -i HOME="${TEST_HOME}/home" USER="$(id -un)" LANG=en_US.UTF-8 TERM=xterm-256color \
    PATH="${STUBS}:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin" \
    ACTIVATE_SETTINGS="${STUBS}/activate-stub" "$@"
}

# sandbox_procs prints the process ids of each process that still belongs to
# the sandbox home: its command line or its environment names the folder TEST_HOME/home. A
# Herdr server has the home only in its environment, and a plugin program of
# Herdr (Auto Title) only in its path. ps eww adds the environment to each line.
sandbox_procs() {
  local snapshot="${TEST_HOME}.ps"
  ps eww -ax >"$snapshot" 2>/dev/null
  grep -F -- "${TEST_HOME}/home" "$snapshot" | awk -v me="$$" '$1 != me { print $1 }'
  rm -f "$snapshot"
}

# stop_sandbox stops the Herdr server of the sandbox, and then the plugin
# programs that it started (Herdr starts a plugin once and forgets it, so a
# plugin outlives its server, issue 519). It then fails the test for each
# process of the sandbox home that is still running, and ends it. It runs at
# the end of the test, and again from the trap, and the second run finds nothing.
stop_sandbox() {
  local socket pids pid
  socket="$(run herdr status 2>/dev/null | sed -n 's/^ *socket: //p' | head -n 1)"
  case "$socket" in
    "${TEST_HOME}/home"*)
      run herdr server stop >/dev/null 2>&1
      # The same function that the setup uses when it stops its own server.
      run bash -c 'export REPO_ROOT="$1"; source "$1/bootstrap/lib/common.sh"; source "$1/bootstrap/lib/server.sh"; stop_plugin_programs "$2"' _ "$ROOT" "$socket" >/dev/null 2>&1 ;;
  esac
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    [ -z "$(sandbox_procs)" ] && break
    sleep 0.5
  done
  pids="$(sandbox_procs)"
  [ -n "$pids" ] || return 0
  echo "FAIL a process of the sandbox home is still running after the test:"
  for pid in $pids; do ps -o pid=,ppid=,etime=,command= -p "$pid" 2>/dev/null | cut -c1-200; done
  # shellcheck disable=SC2086 # One word for each process id.
  kill $pids 2>/dev/null
  sleep 1
  # shellcheck disable=SC2086
  kill -KILL $pids 2>/dev/null
  status=1
  return 0
}

# kill_sandbox_procs stops each process that sandbox_procs finds.
kill_sandbox_procs() {
  local pids
  pids="$(sandbox_procs)"
  [ -n "$pids" ] || return 0
  # shellcheck disable=SC2086 # One word for each process id.
  kill $pids 2>/dev/null
  sleep 1
  # shellcheck disable=SC2086
  kill -KILL $pids 2>/dev/null
  return 0
}

# check_no_orphans LABEL fails the test when a setup left a process of the
# sandbox home after its Herdr server stopped. A setup that starts a server
# and installs the Auto Title plugin starts a plugin program through the
# restart action of the plugin, and Herdr does not stop it with the server
# (issue 519). The next server of the same socket would replace it, which hides
# the leftover, so the check runs right after each setup, with no server.
check_no_orphans() {
  local pids pid
  case "$(run herdr status 2>/dev/null)" in *"status: running"*) return 0 ;; esac
  pids="$(sandbox_procs)"
  if [ -z "$pids" ]; then
    echo "PASS ${1}: the setup leaves no process of its sandbox home"
    return 0
  fi
  echo "FAIL ${1}: the setup left a process of its sandbox home after its server stopped:"
  for pid in $pids; do ps -o pid=,ppid=,etime=,command= -p "$pid" 2>/dev/null | cut -c1-200; done
  status=1
  kill_sandbox_procs
}

# shellcheck disable=SC2329 # The trap below calls this function.
cleanup() {
  stop_sandbox
  rm -rf "$TEST_HOME"
}
trap cleanup EXIT

# stop_setup_at LINES SIGNAL starts a server setup in its own process group,
# and sends SIGNAL to the whole group when the manifest has LINES lines: a
# stop at a known point of the setup. A Ctrl-C or a hangup at a terminal also
# reaches each process of the foreground group at once. It then waits until
# no process of the group is left, so that none writes after the stop.
stop_setup_at() {
  local manifest="${TEST_HOME}/home/.local/share/herdspace/manifest.tsv" pgfile="${TEST_HOME}/stopped.pgid" pid pgid left
  rm -f "$pgfile"
  # perl makes a new process group and writes its ID. A job with & ignores
  # SIGINT, so perl also sets it back, as at a terminal.
  run perl -e 'setpgrp(0, 0); open(my $f, ">", shift) or die; print $f getpgrp(); close($f); $SIG{INT} = "DEFAULT"; exec @ARGV or die' \
    "$pgfile" "$ROOT/bootstrap.sh" server >"${TEST_HOME}/stopped.log" 2>&1 </dev/null &
  pid=$!
  for _ in $(seq 1 600); do
    [ -s "$pgfile" ] && [ "$( (wc -l <"$manifest") 2>/dev/null || echo 0)" -ge "$1" ] && break
    kill -0 "$pid" 2>/dev/null || break
    sleep 0.2
  done
  pgid="$(cat "$pgfile" 2>/dev/null)"
  STOPPED_PGID="$pgid"
  [ -n "$pgid" ] || { echo 'FAIL partial: the setup wrote no process group'; status=1; return 0; }
  kill "-$2" -- "-$pgid" 2>/dev/null || true
  for _ in $(seq 1 50); do
    pgrep -g "$pgid" >/dev/null || break
    sleep 0.2
  done
  left="$(pgrep -g "$pgid" | xargs ps -o pid=,stat=,command= -p 2>/dev/null)"
  if [ -n "$left" ]; then
    echo "FAIL partial: processes of the stopped setup are still alive: ${left}"
    status=1
    kill -KILL -- "-$pgid" 2>/dev/null || true
  fi
  wait "$pid" 2>/dev/null || true
}

# now_ms prints the time in milliseconds.
now_ms() { perl -MTime::HiRes=time -e 'printf "%d\n", time * 1000'; }

# partial_diagnose LEFT T_BEFORE T_AFTER prints what a failed check needs: the
# process of each temporary file that stays, its time against the uninstall,
# and the output of the uninstall.
partial_diagnose() {
  local file pid
  echo "  stopped setup: process group ${STOPPED_PGID:-?}; uninstall: process $(cat "${TEST_HOME}/uninstall.pid" 2>/dev/null)"
  echo "  uninstall from ${2} ms to ${3} ms"
  while IFS= read -r file; do
    [ -n "$file" ] || continue
    pid="${file##*.}"
    echo "  ${file}: process ${pid}, changed at $(perl -MTime::HiRes=stat -e 'printf "%d", (stat($ARGV[0]))[9] * 1000' "$file" 2>/dev/null) ms"
    ps -o pid=,pgid=,ppid=,command= -p "$pid" 2>/dev/null | sed 's/^/    /' || true
  done <<<"$1"
  echo '  processes of the test home:'
  ps -axo pid=,pgid=,ppid=,command= | grep -F "$TEST_HOME" | grep -v grep | sed 's/^/    /' || true
  echo '  the uninstall said:'
  sed 's/^/    /' "${TEST_HOME}/uninstall.log"
}

# partial_runs stops the setup at several points, and checks that the
# uninstall works after a stop and that the next run cleans up.
partial_runs() {
  local state="${TEST_HOME}/home/.local/share/herdspace" left
  stop_setup_at 1 KILL
  [ -f "${state}/run-in-progress" ] && echo 'PASS partial: a stopped setup leaves the run marker' || { echo 'FAIL partial: a stopped setup leaves the run marker'; status=1; }
  t_before="$(now_ms)"
  # sh writes its process ID and then becomes the uninstall, so the ID is the one in a temporary name of the uninstall.
  run sh -c 'echo $$ >"$1"; shift; exec "$@"' sh "${TEST_HOME}/uninstall.pid" "$ROOT/bin/herdspace" uninstall --yes >"${TEST_HOME}/uninstall.log" 2>&1
  rc=$?
  t_after="$(now_ms)"
  out="$(cat "${TEST_HOME}/uninstall.log")"
  [ "$rc" -eq 0 ] && echo 'PASS partial: the uninstall works after a stop' || { echo "FAIL partial: the uninstall works after a stop: ${out}"; status=1; }
  left="$(find "${TEST_HOME}/home/.local/share/herdspace" "${TEST_HOME}/home/.local/lib/herdspace" "${TEST_HOME}/home/.config/herdspace" -type f 2>/dev/null | head -n 3)"
  [ -z "$left" ] && echo 'PASS partial: the uninstall after a stop leaves no file of herdspace' || {
    echo "FAIL partial: files are left: ${left}"
    status=1
    partial_diagnose "$left" "$t_before" "$t_after"
  }
  stop_setup_at 20 INT
  grep -q 'The setup stopped before its end' "${TEST_HOME}/stopped.log" && echo 'PASS partial: Ctrl-C prints how to finish the setup' || { echo 'FAIL partial: Ctrl-C prints how to finish the setup'; tail -n 5 "${TEST_HOME}/stopped.log"; status=1; }
  stop_setup_at 60 KILL
  out="$(run "$ROOT/bootstrap.sh" server 2>&1)" || { echo "FAIL partial: the next run ends: ${out: -900}"; status=1; }
  check_no_orphans "partial: the next run"
  case "$out" in *'stopped before its end. This run cleans up'*) echo 'PASS partial: the next run names the stopped setup' ;; *) echo 'FAIL partial: the next run names the stopped setup'; status=1 ;; esac
  [ ! -f "${state}/run-in-progress" ] && echo 'PASS partial: the next run removes the run marker' || { echo 'FAIL partial: the next run removes the run marker'; status=1; }
  left="$(find "${TEST_HOME}/home" \( -name '*.hs-tmp.*' -o -name '*.hs-new' \) -not -path '*/.cache/*' | head -n 3)"
  [ -z "$left" ] && echo 'PASS partial: no temporary file is left' || { echo "FAIL partial: temporary files are left: ${left}"; status=1; }
}

# mac_upgrade TAG PERSON installs the release TAG with the stub Homebrew, and updates to
# this folder. With PERSON yes, the Homebrew Neovim was there before the setup.
mac_upgrade() {
  local tag="$1" person="$2" home="${TEST_HOME}/home" state out opts
  state="${home}/.local/share/herdspace"
  opts="${home}/.config/herdspace-nvim/lua/config/options.lua"
  rm -rf "$home" "${TEST_HOME}/brew-installed" "${TEST_HOME}/loaded"
  mkdir -p "${home}/.claude" "${home}/.pi/agent/extensions" "${home}/.config/nvim"
  echo 'vim.o.number = true' >"${home}/.config/nvim/init.lua"
  [ "$person" != yes ] || echo neovim >"${TEST_HOME}/brew-installed"
  : >"$CALLS"
  curl -fsSL "https://github.com/MussaCharles/herdspace/releases/download/${tag}/bootstrap.sh" -o "${TEST_HOME}/old-${tag}.sh" || { echo "FAIL upgrade ${tag}: the release downloads"; status=1; return 0; }
  run bash "${TEST_HOME}/old-${tag}.sh" server --skip-login-service --skip-nvim-tools </dev/null >"${TEST_HOME}/old-${tag}.log" 2>&1 || { echo "FAIL upgrade ${tag}: the old setup runs"; tail -n 15 "${TEST_HOME}/old-${tag}.log"; status=1; return 0; }
  # A release from 0.32.0 installs no Neovim, so the checks of its removal only run for an older one.
  local had=0
  [ -d "${home}/.config/herdspace-nvim" ] && had=1
  # An old release stops its server and leaves the plugin program (issue 519), which this release cannot change.
  kill_sandbox_procs
  [ -f "$opts" ] && echo '-- A line of the person.' >>"$opts"
  : >"$CALLS"
  out="$(run "$ROOT/bootstrap.sh" server --skip-login-service </dev/null 2>&1)" || { echo "FAIL upgrade ${tag}: the update runs: ${out: -600}"; status=1; }
  check_no_orphans "upgrade ${tag} (person ${person})"
  if [ "$had" = 1 ]; then
    case "$out" in *'no longer needs Neovim'*) echo "PASS upgrade ${tag} (person ${person}): the update says that herdspace no longer needs Neovim" ;; *) echo "FAIL upgrade ${tag}: the update says that herdspace no longer needs Neovim"; status=1 ;; esac
  fi
  for gone in "${home}/.config/herdspace-nvim/init.lua" "${home}/.local/share/herdspace-nvim" "${home}/.local/state/herdspace-nvim" "${home}/.cache/herdspace-nvim"; do
    [ ! -e "$gone" ] && echo "PASS upgrade ${tag}: ${gone#"$home"/} is gone" || { echo "FAIL upgrade ${tag}: ${gone#"$home"/} is left"; status=1; }
  done
  [ -z "$(find "${home}/.config/herdspace-nvim" -type f ! -name '*.bak-*' 2>/dev/null)" ] && echo "PASS upgrade ${tag}: no file of the herdspace Neovim configuration is left" || { echo "FAIL upgrade ${tag}: configuration files are left"; status=1; }
  if [ "$had" = 1 ]; then
    ls "${opts}".bak-* >/dev/null 2>&1 && case "$out" in *'options.lua.bak-'*) echo "PASS upgrade ${tag}: the changed file has a backup, and the summary names it" ;; *) echo "FAIL upgrade ${tag}: the summary names no backup"; status=1 ;; esac || { echo "FAIL upgrade ${tag}: the changed file has no backup"; status=1; }
  fi
  grep -q 'vim.o.number' "${home}/.config/nvim/init.lua" && echo "PASS upgrade ${tag}: the own configuration stays" || { echo "FAIL upgrade ${tag}: the own configuration stays"; status=1; }
  if [ "$had" = 1 ]; then
    if [ "$person" = yes ]; then
      grep -q 'brew uninstall' "$CALLS" && { echo "FAIL upgrade ${tag}: the Homebrew Neovim of the person stays"; status=1; } || echo "PASS upgrade ${tag}: the Homebrew Neovim of the person stays"
    else
      grep -q 'brew uninstall --formula neovim' "$CALLS" && echo "PASS upgrade ${tag}: the Homebrew Neovim that the setup added goes" || { echo "FAIL upgrade ${tag}: the Homebrew Neovim that the setup added goes"; status=1; }
    fi
  fi
  : >"$CALLS"
  out="$(run "$ROOT/bootstrap.sh" server --skip-login-service </dev/null 2>&1)" || { echo "FAIL upgrade ${tag}: a second update runs"; status=1; }
  case "$out" in *'no longer needs Neovim'*) echo "FAIL upgrade ${tag}: a second update removes nothing more"; status=1 ;; *) echo "PASS upgrade ${tag}: a second update removes nothing more" ;; esac
  grep -q 'brew uninstall' "$CALLS" && { echo "FAIL upgrade ${tag}: a second update uninstalls nothing"; status=1; } || echo "PASS upgrade ${tag}: a second update uninstalls nothing"
  run "$ROOT/bootstrap.sh" server --skip-login-service --check </dev/null >/dev/null 2>&1 && echo "PASS upgrade ${tag}: a check finds nothing to do" || { echo "FAIL upgrade ${tag}: a check finds nothing to do"; status=1; }
}

before="$(stat -f %m "$HOME/.config/herdr/config.toml" 2>/dev/null) $(find "$HOME/Library/LaunchAgents" -type f | wc -l)"
status=0
# The test runs from an empty folder in its sandbox, so that a file that a
# command writes to the current folder stays out of the repository, and the
# end checks that this folder and the repository stay clean.
repo_before="$(git -C "$ROOT" status --porcelain --untracked-files=all 2>/dev/null)"
mkdir -p "${TEST_HOME}/cwd"
cd "${TEST_HOME}/cwd" || exit 1

for target in "$@"; do
  case "$target" in
    partial) partial_runs ;;
    upgrade)
      for tag in ${UPGRADE_TAGS:-0.32.0 0.31.0 0.30.1}; do
        mac_upgrade "$tag" no
        mac_upgrade "$tag" yes
      done
      ;;
    server)
      partial_runs
      run "$ROOT/bootstrap.sh" server || status=1
      check_no_orphans "server"
      run "$ROOT/tests/verify-server.sh" macos || status=1
      "$ROOT/tests/test-install.sh" || status=1
      grep -q 'brew install herdr' "$CALLS" && echo 'PASS brew installs herdr' || { echo 'FAIL brew installs herdr'; status=1; }
      grep -q 'brew install herdr.*NO_ASK=1' "$CALLS" && echo 'PASS brew does not ask again before an install' || { echo 'FAIL brew does not ask again before an install'; status=1; }
      grep -q 'launchctl bootstrap' "$CALLS" && echo 'PASS launch agent loads' || { echo 'FAIL launch agent loads'; status=1; }
      plutil -lint "${TEST_HOME}/home/Library/LaunchAgents/local.herdr.server.plist" >/dev/null && echo 'PASS plist is valid' || { echo 'FAIL plist is valid'; status=1; }
      run "$ROOT/tests/test-idempotent.sh" bootstrap.sh "${TEST_HOME}/home/.config/herdr/config.toml" server || status=1
      backups="$(find "${TEST_HOME}/home" -name '*.bak-*' -not -path '*/.cache/*' -not -path '*/.oh-my-zsh/*' -not -path '*/.local/*' | wc -l | tr -d ' ')"
      echo "RESULT server backups=${backups}"
      [ "$backups" = 0 ] || status=1
      ;;
    client)
      rm -f "${TEST_HOME}/home/.zshrc"
      run "$ROOT/bootstrap.sh" client || status=1
      grep -q 'keybind = super+alt+t=new_tab' "${TEST_HOME}/home/.config/ghostty/config.ghostty" && grep -q 'background-opacity' "${TEST_HOME}/home/.config/ghostty/config.ghostty" && echo 'PASS ghostty configuration' || { echo 'FAIL ghostty configuration'; status=1; }
      grep -q 'BOOTSTRAP_PROMPT_COLOR=166' "${TEST_HOME}/home/.config/herdspace/env.zsh" && echo 'PASS client prompt color' || { echo 'FAIL client prompt color'; status=1; }
      if grep -q '^ssh ' "$CALLS"; then echo 'FAIL the client setup does not connect to a server'; status=1; else echo 'PASS the client setup does not connect to a server'; fi
      [ "$(grep -c 'defaults write com.apple.symbolichotkeys' "$CALLS")" = 4 ] && echo 'PASS four shortcuts released' || { echo 'FAIL four shortcuts released'; status=1; }
      grep -q 'activate-stub -u' "$CALLS" && echo 'PASS shortcuts applied' || { echo 'FAIL shortcuts applied'; status=1; }
      run "$ROOT/tests/test-idempotent.sh" bootstrap.sh "${TEST_HOME}/home/.config/herdspace/extras.zsh" client --server example-server || status=1
      # An old command with --server still works, and the saved setup drops it.
      if grep -q -- '--server' "${TEST_HOME}/home/.local/share/herdspace/last-setup" 2>/dev/null; then echo 'FAIL the saved setup drops --server'; status=1; else echo 'PASS the saved setup drops --server'; fi
      if grep -q '^ssh ' "$CALLS"; then echo 'FAIL the old --server option does not connect to a server'; status=1; else echo 'PASS the old --server option does not connect to a server'; fi
      out="$(run zsh -i -c 'print -r -- CLIENT_OK' </dev/null 2>&1)"
      case "$out" in *CLIENT_OK*) echo 'PASS client shell starts' ;; *) echo "FAIL client shell starts: ${out:0:200}"; status=1 ;; esac
      ;;
    prereqs)
      # On an account that is not an admin, the setup cannot install Ghostty.
      # It must name the command for an admin account, and stop.
      if id -Gn | tr ' ' '\n' | grep -qx admin; then
        echo 'PASS prereqs: skipped, because this account is an admin'
      else
        out="$(run env STUB_NO_GHOSTTY=1 HS_PREREQS_ONLY=1 "$ROOT/bootstrap.sh" client --yes </dev/null 2>&1)"; rc=$?
        case "$out" in *"brew install --cask ghostty"*) echo 'PASS prereqs: names the Ghostty command for an admin' ;; *) echo "FAIL prereqs: names the Ghostty command for an admin: ${out:0:300}"; status=1 ;; esac
        [ "$rc" -ne 0 ] && echo 'PASS prereqs: stops without Ghostty' || { echo 'FAIL prereqs: stops without Ghostty'; status=1; }
      fi
      ;;
    keys)
      # --keep-terminal-keys keeps the keys of Ghostty and macOS. A later run
      # with no key option keeps the choice. --use-herdspace-keys goes back.
      cfg="${TEST_HOME}/home/.config/ghostty/config.ghostty"
      : >"$CALLS"
      run "$ROOT/bootstrap.sh" client --keep-terminal-keys >/dev/null || status=1
      if grep -q 'unbind\|macos-option-as-alt' "$cfg"; then echo 'FAIL keys: terminal keys in Ghostty'; status=1; else echo 'PASS keys: terminal keys in Ghostty'; fi
      grep -q '^terminal$' "${TEST_HOME}/home/.config/herdspace/keys" && echo 'PASS keys: the choice is saved' || { echo 'FAIL keys: the choice is saved'; status=1; }
      [ "$(grep -c 'symbolichotkeys.*<true/>' "$CALLS")" = 4 ] && echo 'PASS keys: Mission Control gets its keys back' || { echo 'FAIL keys: Mission Control gets its keys back'; status=1; }
      if run "$ROOT/bootstrap.sh" client --check >/dev/null && ! grep -q unbind "$cfg"; then echo 'PASS keys: a later run keeps the choice'; else echo 'FAIL keys: a later run keeps the choice'; status=1; fi
      run "$ROOT/bootstrap.sh" client --use-herdspace-keys >/dev/null || status=1
      grep -q 'keybind = super+t=unbind' "$cfg" && echo 'PASS keys: herdspace keys again' || { echo 'FAIL keys: herdspace keys again'; status=1; }
      [ "$(grep -c 'symbolichotkeys.*<false/>' "$CALLS")" = 4 ] && echo 'PASS keys: Mission Control releases the keys again' || { echo 'FAIL keys: Mission Control releases the keys again'; status=1; }
      ;;
    both)
      # One machine that is a server and a client. A check after the run must
      # find nothing to do, so the two parts do not undo each other.
      run "$ROOT/bootstrap.sh" both || status=1
      grep -q 'BOOTSTRAP_ROLE=both' "${TEST_HOME}/home/.config/herdspace/env.zsh" && echo 'PASS both: one role' || { echo 'FAIL both: one role'; status=1; }
      grep -q 'herdr-update-check' "${TEST_HOME}/home/.zprofile" && echo 'PASS both: server login block' || { echo 'FAIL both: server login block'; status=1; }
      grep -q 'keybind = super+alt+t=new_tab' "${TEST_HOME}/home/.config/ghostty/config.ghostty" && echo 'PASS both: ghostty configuration' || { echo 'FAIL both: ghostty configuration'; status=1; }
      if out="$(run "$ROOT/bootstrap.sh" both --check 2>&1)"; then echo 'PASS both: a check finds nothing to do'; else echo 'FAIL both: a check finds nothing to do'; printf '%s\n' "$out" | grep -E '\[(todo|diff)\]'; status=1; fi
      ;;
    *) echo "Unknown target: ${target}"; status=1 ;;
  esac
done

stop_sandbox
after="$(stat -f %m "$HOME/.config/herdr/config.toml" 2>/dev/null) $(find "$HOME/Library/LaunchAgents" -type f | wc -l)"
if [ "$before" = "$after" ]; then echo 'PASS the real account did not change'; else echo 'FAIL the real account changed'; status=1; fi
left="$(find "${TEST_HOME}/cwd" -mindepth 1 | head -n 3)"
[ -z "$left" ] && echo 'PASS no file in the current folder' || { echo "FAIL files in the current folder: ${left}"; status=1; }
[ "$(git -C "$ROOT" status --porcelain --untracked-files=all 2>/dev/null)" = "$repo_before" ] && echo 'PASS the repository did not change' || { echo "FAIL the repository changed: $(git -C "$ROOT" status --porcelain --untracked-files=all | head -n 3)"; status=1; }
echo "RESULT exit=${status}"
exit "$status"
