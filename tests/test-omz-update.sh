#!/usr/bin/env bash
# test-omz-update.sh sources config/shell/zshrc.zsh with a stub Oh My Zsh that
# prints the update mode, by the same rule as tools/check_for_upgrade.sh of
# Oh My Zsh: the zstyle first, then DISABLE_UPDATE_PROMPT and
# DISABLE_AUTO_UPDATE. The mode must be "disabled", also when ~/.zshrc set
# another mode before the herdspace shell.
# It needs zsh, and no network.
# Usage: tests/test-omz-update.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; failures=$((failures + 1)); }

command -v zsh >/dev/null || { echo "SKIP: no zsh"; exit 0; }
mkdir -p "$tmp/home/.oh-my-zsh"
cat >"$tmp/home/.oh-my-zsh/oh-my-zsh.sh" <<'STUB'
zstyle -s ':omz:update' mode mode || {
  mode=prompt
  [[ "$DISABLE_UPDATE_PROMPT" != true ]] || mode=auto
  [[ "$DISABLE_AUTO_UPDATE" != true ]] || mode=disabled
}
echo "OMZ-MODE=$mode"
STUB

# mode BEFORE: the update mode after BEFORE runs and the herdspace shell loads.
mode() {
  HOME="$tmp/home" zsh -f -c "$1
source '$ROOT/config/shell/zshrc.zsh'" 2>&1 </dev/null | sed -n 's/^OMZ-MODE=//p'
}

[ "$(mode '')" = disabled ] && pass 'Oh My Zsh never asks to update' || fail "Oh My Zsh never asks to update: [$(mode '')]"
for before in prompt reminder auto; do
  got="$(mode "zstyle ':omz:update' mode $before")"
  [ "$got" = disabled ] && pass "a mode $before set before the herdspace shell does not ask" || fail "a mode $before set before the herdspace shell does not ask: [$got]"
done
got="$(mode 'DISABLE_AUTO_UPDATE=false; DISABLE_UPDATE_PROMPT=true')"
[ "$got" = disabled ] && pass 'the old variables do not turn the update on' || fail "the old variables do not turn the update on: [$got]"

echo "RESULT failures=$failures"
[ "$failures" -eq 0 ]
