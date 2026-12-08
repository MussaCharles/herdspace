#!/usr/bin/env bash
# test-idempotent.sh proves how a script behaves on a machine that it already
# set up: a complete run, a partial run, and each way to handle a changed file,
# also --yes.
#
# Usage: tests/test-idempotent.sh SCRIPT SAMPLE_FILE [script options...]
set -uo pipefail
# shellcheck source=tests/sandbox-guard.sh
. "$(dirname "$0")/sandbox-guard.sh"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPT="${ROOT}/$1"
SAMPLE="$2"
shift 2
export PATH="${HOME}/.local/bin:${PATH}"
failures=0
pass() { printf 'PASS %s\n' "$1"; }
fail() { printf 'FAIL %s\n' "$1"; failures=$((failures + 1)); }
contains() { case "$1" in *"$2"*) pass "$3" ;; *) fail "$3: wanted [$2] in [${1: -300}]" ;; esac; }
lacks() { case "$1" in *"$2"*) fail "$3: found [$2]" ;; *) pass "$3" ;; esac; }
run_script() { "$SCRIPT" "$@" 2>&1 </dev/null; }
# The backups of the sample file only. Another file of the folder can have one.
backups() { find "$(dirname "$SAMPLE")" -maxdepth 1 -name "$(basename "$SAMPLE").bak-*" | wc -l | tr -d ' '; }
clear_backups() { find "$(dirname "$SAMPLE")" -maxdepth 1 -name "$(basename "$SAMPLE").bak-*" -delete; }

# A complete machine.
start="$(date +%s)"
out="$(run_script "$@")"
took=$(($(date +%s) - start))
contains "$out" 'Everything is already set up' 'complete: says that it is done'
case "$out" in *'Everything is already set up'*) ;; *) printf '%s\n' "$out" | tail -n 40 | sed 's/^/  | /' ;; esac
lacks "$out" '[todo]' 'complete: nothing to do'
# A complete machine takes 0 to 3 seconds on a Mac and in a container, also with
# 0.7 CPU. The slowest run in CI took 24 seconds, on an arm64 runner that took
# 192 seconds for the first setup, where the other runners took 42 to 53. The
# limit is 60 seconds, 2.5 times the slowest run. It finds a run that works
# again or hangs; the check for "[todo]" above finds a step that did not finish.
if [ "$took" -le 60 ]; then pass "complete: fast (${took}s)"; else fail "complete: fast (${took}s)"; fi
out="$(run_script --check "$@")"; rc=$?
contains "$out" 'Everything is already set up' 'check: says that it is done'
if [ "$rc" -eq 0 ]; then pass 'check: exit 0'; else fail "check: exit ${rc}"; fi

# A machine with one part missing.
cp "${HOME}/.p10k.zsh" "${HOME}/.p10k.saved"
rm -f "${HOME}/.p10k.zsh"
before="$(ls -l "$SAMPLE")"
out="$(run_script --check "$@")"; rc=$?
contains "$out" '.p10k.zsh is missing' 'partial check: names the missing file'
if [ "$rc" -eq 1 ]; then pass 'partial check: exit 1'; else fail "partial check: exit ${rc}"; fi
if [ ! -e "${HOME}/.p10k.zsh" ]; then pass 'partial check: changes nothing'; else fail 'partial check: changes nothing'; fi
out="$(run_script "$@")"
if cmp -s "${HOME}/.p10k.zsh" "${HOME}/.p10k.saved"; then pass 'partial: restores the file'; else fail 'partial: restores the file'; fi
lacks "$out" 'Everything is already set up' 'partial: reports work'
lacks "$out" '== System packages' 'partial: skips finished parts'
if [ "$before" = "$(ls -l "$SAMPLE")" ]; then pass 'partial: leaves other files'; else fail 'partial: leaves other files'; fi
rm -f "${HOME}/.p10k.saved"

# A changed file, with no terminal.
cp "$SAMPLE" "${SAMPLE}.saved"
echo '# a line that a person added' >>"$SAMPLE"
out="$(run_script --check "$@")"; rc=$?
contains "$out" 'differs from this repository' 'edited check: reports the file'
if [ "$rc" -eq 0 ]; then pass 'edited check: exit 0'; else fail "edited check: exit ${rc}"; fi
out="$(run_script "$@")"
contains "$out" 'Kept 1 file that' 'edited: keeps with no terminal'
contains "$(tail -n 1 "$SAMPLE")" 'a person added' 'edited: the file is unchanged'
out="$(run_script --keep-existing "$@")"
contains "$(tail -n 1 "$SAMPLE")" 'a person added' 'keep-existing: the file is unchanged'
[ "$(backups)" = 0 ] && pass 'keep-existing: no backup' || fail 'keep-existing: no backup'

# A person answers the question.
# The keys go out when the question shows, and the time limit is long, so that a
# slow runner has time to reach it. The run ends at once on a fast machine.
ask() { PTY_SEND_ON='Your choice:' python3 "${ROOT}/tests/pty_run.py" 90 "$1" "$SCRIPT" "${@:2}" 2>&1; }
out="$(ask 'k\n' "$@")"
contains "$out" 'differs from the herdspace version' 'ask: asks about the file'
contains "$(tail -n 1 "$SAMPLE")" 'a person added' 'ask: keep leaves the file'
out="$(ask 'r\n' "$@")"
if cmp -s "$SAMPLE" "${SAMPLE}.saved"; then pass 'ask: replace uses the repository file'; else fail 'ask: replace uses the repository file'; fi
[ "$(backups)" = 1 ] && pass 'ask: replace keeps a backup' || fail "ask: replace keeps a backup: $(backups)"
clear_backups

# Replace everything.
echo '# a line that a person added' >>"$SAMPLE"
out="$(run_script --replace-all "$@")"
if cmp -s "$SAMPLE" "${SAMPLE}.saved"; then pass 'replace-all: uses the repository file'; else fail 'replace-all: uses the repository file'; fi
[ "$(backups)" = 1 ] && pass 'replace-all: keeps a backup' || fail 'replace-all: keeps a backup'
clear_backups

# --yes, with no terminal: no question, the file is replaced after a backup,
# and the summary says so.
echo '# a line that a person added' >>"$SAMPLE"
out="$(run_script --yes "$@")"
if cmp -s "$SAMPLE" "${SAMPLE}.saved"; then pass 'yes: uses the repository file'; else fail 'yes: uses the repository file'; fi
[ "$(backups)" = 1 ] && pass 'yes: keeps a backup' || fail "yes: keeps a backup: $(backups)"
contains "$out" '--yes answered these questions:' 'yes: the summary lists the answers'
clear_backups

# A file from an older version that no person changed.
echo '# an older version' >"$SAMPLE"
# shellcheck source=bootstrap/lib/common.sh
( source "${ROOT}/bootstrap/lib/common.sh"; manifest_set "$SAMPLE" "$(file_sha "$SAMPLE")" )
out="$(run_script "$@")"
if cmp -s "$SAMPLE" "${SAMPLE}.saved"; then pass 'outdated: updates with no question'; else fail 'outdated: updates with no question'; fi
lacks "$out" 'Kept' 'outdated: is not kept'
clear_backups
rm -f "${SAMPLE}.saved"

out="$(run_script "$@")"
contains "$out" 'Everything is already set up' 'after all cases: done again'
printf 'RESULT idempotent failures=%s\n' "$failures"
[ "$failures" -eq 0 ]
