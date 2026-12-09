#!/usr/bin/env bash
# test-partial-setup.sh checks a setup that stops before its end, in
# temporary home folders. A helper runs functions of the setup. Stub cp and
# mv programs stop the helper at chosen points, as a kill -9 or a lost
# connection would. The test checks that each file is the whole old or the
# whole new file, that the next run says so and cleans up, that a check lists
# the stopped setup, and that the uninstall works after it. It needs bash and
# no network.
# Usage: tests/test-partial-setup.sh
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
leftovers() { find "$1" -name '*.hs-tmp.*' -o -name '*.hs-new' | head -n 3; }

# Stubs: systemctl and defaults log each call. A real one would change this machine.
mkdir -p "$tmp/bin"
for stub in systemctl defaults; do
  printf '#!/usr/bin/env bash\necho "%s $*" >>"$STUB_LOG"\n' "$stub" >"$tmp/bin/$stub"
  chmod 755 "$tmp/bin/$stub"
done
export PATH="$tmp/bin:$PATH" STUB_LOG="$tmp/stub.log"

# A cp and an mv that stop the helper (kill -9) when STOP_AT matches their last
# argument. The cp writes half the file first, as a stop in the middle would.
mkdir -p "$tmp/stop"
cat >"$tmp/stop/cp" <<'SH'
#!/usr/bin/env bash
last="${!#}"
case "$last" in
  $STOP_AT) head -c 20 "${@: -2:1}" >"$last"; kill -9 "$PPID"; exit 1 ;;
esac
exec /bin/cp "$@"
SH
cat >"$tmp/stop/mv" <<'SH'
#!/usr/bin/env bash
last="${!#}"
case "$last" in
  $STOP_AT) kill -9 "$PPID"; exit 1 ;;
esac
exec /bin/mv "$@"
SH
chmod 755 "$tmp/stop/"*

cat >"$tmp/seed.sh" <<SCRIPT
#!/usr/bin/env bash
set -euo pipefail
export HOME="\$1"
REPO_ROOT="$ROOT"
source "$ROOT/bootstrap/lib/common.sh"
source "$ROOT/bootstrap/lib/shell.sh"
source "$ROOT/bootstrap/lib/client.sh"
MODE="\${SEED_MODE:-ask}"
UI_COLOR=0
shift
eval "\$1"
SCRIPT
chmod 755 "$tmp/seed.sh"
seed() { "$tmp/seed.sh" "$1" "$2" </dev/null 2>&1; }
stopped_seed() { STOP_AT="$2" PATH="$tmp/stop:$PATH" "$tmp/seed.sh" "$1" "$3" </dev/null >/dev/null 2>&1; }
LAZY="${ROOT}/config/lazygit/config.yml"
STEPS='
  start_run_mark
  install_file "${REPO_ROOT}/config/lazygit/config.yml" "${HOME}/.config/lazygit/config.yml"
  install_tree "${REPO_ROOT}/lib/herdspace" "${HOME}/.local/lib/herdspace"
  install_file "${REPO_ROOT}/bin/herdspace" "${HOME}/.local/bin/herdspace" 755
  ensure_block "${HOME}/.zshrc" herdspace "export FROM_HERDSPACE=1" top
'

# ---------- 1: a stop while a file is copied
H="$tmp/one"
mkdir -p "$H/.config/lazygit"
printf 'mine: 1\n' >"$H/.config/lazygit/config.yml"
seed "$H" 'manifest_set "${HOME}/.config/lazygit/config.yml" "$(file_sha "${HOME}/.config/lazygit/config.yml")"' >/dev/null
# The manifest says no person changed the file, so the setup replaces it. The stop comes in the copy.
stopped_seed "$H" '*/.config.yml.hs-tmp.*' "$STEPS"
[ "$(cat "$H/.config/lazygit/config.yml")" = 'mine: 1' ] && pass 'a stop in the copy leaves the whole old file' || fail "a stop in the copy leaves the whole old file: $(cat "$H/.config/lazygit/config.yml")"
here "$H/.local/share/herdspace/run-in-progress" 'a stopped setup leaves the run marker'
[ -n "$(leftovers "$H")" ] && pass 'the stop leaves a temporary file' || fail 'the stop leaves a temporary file'

# A check lists the stopped setup and changes nothing.
out="$(SEED_MODE=check seed "$H" 'start_run_mark; echo "TODO=$TODO"')"
contains "$out" 'stopped before its end' 'a check names the stopped setup'
contains "$out" 'TODO=1' 'a check counts the stopped setup as work to do'
[ -n "$(leftovers "$H")" ] && pass 'a check removes nothing' || fail 'a check removes nothing'

