#!/usr/bin/env bash
# test-optional-tools.sh checks herdspace add and herdspace remove, the step of
# the setup that keeps the tools current, and the uninstall of the tools. Stub
# commands stand in for curl, brew, and uname, so it needs no network, and it
# works in a temporary home folder.
# Usage: tests/test-optional-tools.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; failures=$((failures + 1)); }
contains() { case "$1" in *"$2"*) pass "$3" ;; *) fail "$3: wanted [$2] in [${1:0:500}]" ;; esac; }
lacks() { case "$1" in *"$2"*) fail "$3: found [$2]" ;; *) pass "$3" ;; esac; }
sha() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d ' ' -f 1; else shasum -a 256 "$1" | cut -d ' ' -f 1; fi; }

export HOME="$tmp/home" XDG_CACHE_HOME="$tmp/home/.cache"
STATE="$HOME/.local/share/herdspace"
mkdir -p "$STATE" "$tmp/bin" "$tmp/release/lazydocker" "$tmp/release/btop/btop/bin" "$tmp/release/ncdu"

# The release files: a tar.gz with the program, as the real releases have.
printf '#!/bin/sh\necho lazydocker one\n' >"$tmp/release/lazydocker/lazydocker"
printf '#!/bin/sh\necho btop one\n' >"$tmp/release/btop/btop/bin/btop"
tar -czf "$tmp/release/lazydocker.tar.gz" -C "$tmp/release/lazydocker" lazydocker
tar -czf "$tmp/release/btop.tar.gz" -C "$tmp/release/btop" btop
printf '#!/bin/sh\necho ncdu 2.9.1\n' >"$tmp/release/ncdu/ncdu"
chmod 755 "$tmp/release/ncdu/ncdu"
tar -czf "$tmp/release/ncdu.tar.gz" -C "$tmp/release/ncdu" ncdu
printf 'a package of npm\n' >"$tmp/release/mermaid-cli.tgz"
pins() {
  printf 'lazydocker\t%s\tx86_64\thttps://example.invalid/lazydocker.tar.gz\t%s\n' "$1" "$(sha "$tmp/release/lazydocker.tar.gz")"
  printf 'btop\t1.0\tx86_64\thttps://example.invalid/btop.tar.gz\t%s\n' "$(sha "$tmp/release/btop.tar.gz")"
  printf 'ncdu\t2.9.1\tx86_64\thttps://example.invalid/ncdu.tar.gz\t%s\n' "$(sha "$tmp/release/ncdu.tar.gz")"
  printf 'mermaid-cli\t11.17.1\tany\thttps://example.invalid/mermaid-cli.tgz\t%s\n' "$(sha "$tmp/release/mermaid-cli.tgz")"
}
pins 1.0 >"$STATE/versions.tsv"

cat >"$tmp/bin/curl" <<'STUB'
#!/usr/bin/env bash
url="" out=""
while [ "$#" -gt 0 ]; do
  case "$1" in -o) out="$2"; shift ;; http*) url="$1" ;; esac
  shift
done
cp "$RELEASE_DIR/$(basename "$url")" "$out"
STUB
cat >"$tmp/bin/uname" <<'STUB'
#!/usr/bin/env bash
case "$1" in -m) echo x86_64 ;; *) echo "${FAKE_OS:-Linux}" ;; esac
STUB
# The stub brew keeps its formulas in a file, and logs each call.
cat >"$tmp/bin/brew" <<'STUB'
#!/usr/bin/env bash
echo "brew $*" >>"$HOME/brew.log"
list="$HOME/brew.formulas"
case "$1" in
  install) echo "$2" >>"$list" ;;
  uninstall) grep -vx "$2" "$list" >"$list.new"; mv "$list.new" "$list" ;;
  list) grep -qx "${3:-$2}" "$list" 2>/dev/null ;;
