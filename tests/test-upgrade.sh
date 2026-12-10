#!/usr/bin/env bash
# test-upgrade.sh installs an older release, and then updates to this folder,
# as a person does. An update must not ask about a file that the person did not
# change, also for an install from before the manifest existed. A file that the
# person changed must stay, with a question.
# Usage: tests/test-upgrade.sh TAG [setup options]   It runs in a test container.
set -uo pipefail
# shellcheck source=tests/sandbox-guard.sh
. "$(dirname "$0")/sandbox-guard.sh"
cd "$(dirname "$0")/.." || exit 1
failures=0
REPO_DIR="$(pwd)"
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; failures=$((failures + 1)); }
TAG="$1"
shift
REPO="${HS_REPO:-MussaCharles/herdspace}"
MANIFEST="${HOME}/.local/share/herdspace/manifest.tsv"
EDIT="${HOME}/.p10k.zsh"
export PATH="${HOME}/.local/bin:${PATH}"

# differs prints the files that a --check of this folder counts as changed.
differs() {
  ./bootstrap.sh server --check "$@" 2>&1 | sed -n 's/^ *\[diff\] \(.*\) differs from this repository$/\1/p'
}

# What a person can have on the machine: a Neovim that the system or the person
# installed (a stub script here, found after the herdspace one is gone), and an
# own configuration. The update must keep both.
mkdir -p "${HOME}/.config/nvim"
echo 'vim.o.number = true' >"${HOME}/.config/nvim/init.lua"
printf '#!/bin/sh\necho NVIM-OF-THE-PERSON\n' | sudo tee /usr/local/bin/nvim >/dev/null
sudo chmod 755 /usr/local/bin/nvim
# The editor stub is named nano, so that herdspace gives it +LINE.
mkdir -p /tmp/stubbin
printf '#!/bin/sh\necho "OPENED $*"\n' >/tmp/stubbin/nano
chmod 755 /tmp/stubbin/nano

echo "== install ${TAG}"
# A fresh test image has no curl. A person downloads the setup with it.
command -v curl >/dev/null || { sudo tests/apt-retry.sh update && sudo tests/apt-retry.sh install -y curl; } >/tmp/upgrade-curl.log 2>&1 || cat /tmp/upgrade-curl.log
if ! curl -fsSL "https://github.com/${REPO}/releases/download/${TAG}/bootstrap.sh" | bash -s -- server "$@" >/tmp/upgrade-old.log 2>&1; then
  tail -n 20 /tmp/upgrade-old.log
  fail "${TAG} installs"
  echo "RESULT upgrade-${TAG} failures=${failures}"
  exit 1
fi
pass "${TAG} installs"

out="$(differs "$@")"
[ -z "$out" ] && pass "${TAG}: an update asks about no file" || fail "${TAG}: an update asks about no file: ${out}"

# An install from before the manifest: the setup knows the files from the list
# of older versions.
[ -f "$MANIFEST" ] && mv "$MANIFEST" "${MANIFEST}.saved"
out="$(differs "$@")"
[ -z "$out" ] && pass "${TAG} with no manifest: an update asks about no file" || fail "${TAG} with no manifest: an update asks about no file: ${out}"

printf '# A line of the person.\n' >>"$EDIT"
out="$(differs "$@")"
[ "$out" = "$EDIT" ] && pass "${TAG} with no manifest: an update asks about the changed file only" || fail "${TAG} with no manifest: an update asks about the changed file only: ${out}"

# The old setup installed its own Neovim. The person changes one of its files.
# Releases from 0.32.0 install no Neovim, so there is nothing to remove from one of them. For
# an older release, the Neovim checks below run.
HAS_NVIM=0
[ -x "${HOME}/.local/opt/neovim/bin/nvim" ] && HAS_NVIM=1
if [ "$HAS_NVIM" = 1 ]; then pass "${TAG} installed its own Neovim"; else pass "${TAG} installed no Neovim, so the checks of its removal are skipped"; fi
OPTIONS="${HOME}/.config/herdspace-nvim/lua/config/options.lua"
[ -f "$OPTIONS" ] && echo '-- A line of the person.' >>"$OPTIONS"