# The next run says so, cleans up, and finishes.
out="$(seed "$H" "$STEPS end_run_mark")"
contains "$out" 'The last setup, from' 'the next run names the stopped setup'
contains "$out" 'cleans up after it and finishes the setup' 'the next run says that it cleans up'
[ -z "$(leftovers "$H")" ] && pass 'the next run removes the temporary files' || fail "the next run removes the temporary files: $(leftovers "$H")"
cmp -s "$LAZY" "$H/.config/lazygit/config.yml" && pass 'the next run writes the file' || fail 'the next run writes the file'
gone "$H/.local/share/herdspace/run-in-progress" 'a setup that ends removes the run marker'

# ---------- 2: a stop just before a block goes in place
H="$tmp/two"
mkdir -p "$H"
printf 'export MINE=1\n' >"$H/.zshrc"
chmod 600 "$H/.zshrc"
stopped_seed "$H" "$H/.zshrc" "$STEPS"
[ "$(cat "$H/.zshrc")" = 'export MINE=1' ] && pass 'a stop before the rename leaves the whole old ~/.zshrc' || fail "a stop before the rename leaves the old ~/.zshrc: $(cat "$H/.zshrc")"
seed "$H" "$STEPS end_run_mark" >/dev/null
contains "$(cat "$H/.zshrc")" 'export FROM_HERDSPACE=1' 'the next run adds the block'
contains "$(cat "$H/.zshrc")" 'export MINE=1' 'your lines stay'
[ "$(stat -c %a "$H/.zshrc" 2>/dev/null || stat -f %Lp "$H/.zshrc")" = 600 ] && pass 'the rename keeps the permissions of the file' || fail 'the rename keeps the permissions of the file'
[ -z "$(leftovers "$H")" ] && pass 'no temporary file is left' || fail 'no temporary file is left'

# A ~/.zshrc that is a link, for example of a dotfile manager, stays a link.
H="$tmp/link"
mkdir -p "$H/dotfiles"
printf 'export MINE=1\n' >"$H/dotfiles/zshrc"
ln -s "$H/dotfiles/zshrc" "$H/.zshrc"
seed "$H" "$STEPS end_run_mark" >/dev/null
[ -L "$H/.zshrc" ] && pass 'a linked ~/.zshrc stays a link' || fail 'a linked ~/.zshrc stays a link'
contains "$(cat "$H/dotfiles/zshrc")" 'export FROM_HERDSPACE=1' 'the block goes into the linked file'

# ---------- 3: a stop in the middle of a folder, and a half record of the machine
H="$tmp/three"
mkdir -p "$H"
stopped_seed "$H" '*/.uninstall.sh.hs-tmp.*' "$STEPS"
mkdir -p "$H/.local/share/herdspace/before.Ab12Cd"
printf '%s\t%s\n' "$H/.local/lib/herdspace/not-written.sh" 0000 >>"$H/.local/share/herdspace/manifest.tsv"
out="$(seed "$H" "$STEPS end_run_mark")"
gone "$H/.local/share/herdspace/before.Ab12Cd" 'the next run removes a half record of the machine'
lacks "$(cat "$H/.local/share/herdspace/manifest.tsv")" 'not-written.sh' 'the next run drops the manifest line of a file that is not there'
cmp -s "$ROOT/lib/herdspace/uninstall.sh" "$H/.local/lib/herdspace/uninstall.sh" && pass 'the next run writes the whole folder' || fail 'the next run writes the whole folder'

# A stop in the first file of a folder, before the manifest names the folder:
# the uninstall still finds its temporary file.
H="$tmp/first"
mkdir -p "$H"
stopped_seed "$H" '*/.common.sh.hs-tmp.*' "$STEPS"
[ -n "$(find "$H/.local/lib/herdspace" -name '.common.sh.hs-tmp.*')" ] && pass 'the stop left a temporary file in a new folder' || fail 'the stop left a temporary file in a new folder'
HOME="$H" "$ROOT/bin/herdspace" uninstall --yes >/dev/null 2>&1
[ -z "$(leftovers "$H")" ] && pass 'the uninstall finds a temporary file that the manifest does not name' || fail "the uninstall finds the temporary file: $(leftovers "$H")"