esac
STUB
# The stub npm makes the command of the package, and logs each call.
cat >"$tmp/bin/npm" <<'STUB'
#!/usr/bin/env bash
echo "npm $*" >>"$HOME/npm.log"
prefix=""
while [ "$#" -gt 0 ]; do case "$1" in --prefix) prefix="$2"; shift ;; esac; shift; done
mkdir -p "$prefix/node_modules/.bin"
printf '#!/bin/sh\necho 11.17.1\n' >"$prefix/node_modules/.bin/mmdc"
chmod 755 "$prefix/node_modules/.bin/mmdc"
STUB
# The stub dpkg-query has each library of Chromium, except libgbm1.
cat >"$tmp/bin/dpkg-query" <<'STUB'
#!/usr/bin/env bash
case "$*" in *libgbm1*) exit 1 ;; esac
printf 'install ok installed'
STUB
chmod 755 "$tmp/bin/curl" "$tmp/bin/uname" "$tmp/bin/brew" "$tmp/bin/npm" "$tmp/bin/dpkg-query"
export PATH="$HOME/.local/bin:$tmp/bin:/usr/bin:/bin" RELEASE_DIR="$tmp/release"
hs() { "$ROOT/bin/herdspace" "$@" 2>&1; }

# Linux: the list, add, and add again.
out="$(hs add)"
contains "$out" 'lazydocker  not installed' 'add with no name lists the tools'
contains "$out" 'btop        not installed' 'add with no name lists btop'
out="$(hs add lazydocker)"
contains "$out" 'lazydocker 1.0 is in ~/.local/bin' 'add installs the pinned release'
contains "$("$HOME/.local/bin/lazydocker")" 'lazydocker one' 'the added tool runs'
grep -qx lazydocker "$STATE/tools" && pass 'add records the tool' || fail 'add records the tool'
contains "$(hs add lazydocker)" 'lazydocker is added already' 'add again changes nothing'
contains "$(hs add)" 'lazydocker  added by herdspace' 'the list shows the added tool'
out="$(hs add vim)"; rc=$?
contains "$out" "'vim' is not an optional tool" 'add with an unknown name says so'
[ "$rc" -eq 2 ] && pass 'add with an unknown name exits 2' || fail "add with an unknown name exits 2: ${rc}"

# mermaid-cli comes from npm: the pinned file, its checksum, and a link to mmdc.
out="$(hs add mermaid-cli </dev/null)"
contains "$out" 'mermaid-cli 11.17.1: mmdc is in ~/.local/bin' 'add installs mermaid-cli with npm'
contains "$out" 'apt-get install -y --no-install-recommends libgbm1' 'add names the missing libraries of Chromium'
grep -q "npm install --prefix $STATE/npm/mermaid-cli" "$HOME/npm.log" && pass 'npm installs in the state folder' || fail "npm installs in the state folder: $(cat "$HOME/npm.log")"
contains "$("$HOME/.local/bin/mmdc")" '11.17.1' 'mmdc runs'
contains "$(hs add mermaid-cli)" 'mermaid-cli is added already' 'add mermaid-cli again changes nothing'
contains "$(hs add)" 'mermaid-cli added by herdspace' 'the list shows mermaid-cli'
out="$(hs remove mermaid-cli)"
contains "$out" 'Removed mermaid-cli' 'remove removes mermaid-cli'
contains "$out" '.cache/puppeteer stays' 'remove says that Chromium stays'
[ ! -e "$HOME/.local/bin/mmdc" ] && [ ! -e "$STATE/npm/mermaid-cli" ] && pass 'remove drops mmdc and its packages' || fail 'remove drops mmdc and its packages'
cp "$STATE/versions.tsv" "$tmp/good.tsv"
awk -F '\t' -v OFS='\t' '$1 == "mermaid-cli" {$5 = "0000"} {print}' "$tmp/good.tsv" >"$STATE/versions.tsv"
out="$(hs add mermaid-cli </dev/null)"
contains "$out" 'The checksum of mermaid-cli does not match' 'a wrong checksum stops the npm install'
[ ! -e "$HOME/.local/bin/mmdc" ] && pass 'a wrong checksum installs no mmdc' || fail 'a wrong checksum installs no mmdc'
cp "$tmp/good.tsv" "$STATE/versions.tsv"