if [ "$HAS_NVIM" = 1 ]; then
echo "== update to this folder with --keep-neovim, with no terminal"
./bootstrap.sh server "$@" --keep-neovim </dev/null >/tmp/upgrade-keep.log 2>&1 || { tail -n 20 /tmp/upgrade-keep.log; fail "the update with --keep-neovim runs"; }
[ -x "${HOME}/.local/opt/neovim/bin/nvim" ] && "${HOME}/.local/bin/nvim" --version >/dev/null 2>&1 && pass "--keep-neovim keeps the old Neovim, and it works" || fail "--keep-neovim keeps the old Neovim, and it works"
[ -d "${HOME}/.local/share/herdspace-nvim" ] && pass "--keep-neovim keeps the plugins" || fail "--keep-neovim keeps the plugins"
grep -q 'herdspace remove neovim' /tmp/upgrade-keep.log && pass "--keep-neovim says how to remove Neovim later" || fail "--keep-neovim says how to remove Neovim later"
./bootstrap.sh server "$@" --keep-neovim </dev/null >/tmp/upgrade-keep2.log 2>&1 || fail "a second update with --keep-neovim runs"
grep -q 'stays, because you asked' /tmp/upgrade-keep2.log && fail "the note about Neovim comes once" || pass "the note about Neovim comes once"
fi

echo "== update to this folder, with no terminal"
./bootstrap.sh server "$@" </dev/null >/tmp/upgrade-new.log 2>&1 || { tail -n 20 /tmp/upgrade-new.log; fail "the update runs"; }
grep -q 'A line of the person' "$EDIT" && pass "the update keeps the changed file" || fail "the update keeps the changed file"
if [ "$HAS_NVIM" = 1 ]; then
# herdspace installed that Neovim, so the update removes it, with its configuration and data.
grep -q 'no longer needs Neovim' /tmp/upgrade-new.log && pass "the update says that herdspace no longer needs Neovim" || fail "the update says that herdspace no longer needs Neovim"
for gone in "${HOME}/.local/opt/neovim" "${HOME}/.local/bin/nvim" "${HOME}/.local/share/herdspace-nvim" "${HOME}/.local/state/herdspace-nvim" \
  "${HOME}/.cache/herdspace-nvim" "${HOME}/.local/share/herdspace/installed/neovim" "${HOME}/.local/share/herdspace/done/herdspace-nvim-plugins"; do
  [ ! -e "$gone" ] && [ ! -L "$gone" ] && pass "the update removes ${gone#"$HOME"/}" || fail "the update removes ${gone#"$HOME"/}"
done
left="$(find "${HOME}/.config/herdspace-nvim" -type f ! -name '*.bak-*' 2>/dev/null)"
if [ -z "$left" ]; then pass "no file of the herdspace Neovim configuration is left"; else
  fail "no file of the herdspace Neovim configuration is left: ${left}"
  echo "manifest lines: $(grep -c . "$MANIFEST") ($(grep -c nvim "$MANIFEST") of nvim)"; grep -i -n 'neovim\|nvim' /tmp/upgrade-new.log | head -30
fi
grep -q 'herdspace-nvim' "$MANIFEST" && fail "the manifest forgets the Neovim files" || pass "the manifest forgets the Neovim files"
# The file that the person changed has a backup, and the summary names it.
ls "${OPTIONS}".bak-* >/dev/null 2>&1 && grep -q 'options.lua.bak-' /tmp/upgrade-new.log && pass "the changed configuration file has a backup, and the summary names it" || fail "the changed configuration file has a backup, and the summary names it"
fi
# What is not of herdspace stays.
[ "$(command -v nvim)" = /usr/local/bin/nvim ] && [ "$(nvim)" = NVIM-OF-THE-PERSON ] && pass "the Neovim of the person stays and works" || fail "the Neovim of the person stays and works: $(command -v nvim)"
grep -q 'vim.o.number' "${HOME}/.config/nvim/init.lua" && pass "the own Neovim configuration stays" || fail "the own Neovim configuration stays"
# The read paths open the viewer, and the edit key opens the editor of the person.
view_out="$(TERM=xterm-256color python3 tests/pty_run.py 8 'q' "${HOME}/.local/bin/hopen" --view README.md 2>&1)"
case "$view_out" in *'q: quit'*) pass "hopen --view opens the viewer" ;; *) fail "hopen --view opens the viewer: ${view_out:0:300}" ;; esac
mkdir -p "${HOME}/up-find" && printf 'x\n' >"${HOME}/up-find/a.txt"
find_out="$(cd "${HOME}/up-find" && TERM=xterm-256color python3 "${REPO_DIR}/tests/pty_run.py" 8 '\r' "${HOME}/.local/bin/hopen" --find 2>&1)"
case "$find_out" in *'q: quit'*) pass "hopen --find opens the viewer" ;; *) fail "hopen --find opens the viewer: ${find_out:0:300}" ;; esac
edit_out="$(HOPEN_EDITOR=/tmp/stubbin/nano "${HOME}/.local/bin/hopen" --edit README.md:3 2>&1)"
[ "$edit_out" = "OPENED +3 README.md" ] && pass "hopen --edit opens the editor at the line" || fail "hopen --edit opens the editor at the line: ${edit_out}"
edit_out="$(env -u HOPEN_EDITOR VISUAL=/tmp/stubbin/nano EDITOR=false "${HOME}/.local/bin/hopen" --edit README.md 2>&1)"
[ "$edit_out" = "OPENED README.md" ] && pass "hopen --edit uses VISUAL before EDITOR" || fail "hopen --edit uses VISUAL before EDITOR: ${edit_out}"
# hopen is Python now. The update removes the bash modules of an older hopen.
[ -z "$(find "${HOME}/.local/lib/hopen" -name '*.sh' 2>/dev/null)" ] && pass "the update removes the bash modules of an older hopen" || fail "the update removes the bash modules of an older hopen: $(find "${HOME}/.local/lib/hopen" -name '*.sh' | head -3)"
"${HOME}/.local/bin/hopen" --templates 2>&1 | grep -q '^plain' && pass "the updated hopen runs" || fail "the updated hopen runs"