# ---------- 4: the message when a setup stops
H="$tmp/four"
mkdir -p "$H"
out="$(seed "$H" 'start_run_mark; die "a test error"')"
contains "$out" 'The setup stopped before its end. Run the same command again to finish it.' 'a stopped setup says how to finish it'
contains "$out" "${ROOT}/bin/herdspace uninstall --check" 'with no herdspace command yet, it names the uninstall of the release'
out="$(seed "$H" "$STEPS end_run_mark")"
lacks "$out" 'The setup stopped before its end' 'a setup that ends prints no stop message'
# Ctrl-C. A job with & ignores SIGINT, so perl sets it back, as at a terminal.
perl -e '$SIG{INT} = "DEFAULT"; exec @ARGV or die' "$tmp/seed.sh" "$H" 'start_run_mark; sleep 5' </dev/null >"$tmp/int.log" 2>&1 &
pid=$!
for _ in $(seq 1 50); do [ ! -f "$H/.local/share/herdspace/run-in-progress" ] || break; sleep 0.1; done
sleep 0.3
pkill -INT -P "$pid"; kill -INT "$pid"
wait "$pid"; rc=$?
[ "$rc" -eq 130 ] && pass 'Ctrl-C ends the setup with exit 130' || fail "Ctrl-C ends the setup with exit 130: ${rc}"
contains "$(cat "$tmp/int.log")" 'The setup stopped before its end' 'Ctrl-C prints how to finish the setup'

# A stop just after the hash went in the manifest, before the rename: the
# next run finishes the rename, so the file and its hash match.
H="$tmp/rename"
mkdir -p "$H"
stopped_seed "$H" "$H/.local/bin/herdspace" "$STEPS"
gone "$H/.local/bin/herdspace" 'the stop came before the rename'
seed "$H" 'start_run_mark; end_run_mark' >/dev/null
cmp -s "$ROOT/bin/herdspace" "$H/.local/bin/herdspace" && pass 'the next run finishes the rename' || fail 'the next run finishes the rename'
[ -z "$(leftovers "$H")" ] && pass 'no temporary file is left after the rename' || fail 'no temporary file is left after the rename'

# ---------- 5: the uninstall after a stopped setup
H="$tmp/five"
mkdir -p "$H"
printf 'export MINE=1\n' >"$H/.zshrc"
stopped_seed "$H" "$H/.local/bin/.herdspace.hs-tmp.*" "$STEPS"
here "$H/.local/lib/herdspace/uninstall.sh" 'the stop came after the modules of herdspace'
gone "$H/.local/bin/herdspace" 'the stop came before the herdspace command'
out="$(HOME="$H" "$ROOT/bin/herdspace" uninstall --check 2>&1)"
contains "$out" 'stopped before its end' 'the uninstall check names the stopped setup'
contains "$out" 'a temporary file of the stopped setup' 'the uninstall check lists the temporary file'
out="$(HOME="$H" "$ROOT/bin/herdspace" uninstall --yes 2>&1)"; rc=$?
[ "$rc" -eq 0 ] && pass 'the uninstall after a stopped setup exits 0' || fail "the uninstall after a stopped setup exits 0: ${rc}: ${out}"
gone "$H/.local/lib/herdspace" 'the uninstall removes what the stopped setup wrote'
gone "$H/.local/share/herdspace" 'the uninstall removes the state and the run marker'
[ -z "$(leftovers "$H")" ] && pass 'the uninstall removes the temporary files' || fail "the uninstall removes the temporary files: $(leftovers "$H")"
[ "$(cat "$H/.zshrc")" = 'export MINE=1' ] && pass 'your ~/.zshrc stays as it was' || fail "your ~/.zshrc stays: $(cat "$H/.zshrc")"

# ---------- 6: a stop in a git command of a pinned repository
# A kill in git can leave .git/index.lock, and the next git command there fails.
# The next run cleans up after the stopped setup, so the download goes on.
up="$tmp/upstream"
git init -q "$up"
git -C "$up" -c user.name=t -c user.email=t@t commit -q --allow-empty -m one
git -C "$up" config uploadpack.allowAnySHA1InWant true
ref="$(git -C "$up" rev-parse HEAD)"
H="$tmp/six"
mkdir -p "$H"
seed "$H" "start_run_mark; mkdir -p \"\$HOME/.oh-my-zsh\"; git -C \"\$HOME/.oh-my-zsh\" init -q; git -C \"\$HOME/.oh-my-zsh\" remote add origin 'file://$up'; touch \"\$HOME/.oh-my-zsh/.git/index.lock\"" >/dev/null
here "$H/.oh-my-zsh/.git/index.lock" 'the stop left a git lock file'
out="$(seed "$H" "start_run_mark; git_pin 'file://$up' \"\$HOME/.oh-my-zsh\" '$ref'")"; rc=$?
[ "$rc" -eq 0 ] && pass 'the next run downloads the pinned repository after a stop in git' || fail "the next run downloads the pinned repository after a stop in git: ${rc}: ${out}"
[ "$(git -C "$H/.oh-my-zsh" rev-parse HEAD 2>/dev/null)" = "$ref" ] && pass 'the pinned commit is in place' || fail 'the pinned commit is in place'
gone "$H/.oh-my-zsh/.git/index.lock" 'the git lock file of the stopped setup is gone'
lacks "$out" 'fatal:' 'git prints no error'
# With no stopped setup, a lock file stays: a git command of a person can hold it.
H="$tmp/six-b"
mkdir -p "$H/.oh-my-zsh"
git -C "$H/.oh-my-zsh" init -q
touch "$H/.oh-my-zsh/.git/index.lock"
seed "$H" "git_pin 'file://$up' \"\$HOME/.oh-my-zsh\" '$ref'" >/dev/null
here "$H/.oh-my-zsh/.git/index.lock" 'with no stopped setup, the lock file stays'

