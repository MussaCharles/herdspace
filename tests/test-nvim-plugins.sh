#!/usr/bin/env bash
# test-nvim-plugins.sh checks the Neovim plugin step with a stub nvim: a failed
# download gives a warning and no done mark, and a good one gives the mark.
# Usage: tests/test-nvim-plugins.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; failures=$((failures + 1)); }

# run_step MODE runs the step in a fresh home. MODE "fail" is a stub nvim that
# exits 0 and downloads nothing, as Lazy does when GitHub does not answer.
# MODE "ok" is a stub that makes the LazyVim folder.
run_step() {
  local home="${tmp}/$1"
  mkdir -p "${home}/bin"
  if [ "$1" = ok ]; then
    # The stub counts only the restore. The check that lazy.nvim loads also starts it.
    printf '#!/bin/sh\nd="$HOME/.local/share/herdspace-nvim/lazy"\nmkdir -p "$d/LazyVim" "$d/lazy.nvim/lua/lazy/core"\n: >"$d/lazy.nvim/lua/lazy/core/config.lua"\ncase "$*" in *restore*) echo run >>"$HOME/runs" ;; esac\n' >"${home}/bin/nvim"
  else
    printf '#!/bin/sh\ncase "$*" in *restore*) echo run >>"$HOME/runs" ;; esac\nexit 0\n' >"${home}/bin/nvim"
  fi
  chmod 755 "${home}/bin/nvim"
  HOME="$home" PATH="${home}/bin:/usr/bin:/bin" REPO_ROOT="$ROOT" bash -c '
    source "$REPO_ROOT/bootstrap/lib/common.sh"
    source "$REPO_ROOT/bootstrap/lib/server.sh"
    PART_RESULT=""
    install_nvim_plugins
    echo "RESULT_OF_STEP=${PART_RESULT:-done}"
    if nvim_plugins_ready; then echo READY; else echo NOT_READY; fi
  ' 2>&1
}

out="$(run_step fail)"
case "$out" in *"could not download its plugins"*) pass "a failed download gives a warning" ;; *) fail "a failed download gives a warning: $out" ;; esac
case "$out" in *NOT_READY*) pass "a failed download writes no done mark" ;; *) fail "a failed download writes no done mark: $out" ;; esac
[ "$(wc -l <"${tmp}/fail/runs" | tr -d ' ')" = 2 ] && pass "a failed download is tried two times" || fail "a failed download is tried two times"
case "$out" in *RESULT_OF_STEP=failed*) pass "a failed download is no done step in the summary" ;; *) fail "a failed download is no done step in the summary: $out" ;; esac
case "$out" in *'Lazy! restore'*) pass "the warning names the command to try again" ;; *) fail "the warning names the command to try again: $out" ;; esac
# A LazyVim folder and a done mark are not enough: lazy.nvim must load.
mkdir -p "${tmp}/half/.local/share/herdspace-nvim/lazy/LazyVim" "${tmp}/half/.local/share/herdspace-nvim/lazy/lazy.nvim" "${tmp}/half/bin"
printf '#!/bin/sh\nexit 0\n' >"${tmp}/half/bin/nvim"
chmod 755 "${tmp}/half/bin/nvim"
out="$(HOME="${tmp}/half" PATH="${tmp}/half/bin:/usr/bin:/bin" REPO_ROOT="$ROOT" bash -c '
  source "$REPO_ROOT/bootstrap/lib/common.sh"
  source "$REPO_ROOT/bootstrap/lib/server.sh"
  done_mark herdspace-nvim-plugins "$(nvim_lock_sha)"
  if nvim_plugins_ready; then echo READY; else echo NOT_READY; fi