# A wrong checksum installs nothing.
cp "$STATE/versions.tsv" "$tmp/good.tsv"
awk -F '\t' -v OFS='\t' '$1 == "btop" {$5 = "0000"} {print}' "$tmp/good.tsv" >"$STATE/versions.tsv"
out="$(hs add btop)"; rc=$?
contains "$out" 'The checksum of btop does not match' 'a wrong checksum stops the add'
[ "$rc" -ne 0 ] && [ ! -e "$HOME/.local/bin/btop" ] && ! grep -qx btop "$STATE/tools" && pass 'a wrong checksum installs nothing' || fail 'a wrong checksum installs nothing'
cp "$tmp/good.tsv" "$STATE/versions.tsv"

# A tool that you installed yourself stays yours.
mkdir -p "$tmp/own"
printf '#!/bin/sh\necho own btop\n' >"$tmp/own/btop"
chmod 755 "$tmp/own/btop"
contains "$(PATH="$tmp/own:$PATH" hs add btop)" 'btop is installed already, not by herdspace' 'add leaves your own tool alone'
contains "$(PATH="$tmp/own:$PATH" hs remove btop)" 'herdspace did not install btop' 'remove leaves your own tool alone'
[ -x "$tmp/own/btop" ] && pass 'your own tool stays' || fail 'your own tool stays'

# The setup keeps the added tools at the pinned version, as herdspace update does.
printf '#!/bin/sh\necho lazydocker two\n' >"$tmp/release/lazydocker/lazydocker"
tar -czf "$tmp/release/lazydocker.tar.gz" -C "$tmp/release/lazydocker" lazydocker
pins 2.0 >"$STATE/versions.tsv"
out="$(STATE="$STATE" bash -c 'source "$1/lib/herdspace/tools.sh"; tools_keep_current' _ "$ROOT" 2>&1)"
contains "$out" 'lazydocker 2.0' 'the setup installs the new pin of an added tool'
contains "$("$HOME/.local/bin/lazydocker")" 'lazydocker two' 'the new version runs'
lacks "$out" 'btop' 'the setup does not add a tool that is not on the list'

# With no terminal, the setup offers nothing and adds nothing.
out="$(STATE="$STATE" bash -c 'source "$1/lib/herdspace/tools.sh"; tools_offer' _ "$ROOT" </dev/null 2>&1)"
contains "$out" 'Add one later with: herdspace add NAME' 'with no terminal the setup only names the tools'
[ ! -e "$STATE/tools-asked" ] && [ ! -e "$HOME/.local/bin/btop" ] && pass 'with no terminal the setup adds nothing' || fail 'with no terminal the setup adds nothing'

# Each new version of herdspace asks again about each tool that is missing.
# A second setup of the same version asks nothing. The empty tools-asked of
# 0.20.0 and 0.21.0 counts as no version. pty_run.py gives the setup a terminal.
offer() { python3 "$ROOT/tests/pty_run.py" 6 "$2" env STATE="$STATE" PATH="$PATH" bash -c 'source "$1/lib/herdspace/tools.sh"; tools_offer "$2"' _ "$ROOT" "$1" 2>&1; }
: >"$STATE/tools-asked"
out="$(offer 0.22.1 'n\rn\rn\r')"
contains "$out" 'Add btop? [y/N]' 'an update asks again about a missing tool'
contains "$out" 'Add ncdu? [y/N]' 'an update asks about a new tool'
contains "$out" 'Add mermaid-cli? [y/N]' 'an update asks about mermaid-cli'
lacks "$out" 'Add lazydocker?' 'an update does not ask about a tool that is added'
contains "$out" 'The setup asks again after the next update.' 'the setup says when it asks again'
[ "$(cat "$STATE/tools-asked")" = 0.22.1 ] && pass 'the setup records the version' || fail "the setup records the version: $(cat "$STATE/tools-asked")"
[ -z "$(offer 0.22.1 'n\r')" ] && pass 'a second setup of the same version asks nothing' || fail 'a second setup of the same version asks nothing'
contains "$(offer 0.23.0 'n\rn\rn\r')" 'Add ncdu? [y/N]' 'the next version asks again'
contains "$(offer '@VERSION@' 'n\rn\rn\r')" 'Add ncdu? [y/N]' 'a setup from the repository asks'
[ -z "$(offer '@VERSION@' 'n\r')" ] && pass 'a setup from the repository asks one time' || fail 'a setup from the repository asks one time'

