#!/usr/bin/env bash
# test-remove-neovim.sh checks "herdspace remove neovim" and the setup step that
# does the same on an update, in temporary home folders with a fake old setup:
# the herdspace Neovim goes (its program, configuration, plugins, and data), a
# configuration file that the person changed gets a backup, and a Neovim and a
# configuration of the person stay. A second run changes nothing. A macOS
# Homebrew formula goes only when the "before" record says that the setup
# added it. It needs bash and no network. Stub uname and brew commands stand in
# for macOS, so no real Homebrew is touched.
# Usage: tests/test-remove-neovim.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; failures=$((failures + 1)); }
contains() { case "$1" in *"$2"*) pass "$3" ;; *) fail "$3: wanted [$2] in [${1:0:900}]" ;; esac; }
lacks() { case "$1" in *"$2"*) fail "$3: found [$2]" ;; *) pass "$3" ;; esac; }
gone() { [ ! -e "$1" ] && [ ! -L "$1" ] && pass "$2" || fail "$2: $1 exists"; }
here() { [ -e "$1" ] && pass "$2" || fail "$2: $1 is missing"; }
sha() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d ' ' -f 1; else shasum -a 256 "$1" | cut -d ' ' -f 1; fi; }
snapshot() { (cd "$1" && find . -type f -o -type l | sort | while IFS= read -r f; do printf '%s %s\n' "$f" "$(cksum <"$f" 2>/dev/null)"; done); }

# A Neovim of the person or the system, found after the herdspace one is gone.
mkdir -p "$tmp/system"
printf '#!/bin/sh\necho NVIM-OF-THE-PERSON\n' >"$tmp/system/nvim"
chmod 755 "$tmp/system/nvim"

# fake_old HOME writes what a setup of 0.31.0 wrote for Neovim.
fake_old() {
  local H="$1" state="$1/.local/share/herdspace" f
  mkdir -p "$H/.config/herdspace-nvim/lua/config" "$H/.local/share/herdspace-nvim/lazy/LazyVim" \
    "$H/.local/share/herdspace-nvim/mason/packages/pyright" "$H/.local/state/herdspace-nvim" "$H/.cache/herdspace-nvim" \
    "$H/.local/opt/neovim/bin" "$H/.local/bin" "$state/installed" "$state/done" "$H/.config/nvim"
  echo 'vim.o.number = true' >"$H/.config/nvim/init.lua"
  echo 'require("config.lazy")' >"$H/.config/herdspace-nvim/init.lua"
  echo 'vim.o.wrap = false' >"$H/.config/herdspace-nvim/lua/config/options.lua"
  echo '{}' >"$H/.config/herdspace-nvim/lazy-lock.json"
  echo '{}' >"$H/.config/herdspace-nvim/lazyvim.json"
  printf '#!/bin/sh\necho NVIM-OF-HERDSPACE\n' >"$H/.local/opt/neovim/bin/nvim"
  chmod 755 "$H/.local/opt/neovim/bin/nvim"
  ln -sfn "$H/.local/opt/neovim/bin/nvim" "$H/.local/bin/nvim"
  echo sha >"$state/installed/neovim"
  echo x >"$state/done/herdspace-nvim-plugins"
  echo x >"$state/done/herdspace-nvim-tools"
  echo plugin >"$H/.local/share/herdspace-nvim/lazy/LazyVim/x"
  : >"$state/manifest.tsv"
  for f in "$H/.config/herdspace-nvim/init.lua" "$H/.config/herdspace-nvim/lua/config/options.lua" "$H/.config/herdspace-nvim/lazy-lock.json"; do
    printf '%s\t%s\n' "$f" "$(sha "$f")" >>"$state/manifest.tsv"
  done
  printf '%s\t%s\n' "$H/.zshrc" abc >>"$state/manifest.tsv"
}

run() { env -i HOME="$1" PATH="$tmp/system:/usr/bin:/bin:$tmp/bin" "$ROOT/bin/herdspace" remove neovim 2>&1; }