# ---------- 7: a Ctrl-C while the setup names a temporary file
# bash still runs a command after a Ctrl-C stopped one of its $(...), with
# the empty output, and its INT trap runs only after that command. On macOS,
# cp FILE "" then copies FILE into the current folder. Slow dirname and
# basename programs make the setup spend most of its time in a $(...).
mkdir -p "$tmp/slow"
for c in dirname basename; do
  printf '#!/usr/bin/env bash\nsleep 0.05\nexec /usr/bin/%s "$@"\n' "$c" >"$tmp/slow/$c"
done
chmod 755 "$tmp/slow/"*
H="$tmp/seven"
mkdir -p "$H/cwd"
LOOP='start_run_mark; mkdir -p "$HOME/w"; : >"$HOME/ready"; while :; do rm -f "$HOME/w/init.lua"; write_file "${REPO_ROOT}/config/lazygit/config.yml" "$HOME/w/init.lua" 644; done'
# Each wait has a limit. The loop of the setup never ends by itself, so a
# setup that is not ready, or a Ctrl-C that does not end it, would hang the
# test for ever. A job of CI once hung here for 13 minutes (issue 524).
ctrl_c_ok=1
for round in $(seq 1 40); do
  rm -f "$H/ready"
  (cd "$H/cwd" && PATH="$tmp/slow:$PATH" exec perl -e 'setpgrp(0, 0); $SIG{INT} = "DEFAULT"; exec @ARGV' "$tmp/seed.sh" "$H" "$LOOP" </dev/null >/dev/null 2>&1) &
  pid=$!
  # A busy machine needs more than 5 seconds to reach the ready mark: wait up to 60.
  for _ in $(seq 1 1200); do [ -f "$H/ready" ] && break; sleep 0.05; done
  if [ ! -f "$H/ready" ]; then
    fail "round ${round}: the setup was not ready after 60 seconds"
    ctrl_c_ok=0
  else
    sleep "0.$((RANDOM % 20 + 5))"
    kill -INT -- "-$pid" 2>/dev/null
    # The Ctrl-C must end the setup within 20 seconds.
    for _ in $(seq 1 400); do kill -0 "$pid" 2>/dev/null || break; sleep 0.05; done
    if kill -0 "$pid" 2>/dev/null; then
      fail "round ${round}: a Ctrl-C did not end the setup within 20 seconds"
      ps -o pid,ppid,pgid,stat,etime,args -g "$pid" 2>/dev/null | head -n 8
      ctrl_c_ok=0
    fi
  fi
  if kill -0 "$pid" 2>/dev/null; then
    kill -KILL -- "-$pid" 2>/dev/null
    kill -KILL "$pid" 2>/dev/null
  fi
  wait "$pid" 2>/dev/null
  [ "$ctrl_c_ok" = 1 ] || break
done
[ -z "$(ls -A "$H/cwd")" ] && pass 'a Ctrl-C while the setup writes a file leaves no file in the current folder' || fail "a Ctrl-C leaves files in the current folder: $(ls -A "$H/cwd" | head -n 3)"

# No cp, mv, or rm of the setup or the herdspace command takes a path from a
# $(...), which a Ctrl-C can leave empty.
bad="$(grep -nE '(^|[;&|[:space:]])(cp|mv|rm)( -[a-zA-Z]+)* [^#]*"[^"]*\$\(' "$ROOT"/bootstrap/lib/*.sh "$ROOT"/bootstrap/platforms/*.sh "$ROOT"/lib/herdspace/*.sh "$ROOT"/bin/herdspace "$ROOT"/bootstrap.sh "$ROOT"/install.sh | grep -v "printf '" || true)"
[ -z "$bad" ] && pass 'no cp, mv, or rm takes a path from a $(...)' || fail "cp, mv, or rm with a path from a \$(...): ${bad}"

echo "RESULT failures=${failures}"
exit $((failures > 0))