' 2>&1)"
case "$out" in *NOT_READY*) pass "a half lazy.nvim folder is not ready" ;; *) fail "a half lazy.nvim folder is not ready: $out" ;; esac
out="$(run_step ok)"
case "$out" in *NOT_READY*) fail "a good download writes the done mark: $out" ;; *READY*) pass "a good download writes the done mark" ;; *) fail "a good download writes the done mark: $out" ;; esac
case "$out" in *warn*) fail "a good download gives no warning: $out" ;; *) pass "a good download gives no warning" ;; esac
[ "$(wc -l <"${tmp}/ok/runs" | tr -d ' ')" = 1 ] && pass "a good download runs one time" || fail "a good download runs one time"
# With a real Neovim: a failed download of lazy.nvim (a git that fails) ends
# the step within its time limit. Neovim waited for a key before, so the
# setup waited forever. A watchdog stops the test after 120 seconds.
if command -v nvim >/dev/null 2>&1; then
  home="${tmp}/real"
  mkdir -p "${home}/bin" "${home}/.config"
  cp -R "${ROOT}/config/nvim" "${home}/.config/herdspace-nvim"
  printf '#!/bin/sh\necho "fatal: unable to access the repository" >&2\nexit 128\n' >"${home}/bin/git"
  chmod 755 "${home}/bin/git"
  start="$(date +%s)"
  out="$(HOME="$home" PATH="${home}/bin:$PATH" REPO_ROOT="$ROOT" HS_NVIM_PLUGIN_LIMIT=20 perl -e 'alarm shift; exec @ARGV' 120 bash -c '
    source "$REPO_ROOT/bootstrap/lib/common.sh"
    source "$REPO_ROOT/bootstrap/lib/server.sh"
    install_nvim_plugins
    if nvim_plugins_ready; then echo READY; else echo NOT_READY; fi
  ' </dev/null 2>&1)"; rc=$?
  took=$(($(date +%s) - start))
  [ "$rc" -eq 0 ] && [ "$took" -lt 100 ] && pass "a failed lazy.nvim download ends the step (${took}s)" || fail "a failed lazy.nvim download ends the step: exit ${rc} after ${took}s: ${out: -600}"
  case "$out" in *"could not download its plugins"*NOT_READY*) pass "a failed lazy.nvim download gives a warning and is not ready" ;; *) fail "a failed lazy.nvim download gives a warning and is not ready: ${out: -600}" ;; esac
  # A stopped setup can leave a lazy.nvim folder with no files. Neovim must
  # download it again, and not skip the download because the folder exists.
  home="${tmp}/realhalf"
  mkdir -p "${home}/bin" "${home}/.config" "${home}/.local/share/herdspace-nvim/lazy/lazy.nvim/.git"
  cp -R "${ROOT}/config/nvim" "${home}/.config/herdspace-nvim"
  printf '#!/bin/sh\necho "$*" >>"$HOME/git-calls"\nexit 128\n' >"${home}/bin/git"
  chmod 755 "${home}/bin/git"
  HOME="$home" PATH="${home}/bin:$PATH" NVIM_APPNAME=herdspace-nvim perl -e 'alarm shift; exec @ARGV' 60 nvim --headless +qa </dev/null >/dev/null 2>&1
  grep -q "clone.*lazy.nvim" "${home}/git-calls" 2>/dev/null && pass "a half lazy.nvim folder is downloaded again" || fail "a half lazy.nvim folder is downloaded again: git calls: $(cat "${home}/git-calls" 2>/dev/null)"
else
  echo "SKIP a failed lazy.nvim download with a real Neovim: no nvim here"
fi

# Each plugin of the lock file needs its repository in tools/nvim-plugins.tsv,
# for tools/check-pins.sh.
missing="$(python3 -I - "$(dirname "$0")/.." <<'PY'
import json, sys
root = sys.argv[1]
lock = json.load(open(f"{root}/config/nvim/lazy-lock.json", encoding="utf-8"))
known = {line.split("\t")[0] for line in open(f"{root}/tools/nvim-plugins.tsv", encoding="utf-8") if line.strip() and not line.startswith("#")}
print(" ".join(sorted(set(lock) - known)))
PY
)"
[ -z "$missing" ] && pass "each locked plugin has a repository in tools/nvim-plugins.tsv" || fail "add these plugins to tools/nvim-plugins.tsv: ${missing}"
echo "RESULT failures=${failures}"
exit $((failures > 0))