# ---------- scenario 1: remove by hand, with a changed file, then again
H="$tmp/one"
fake_old "$H"
echo '-- my line' >>"$H/.config/herdspace-nvim/lua/config/options.lua"
out="$(run "$H")"
contains "$out" 'no longer needs Neovim' 'it says why it removes'
contains "$out" 'backup' 'a changed file gets a backup'
contains "$out" 'options.lua.bak-' 'the summary prints the backup path'
gone "$H/.local/opt/neovim" 'the Neovim of the setup is gone'
gone "$H/.local/bin/nvim" 'the link to it is gone'
gone "$H/.local/share/herdspace-nvim" 'the plugins and Mason tools are gone'
gone "$H/.local/state/herdspace-nvim" 'the state is gone'
gone "$H/.cache/herdspace-nvim" 'the caches are gone'
gone "$H/.config/herdspace-nvim/init.lua" 'a configuration file with no change is gone'
gone "$H/.config/herdspace-nvim/lazy-lock.json" 'the lock file is gone'
gone "$H/.config/herdspace-nvim/lazyvim.json" 'the file that LazyVim wrote is gone'
gone "$H/.local/share/herdspace/installed/neovim" 'the record of the program is gone'
gone "$H/.local/share/herdspace/done/herdspace-nvim-plugins" 'the mark of the plugin step is gone'
backup="$(ls "$H"/.config/herdspace-nvim/lua/config/options.lua.bak-* 2>/dev/null | head -n 1)"
[ -n "$backup" ] && grep -q 'my line' "$backup" && pass 'the backup holds the change of the person' || fail 'the backup holds the change of the person'
gone "$H/.config/herdspace-nvim/lua/config/options.lua" 'the changed file moved to its backup'
here "$H/.config/nvim/init.lua" 'the configuration of the person stays'
grep -q 'number' "$H/.config/nvim/init.lua" && pass 'it is not changed' || fail 'it is not changed'
contains "$out" 'Your Neovim stays: ' 'it says that a Neovim of the person stays'
[ "$(PATH="$tmp/system:/usr/bin:/bin" HOME="$H" nvim)" = NVIM-OF-THE-PERSON ] && pass 'the Neovim of the person works' || fail 'the Neovim of the person works'
lacks "$(cat "$H/.local/share/herdspace/manifest.tsv")" 'herdspace-nvim' 'the manifest forgets the Neovim files'
contains "$(cat "$H/.local/share/herdspace/manifest.tsv")" '.zshrc' 'the manifest keeps the other files'
snap="$(snapshot "$H")"
out="$(run "$H")"
contains "$out" 'Nothing to remove' 'a second run finds nothing'
[ "$snap" = "$(snapshot "$H")" ] && pass 'a second run changes nothing' || fail 'a second run changes nothing'

# ---------- scenario 2: macOS, the formula goes only when the setup added it
mkdir -p "$tmp/bin"
printf '#!/bin/sh\n[ "$1" = "-s" ] && echo Darwin || /usr/bin/uname "$@"\n' >"$tmp/bin/uname"
printf '#!/bin/sh\ncase "$1 $2" in "list --formula") echo neovim ;; "uninstall --formula") echo "brew $*" >>"$BREW_LOG" ;; esac\n' >"$tmp/bin/brew"
chmod 755 "$tmp/bin/uname" "$tmp/bin/brew"
export BREW_LOG="$tmp/brew.log"
for added in yes no; do
  H="$tmp/mac-$added"
  mkdir -p "$H/.local/share/herdspace/before" "$H/.config/nvim"
  : >"$BREW_LOG"
  if [ "$added" = yes ]; then printf 'brew-formula\tneovim\n' >"$H/.local/share/herdspace/before/added"; else printf 'brew-formula\tlazygit\n' >"$H/.local/share/herdspace/before/added"; fi
  # uname first in the PATH, so that the stub says Darwin.
  out="$(env -i HOME="$H" PATH="$tmp/bin:$tmp/system:/usr/bin:/bin" BREW_LOG="$BREW_LOG" "$ROOT/bin/herdspace" remove neovim 2>&1)"
  if [ "$added" = yes ]; then
    contains "$(cat "$BREW_LOG")" 'brew uninstall --formula neovim' 'the formula that the setup added goes'
  else
    [ ! -s "$BREW_LOG" ] && pass 'a formula that the setup did not add stays' || fail 'a formula that the setup did not add stays'
    contains "$out" 'Nothing to remove' 'it says that there is nothing to remove'
  fi