# An ncdu older than 2.5 is not good enough for the palette: herdspace add puts
# a new one in ~/.local/bin for this user, and the old one stays.
mkdir -p "$tmp/sys"
printf '#!/bin/sh\necho ncdu 1.18\n' >"$tmp/sys/ncdu"
chmod 755 "$tmp/sys/ncdu"
contains "$(PATH="$tmp/sys:$PATH" hs add)" '1.18 is installed, older than 2.5. herdspace add ncdu adds a new one for you' 'the list shows an old ncdu'
out="$(PATH="$tmp/sys:$PATH" offer 0.24.0 'n\rn\rn\r')"
contains "$out" 'ncdu 1.18 is installed, but the palette needs 2.5 or newer.' 'the setup names the old ncdu'
contains "$out" 'Add a new ncdu to ~/.local/bin, for you only? The old one stays. [y/N]' 'the setup offers a new ncdu for this user'
out="$(PATH="$HOME/.local/bin:$tmp/sys:$PATH" hs add ncdu)"
contains "$out" 'ncdu 1.18' 'add names the old ncdu'
contains "$out" 'ncdu 2.9.1 is in ~/.local/bin' 'add installs a new ncdu for this user'
contains "$(PATH="$HOME/.local/bin:$tmp/sys:$PATH" ncdu)" 'ncdu 2.9.1' 'the new ncdu comes first'
[ -x "$tmp/sys/ncdu" ] && pass 'the old ncdu stays' || fail 'the old ncdu stays'
contains "$(PATH="$HOME/.local/bin:$tmp/sys:$PATH" hs add ncdu)" 'ncdu is added already' 'add again changes nothing'
printf '#!/bin/sh\necho ncdu 2.6\n' >"$tmp/sys/ncdu"
hs remove ncdu >/dev/null
contains "$(PATH="$tmp/sys:$PATH" hs add ncdu)" 'ncdu is installed already, not by herdspace' 'a new enough ncdu stays yours'

# remove, and the uninstall.
contains "$(hs remove lazydocker)" 'Removed lazydocker' 'remove removes an added tool'
[ ! -e "$HOME/.local/bin/lazydocker" ] && ! grep -qx lazydocker "$STATE/tools" && pass 'remove drops the file and the record' || fail 'remove drops the file and the record'
contains "$(hs remove lazydocker)" 'lazydocker is not installed' 'remove of a missing tool says so'
hs add btop >/dev/null
contains "$(hs uninstall --check)" 'btop (an optional tool of herdspace add)' 'the uninstall check names the added tool'
[ -x "$HOME/.local/bin/btop" ] && pass 'the uninstall check changes nothing' || fail 'the uninstall check changes nothing'
hs uninstall --yes >/dev/null
[ ! -e "$HOME/.local/bin/btop" ] && pass 'the uninstall removes the added tool' || fail 'the uninstall removes the added tool'

# macOS: the tools come from Homebrew.
mkdir -p "$STATE"
export FAKE_OS=Darwin
contains "$(hs add btop)" '[ok]   btop' 'on macOS add uses Homebrew'
grep -qx 'brew install btop' "$HOME/brew.log" && pass 'on macOS add runs brew install' || fail 'on macOS add runs brew install'
hs remove btop >/dev/null
grep -qx 'brew uninstall btop' "$HOME/brew.log" && pass 'on macOS remove runs brew uninstall' || fail 'on macOS remove runs brew uninstall'

echo "RESULT failures=${failures}"
exit $((failures > 0))