out="$(differs "$@")"
[ "$out" = "$EDIT" ] && pass "after the update, only the changed file differs" || fail "after the update, only the changed file differs: ${out}"
before="$(find "$HOME" -name '*.bak-*' -not -path '*/.cache/*' | wc -l)"
./bootstrap.sh server "$@" </dev/null >/tmp/upgrade-again.log 2>&1 || fail "a second update runs"
after="$(find "$HOME" -name '*.bak-*' -not -path '*/.cache/*' | wc -l)"
grep -q 'no longer needs Neovim' /tmp/upgrade-again.log && fail "a second update removes nothing more" || pass "a second update removes nothing more"
[ "$before" -eq "$after" ] && pass "a second update changes no file" || fail "a second update changes no file: ${before} ${after} backups"

# The prefix: an older install gets alt+space with no question. A prefix, a
# theme, and a color that the person chose stay through the next update, also
# when a newer release changes the file. The repository copy in the container plays the new release.
conf="${HOME}/.config/herdr/config.toml"
grep -qx 'prefix = "alt+space"' "$conf" && pass "the update sets the prefix alt+space" || fail "the update sets the prefix alt+space: $(grep '^prefix' "$conf")"
"${HOME}/.local/bin/herdspace" prefix ctrl+a >/tmp/upgrade-prefix.log 2>&1 || { cat /tmp/upgrade-prefix.log; fail "herdspace prefix ctrl+a runs"; }
"${HOME}/.local/bin/herdspace" theme nord >>/tmp/upgrade-prefix.log 2>&1 || { cat /tmp/upgrade-prefix.log; fail "herdspace theme nord runs"; }
"${HOME}/.local/bin/herdspace" color pink >>/tmp/upgrade-prefix.log 2>&1 || { cat /tmp/upgrade-prefix.log; fail "herdspace color pink runs"; }
cp config/herdr/config.toml /tmp/config.toml.repo
printf '# A new line of a newer release.\n' >>config/herdr/config.toml
out="$(differs "$@")"
[ "$out" = "$EDIT" ] && pass "with a saved prefix, an update asks about no new file" || fail "with a saved prefix, an update asks about no new file: ${out}"
./bootstrap.sh server "$@" </dev/null >/tmp/upgrade-prefix-update.log 2>&1 || fail "the update with a saved prefix runs"
grep -qx 'prefix = "ctrl+a"' "$conf" && pass "the update keeps the saved prefix" || fail "the update keeps the saved prefix: $(grep '^prefix' "$conf")"
grep -q 'A new line of a newer release' "$conf" && pass "the update with a saved prefix installs the new file" || fail "the update with a saved prefix installs the new file"
grep -qx 'name = "nord"' "$conf" && grep -qx 'accent = "#ec4899"' "$conf" && pass "the update keeps the saved theme and color" || fail "the update keeps the saved theme and color"
grep -q 'Your Herdr choices stay: prefix Ctrl+A, theme nord, accent #ec4899' /tmp/upgrade-prefix-update.log && pass "the update says that the choices stay" || fail "the update says that the choices stay"
cp /tmp/config.toml.repo config/herdr/config.toml

echo "RESULT upgrade-${TAG} failures=${failures}"
exit $((failures > 0))