done

# ---------- scenario 3: the setup step
setup_step() {
  # setup_step HOME MODE KEEP prints what the step prints.
  env -i HOME="$1" PATH="$tmp/system:/usr/bin:/bin" REPO_ROOT="$ROOT" bash -c '
    set -euo pipefail
    source "$REPO_ROOT/bootstrap/lib/common.sh"
    source "$REPO_ROOT/bootstrap/lib/server.sh"
    MODE="$1"; KEEP_NEOVIM="$2"
    run_part "Remove the old Neovim" neovim_retired retire_neovim
    note_neovim_kept
    echo "CHANGED=$CHANGED"
  ' _ "$2" "$3" 2>&1
}
H="$tmp/three"
fake_old "$H"
out="$(setup_step "$H" ask 1)"
contains "$out" 'stays, because you asked' '--keep-neovim keeps it, and says how to remove it'
contains "$out" 'herdspace remove neovim' 'the note names the command'
here "$H/.local/opt/neovim/bin/nvim" '--keep-neovim keeps the program'
out="$(setup_step "$H" ask 1)"
lacks "$out" 'stays, because you asked' 'the note comes once'
out="$(setup_step "$H" keep 0)"
here "$H/.local/share/herdspace-nvim" '--keep-existing keeps the plugins'
out="$(setup_step "$H" check 0)"
contains "$out" 'Remove the old Neovim' 'a check names the step'
here "$H/.local/opt/neovim/bin/nvim" 'a check removes nothing'
out="$(setup_step "$H" ask 0)"
contains "$out" 'This removes what an older herdspace installed' 'the step says first what it removes'
contains "$out" 'CHANGED=1' 'the step counts as a change'
gone "$H/.local/share/herdspace-nvim" 'the update removes the plugins'
gone "$H/.local/opt/neovim" 'the update removes the program'
here "$H/.config/nvim/init.lua" 'the update keeps the configuration of the person'
snap="$(snapshot "$H")"
out="$(setup_step "$H" ask 0)"
contains "$out" 'CHANGED=0' 'a second update changes nothing'
[ "$snap" = "$(snapshot "$H")" ] && pass 'a second update leaves the files as they are' || fail 'a second update leaves the files as they are'

# ---------- scenario 4: no manifest (an install from before the manifest)
H="$tmp/four"
fake_old "$H"
rm -f "$H/.local/share/herdspace/manifest.tsv"
echo '-- my line' >>"$H/.config/herdspace-nvim/lua/config/options.lua"
mkdir -p "$H/.config/herdspace-nvim/lua/plugins"
echo mine >"$H/.config/herdspace-nvim/lua/plugins/local.lua"
out="$(setup_step "$H" ask 0)"
gone "$H/.config/herdspace-nvim/init.lua" 'with no manifest, a file of the old setup goes'
gone "$H/.config/herdspace-nvim/lua/config/options.lua" 'with no manifest, the changed file moves to a backup'
here "$H/.config/herdspace-nvim/lua/config/options.lua.bak-"* 'with no manifest, the changed file has a backup'
here "$H/.config/herdspace-nvim/lua/plugins/local.lua" 'a file of the person in the folder stays'

echo "RESULT remove-neovim failures=${failures}"
exit $((failures > 0))
