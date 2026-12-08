#!/usr/bin/env bash
# test-herdspace-cmd.sh checks the herdspace command with a stub curl: the
# version, the notice once a day, the switch that turns it off, a missing
# network, and an update with the saved role and options.
# It needs bash and no network.
# Usage: tests/test-herdspace-cmd.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; failures=$((failures + 1)); }
contains() { case "$1" in *"$2"*) pass "$3" ;; *) fail "$3: wanted [$2] in [${1:0:500}]" ;; esac; }
lacks() { case "$1" in *"$2"*) fail "$3: found [$2]" ;; *) pass "$3" ;; esac; }

export HOME="$tmp/home" XDG_CACHE_HOME="$tmp/home/.cache"
mkdir -p "$HOME/.local/share/herdspace" "$tmp/bin" "$tmp/release"
# The stub curl logs each call. LATEST is the tag of the latest release, and an
# empty LATEST is a missing network.
cat >"$tmp/bin/curl" <<'STUB'
#!/usr/bin/env bash
echo "curl $*" >>"$HOME/curl.log"
url="" out=""
while [ "$#" -gt 0 ]; do
  case "$1" in -o) out="$2"; shift ;; http*) url="$1" ;; esac
  shift
done
[ -n "${LATEST:-}" ] || exit 7
case "$url" in
  */releases/latest) printf 'HTTP/2 302\r\nlocation: https://github.com/o/r/releases/tag/%s\r\n\r\n' "$LATEST" ;;
  */download/9.9.9/*) exit 22 ;;
  */download/*) cp "$RELEASE_DIR/$(basename "$url")" "$out" ;;
esac
STUB
chmod 755 "$tmp/bin/curl"
export PATH="$tmp/bin:$PATH" RELEASE_DIR="$tmp/release"
hs() { "$ROOT/bin/herdspace" "$@" 2>&1; }
echo 0.7.0 >"$HOME/.local/share/herdspace/version"

# version and --version.
out="$(LATEST=0.7.1 hs --version)"
contains "$out" 'herdspace 0.7.0' '--version shows the installed version'
contains "$out" 'The latest release: 0.7.1. Run: herdspace update' '--version shows a newer release'
[ "$out" = "$(LATEST=0.7.1 hs version)" ] && pass 'version and --version print the same text' || fail 'version and --version print the same text'
contains "$(LATEST=0.7.0 hs --version)" 'This is the latest version' '--version says when the version is the latest'
contains "$(LATEST='' hs --version)" 'GitHub did not answer' '--version says when GitHub does not answer'
contains "$(LATEST=0.10.0 hs --version)" 'Run: herdspace update' '0.10.0 is newer than 0.7.0'

# The help, and an unknown command.
out="$(hs help)"
contains "$out" 'Usage: herdspace update' 'help shows the usage'
lacks "$out" 'set -' 'help shows no line of the script'
contains "$out" 'herdspace uninstall --check' 'help lists uninstall --check'
contains "$out" 'herdspace uninstall [--yes]' 'help lists uninstall'
out="$(hs --update)"; rc=$?
contains "$out" "herdspace: '--update' is not a herdspace command." 'an unknown command says that it is unknown'
contains "$out" "Did you mean 'herdspace update'?" '--update suggests herdspace update'
contains "$out" "Run 'herdspace help' for the usage." 'an unknown command says where the help is'
lacks "$out" 'Usage: herdspace update' 'an unknown command does not print the whole help'
[ "$rc" -eq 2 ] && pass "an unknown command exits 2" || fail "an unknown command exits 2: ${rc}"
lacks "$(hs foo)" 'Did you mean' 'an unknown word gets no suggestion'
lacks "$(LATEST=0.6.9 hs --version)" 'Run: herdspace update' '0.6.9 is not newer than 0.7.0'

# The notice: the first shell starts the check in the background, a later
# shell prints the line, and only once a day.
rm -rf "$XDG_CACHE_HOME" "$HOME/curl.log"
out="$(LATEST=0.7.1 hs notice)"
lacks "$out" 'available' 'the first shell prints nothing, because the check runs in the background'
for _ in 1 2 3 4 5 6 7 8 9 10; do [ -s "$XDG_CACHE_HOME/herdspace/latest" ] && break; sleep 0.2; done
contains "$(cat "$XDG_CACHE_HOME/herdspace/latest" 2>/dev/null)" '0.7.1' 'the background check saves the latest tag'
out="$(LATEST=0.7.1 hs notice)"
contains "$out" 'herdspace 0.7.1 is available (you have 0.7.0). Run: herdspace update' 'the next shell prints the notice'
contains "$out" 'releases/tag/0.7.1' 'the notice links what changed'
lacks "$(LATEST=0.7.1 hs notice)" 'available' 'the notice shows only once a day'
calls="$(grep -c 'releases/latest' "$HOME/curl.log")"
[ "$calls" -eq 1 ] && pass 'the shell asks GitHub at most once a day' || fail "the shell asks GitHub at most once a day: ${calls} calls"

rm -rf "$XDG_CACHE_HOME" "$HOME/curl.log"
out="$(HERDSPACE_UPDATE_CHECK=0 LATEST=0.7.1 hs notice)"
[ -z "$out" ] && [ ! -e "$HOME/curl.log" ] && pass 'HERDSPACE_UPDATE_CHECK=0 sends no request' || fail 'HERDSPACE_UPDATE_CHECK=0 sends no request'

rm -rf "$XDG_CACHE_HOME"
start=$(date +%s)
out="$(LATEST='' hs notice)"
[ $(($(date +%s) - start)) -le 1 ] && [ -z "$out" ] && pass 'with no network, the notice prints nothing and does not wait' || fail 'with no network, the notice prints nothing and does not wait'

echo 0.7.1 >"$XDG_CACHE_HOME/herdspace/latest"
echo dev >"$HOME/.local/share/herdspace/version"
lacks "$(LATEST=0.7.1 hs notice)" 'available' 'a setup from the repository gets no notice'
echo 0.7.0 >"$HOME/.local/share/herdspace/version"

# update: the saved role and options, and the checksum.
contains "$(LATEST=0.7.1 hs update)" 'No setup is saved' 'update with no saved setup says what to do'
printf 'role=client\nos=linux\narg=--server\narg=box\narg=--no-ghostty\n' >"$HOME/.local/share/herdspace/last-setup"
printf '#!/usr/bin/env bash\necho "SETUP $* VERSION=$HS_VERSION" >"$HOME/setup.log"\n' >"$tmp/release/bootstrap.sh"
(cd "$tmp/release" && { sha256sum bootstrap.sh 2>/dev/null || shasum -a 256 bootstrap.sh; } >SHA256SUMS)
out="$(LATEST=0.7.1 hs update --skip-mission-control)"
contains "$out" 'Updating herdspace from 0.7.0 to 0.7.1' 'update names both versions'
lacks "$out" 'unbound variable' 'update ends with no unbound variable'
contains "$(cat "$HOME/setup.log" 2>/dev/null)" 'SETUP client --os linux --server box --no-ghostty --skip-mission-control VERSION=0.7.1' 'update runs the setup with the saved role and options, and the new ones'
rm -f "$HOME/setup.log"
out="$(LATEST=0.7.0 hs update)"
contains "$out" 'herdspace 0.7.0 is the latest release. Nothing to update.' 'update on the latest release says that nothing is new'
contains "$out" 'herdspace update --force' 'update on the latest release names --force'
[ ! -e "$HOME/setup.log" ] && pass 'update on the latest release runs no setup' || fail 'update on the latest release runs no setup'
out="$(LATEST=0.7.0 hs update --force --skip-mission-control)"
contains "$out" 'because of --force' 'update --force says why the setup runs'
contains "$(cat "$HOME/setup.log" 2>/dev/null)" 'SETUP client --os linux --server box --no-ghostty --skip-mission-control VERSION=0.7.0' 'update --force runs the setup, and does not pass --force to it'
rm -f "$HOME/setup.log"
echo 'echo changed' >>"$tmp/release/bootstrap.sh"
out="$(LATEST=0.7.1 hs update)"
contains "$out" 'The checksum of bootstrap.sh is wrong' 'update stops when the checksum does not match'
[ ! -e "$HOME/setup.log" ] && pass 'a wrong checksum runs no setup' || fail 'a wrong checksum runs no setup'
contains "$(LATEST='' hs update)" 'GitHub did not answer' 'update with no network changes nothing'

# update --version: the checks of the tag, a stop at the installed version, and
# an older release that does not know a saved option.
printf 'role=client\nos=linux\narg=--server\narg=box\narg=--no-ghostty\narg=--keep-terminal-look\n' >"$HOME/.local/share/herdspace/last-setup"
printf '#!/usr/bin/env bash\n# Options: --os, --server HOST, --no-ghostty\necho "SETUP $* VERSION=$HS_VERSION" >"$HOME/setup.log"\n' >"$tmp/release/bootstrap.sh"
(cd "$tmp/release" && { sha256sum bootstrap.sh 2>/dev/null || shasum -a 256 bootstrap.sh; } >SHA256SUMS)
rm -f "$HOME/setup.log" "$HOME/curl.log"
echo 0.8.0 >"$HOME/.local/share/herdspace/version"
out="$(LATEST=0.9.0 hs update --version 0.7.0)"
contains "$out" 'Going back from herdspace 0.8.0 to the older release 0.7.0.' 'update --version names a step back'
contains "$out" 'does not know the option --keep-terminal-look' 'update --version names a saved option that the older release does not know'
contains "$(cat "$HOME/setup.log" 2>/dev/null)" 'SETUP client --os linux --server box --no-ghostty VERSION=0.7.0' 'update --version runs the older setup with the options that it knows'
lacks "$(cat "$HOME/setup.log" 2>/dev/null)" '--keep-terminal-look' 'update --version leaves out the unknown option'
[ -z "$(grep 'releases/latest' "$HOME/curl.log")" ] && pass 'update --version does not ask for the latest release' || fail 'update --version does not ask for the latest release'
rm -f "$HOME/setup.log"
out="$(LATEST=0.9.0 hs update --version=0.9.0)"
contains "$out" 'Changing herdspace from 0.8.0 to 0.9.0.' 'update --version=TAG goes to a newer release too'
rm -f "$HOME/setup.log"
echo 0.7.0 >"$HOME/.local/share/herdspace/version"
out="$(LATEST=0.9.0 hs update --version 0.7.0)"
contains "$out" 'herdspace 0.7.0 is installed already. Nothing to change.' 'update --version of the installed version changes nothing'
contains "$out" 'herdspace update --version 0.7.0 --force' 'update --version of the installed version names --force'
[ ! -e "$HOME/setup.log" ] && pass 'update --version of the installed version runs no setup' || fail 'update --version of the installed version runs no setup'
out="$(LATEST=0.9.0 hs update --version 0.7.0 --force)"
contains "$out" 'because of --force' 'update --version with --force runs the setup again'
[ -e "$HOME/setup.log" ] && pass 'update --version with --force runs the setup' || fail 'update --version with --force runs the setup'
rm -f "$HOME/setup.log"
out="$(LATEST=0.9.0 hs update --version v0.7.0)"; rc=$?
contains "$out" 'has no v in front. Use: herdspace update --version 0.7.0' 'update --version with a v says what to use'
[ "$rc" -eq 1 ] && [ ! -e "$HOME/setup.log" ] && pass 'a tag with a v runs no setup' || fail "a tag with a v runs no setup: ${rc}"
contains "$(LATEST=0.9.0 hs update --version latest)" "'latest' is not a release tag" 'update --version with a word says that it is not a tag'
contains "$(LATEST=0.9.0 hs update --version '0.7.0;ls')" 'is not a release tag' 'update --version with odd characters is refused'
contains "$(LATEST=0.9.0 hs update --version)" '--version needs a release tag' 'update --version with no tag says what is missing'
out="$(LATEST=0.9.0 hs update --version 9.9.9)"; rc=$?
contains "$out" 'Could not download bootstrap.sh of 9.9.9. Does this release exist?' 'update --version of a missing release says so'
[ "$rc" -eq 1 ] && [ ! -e "$HOME/setup.log" ] && pass 'a missing release runs no setup' || fail "a missing release runs no setup: ${rc}"
contains "$(hs help)" 'herdspace update --version TAG' 'help shows update --version'
echo 0.7.0 >"$HOME/.local/share/herdspace/version"

# keys: show the mode, and change it with the setup of the installed release.
mkdir -p "$HOME/.local/share/herdspace/0.7.0"
printf '#!/usr/bin/env bash\necho "KEYS-SETUP $*" >"$HOME/keys.log"\n' >"$HOME/.local/share/herdspace/0.7.0/bootstrap.sh"
printf 'role=client\nos=linux\narg=--server\narg=box\narg=--use-herdspace-keys\n' >"$HOME/.local/share/herdspace/last-setup"
contains "$(hs keys)" 'The keys: herdr' 'keys shows the herdr mode by default'
out="$(hs keys normal)"
contains "$(cat "$HOME/keys.log" 2>/dev/null)" 'KEYS-SETUP client --os linux --server box --keep-terminal-keys' 'keys normal runs the setup with the saved options and --keep-terminal-keys only'
lacks "$(cat "$HOME/keys.log" 2>/dev/null)" '--use-herdspace-keys' 'keys normal drops the old key option'
rm -f "$HOME/keys.log"
mkdir -p "$HOME/.config/herdspace" && echo terminal >"$HOME/.config/herdspace/keys"
contains "$(hs keys)" 'The keys: normal' 'keys shows the normal mode'
contains "$(hs keys normal)" 'Nothing to change' 'keys normal in the normal mode changes nothing'
[ ! -e "$HOME/keys.log" ] && pass 'keys in the same mode runs no setup' || fail 'keys in the same mode runs no setup'
hs keys herdr >/dev/null
contains "$(cat "$HOME/keys.log" 2>/dev/null)" '--use-herdspace-keys' 'keys herdr runs the setup with --use-herdspace-keys'
out="$(hs keys fancy)"; rc=$?
contains "$out" "'fancy' is not a key mode" 'keys with a wrong word says so'
[ "$rc" -eq 2 ] && pass 'keys with a wrong word exits 2' || fail "keys with a wrong word exits 2: ${rc}"
printf 'role=server\n' >"$HOME/.local/share/herdspace/last-setup"
contains "$(hs keys normal)" 'on a client machine' 'keys on a server says that it is for a client'

# editor: show the editor and where it comes from, save a choice for herdspace
# only, and forget it. The order is HOPEN_EDITOR, the saved editor, VISUAL, EDITOR, nano, vi.
rm -f "$HOME/.config/herdspace/editor-command"
printf '#!/bin/sh\n' >"$tmp/bin/myeditor"
chmod 755 "$tmp/bin/myeditor"
contains "$(hs --help)" 'herdspace editor [COMMAND|default]' 'help lists editor'
contains "$(env -u HOPEN_EDITOR -u VISUAL EDITOR=vim "$ROOT/bin/herdspace" editor 2>&1)" 'The editor of herdspace: vim (from EDITOR).' 'editor shows $EDITOR'
contains "$(env -u HOPEN_EDITOR VISUAL=nano EDITOR=vim "$ROOT/bin/herdspace" editor 2>&1)" 'nano (from VISUAL)' 'editor prefers $VISUAL to $EDITOR'
contains "$(env -u HOPEN_EDITOR -u VISUAL -u EDITOR "$ROOT/bin/herdspace" editor 2>&1)" '(from default)' 'with nothing set, editor shows the default'
contains "$(hs editor myeditor)" 'The editor of herdspace: myeditor.' 'editor COMMAND saves the choice'
[ "$(cat "$HOME/.config/herdspace/editor-command" 2>/dev/null)" = myeditor ] && pass 'editor COMMAND writes the file' || fail 'editor COMMAND writes the file'
contains "$(env -u HOPEN_EDITOR VISUAL=nano EDITOR=vim "$ROOT/bin/herdspace" editor 2>&1)" 'myeditor (from herdspace editor)' 'the saved editor wins over VISUAL and EDITOR'
contains "$(HOPEN_EDITOR=nano "$ROOT/bin/herdspace" editor 2>&1)" 'nano (from HOPEN_EDITOR)' 'HOPEN_EDITOR wins over the saved editor'
contains "$(hs editor default)" 'again' 'editor default forgets the choice'
[ ! -e "$HOME/.config/herdspace/editor-command" ] && pass 'editor default removes the file' || fail 'editor default removes the file'
out="$(hs editor fancy-no-such-editor 2>&1)"; rc=$?
contains "$out" "'fancy-no-such-editor' is not a command on this machine" 'editor with an unknown command says so'
[ "$rc" -eq 2 ] && pass 'editor with an unknown command exits 2' || fail "editor with an unknown command exits 2: ${rc}"
[ ! -e "$HOME/.config/herdspace/editor-command" ] && pass 'editor with an unknown command saves nothing' || fail 'editor with an unknown command saves nothing'
# The Neovim modes of older releases work only while the herdspace Neovim is installed.
out="$(hs editor normal 2>&1)"; rc=$?
[ "$rc" -eq 2 ] && pass 'editor normal with no herdspace Neovim exits 2' || fail "editor normal with no herdspace Neovim exits 2: ${rc}"
mkdir -p "$HOME/.config/herdspace-nvim"
contains "$(hs editor normal)" 'The Neovim mode: normal' 'editor normal changes the mode of the herdspace Neovim'
[ "$(cat "$HOME/.config/herdspace/editor" 2>/dev/null)" = normal ] && pass 'editor normal saves the choice' || fail 'editor normal saves the choice'
rm -rf "$HOME/.config/herdspace-nvim" "$HOME/.config/herdspace/editor"

# prefix: show the key, check a new one with herdr, write it in the Herdr
# configuration and the manifest, save the choice, and reload each session.
# The stub herdr knows one running session, and refuses the key bogus+zz.
cat >"$tmp/bin/herdr" <<'STUB'
#!/usr/bin/env bash
echo "herdr $*" >>"$HOME/herdr.log"
case "$*" in
  "config check")
    if grep -q 'herdspace-no-theme' "$HERDR_CONFIG_PATH"; then printf 'config: issues found\nunknown theme name; valid themes: catppuccin, dracula, nord\n'; exit 1; fi
    if grep -q 'bogus' "$HERDR_CONFIG_PATH"; then printf 'config: issues found\ninvalid keybinding: keys.prefix\n'; exit 1; fi
    echo 'config: ok' ;;
  "session list --json") echo '{"sessions":[{"name":"work","running":true},{"name":"old","running":false}]}' ;;
  *) exit 0 ;;
esac
STUB
chmod 755 "$tmp/bin/herdr"
conf="$HOME/.config/herdr/config.toml"
mkdir -p "$(dirname "$conf")"
cp "$ROOT/config/herdr/config.toml" "$conf"
sha() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d ' ' -f 1; else shasum -a 256 "$1" | cut -d ' ' -f 1; fi; }
printf '%s\t%s\n' "$conf" "$(sha "$conf")" >"$HOME/.local/share/herdspace/manifest.tsv"
contains "$(hs --help)" 'herdspace prefix [KEY|default]' 'help lists prefix'
contains "$(hs prefix)" 'The prefix: Alt+Space' 'prefix shows alt+space by default'
contains "$(hs prefix alt+space)" 'Nothing to change' 'prefix with the same key changes nothing'
out="$(hs prefix Ctrl+A)"
contains "$out" 'The prefix: Ctrl+A. An update keeps it.' 'prefix ctrl+a changes the key'
contains "$out" 'Session work uses it now.' 'prefix reloads the running session'
lacks "$out" 'Session old' 'prefix leaves a stopped session'
grep -q 'herdr --session work server reload-config' "$HOME/herdr.log" && pass 'prefix runs reload-config' || fail 'prefix runs reload-config'
grep -qx 'prefix = "ctrl+a"' "$conf" && pass 'prefix writes the configuration' || fail 'prefix writes the configuration'
[ "$(grep -c '^prefix' "$conf")" -eq 1 ] && pass 'prefix keeps one prefix line' || fail 'prefix keeps one prefix line'
[ "$(cat "$HOME/.config/herdspace/prefix" 2>/dev/null)" = ctrl+a ] && pass 'prefix saves the choice' || fail 'prefix saves the choice'
sha="$(sha "$conf")"
grep -qF "${conf}	${sha}" "$HOME/.local/share/herdspace/manifest.tsv" && pass 'prefix records the new file in the manifest' || fail 'prefix records the new file in the manifest'
out="$(hs prefix bogus+zz 2>&1)"; rc=$?
contains "$out" "Herdr does not accept 'bogus+zz'" 'prefix with a key that Herdr refuses says so'
[ "$rc" -eq 2 ] && pass 'prefix with a refused key exits 2' || fail "prefix with a refused key exits 2: ${rc}"
grep -qx 'prefix = "ctrl+a"' "$conf" && pass 'a refused key changes nothing' || fail 'a refused key changes nothing'
out="$(hs prefix 'ctrl+"' 2>&1)"; rc=$?
[ "$rc" -eq 2 ] && pass 'prefix with a quote exits 2' || fail "prefix with a quote exits 2: ${rc}"
# A person changed the file: the prefix changes, and the manifest stays, so
# that the next update asks about the file.
echo '# my line' >>"$conf"
before="$(cat "$HOME/.local/share/herdspace/manifest.tsv")"
hs prefix ctrl+s >/dev/null
grep -qx 'prefix = "ctrl+s"' "$conf" && grep -qx '# my line' "$conf" && pass 'prefix keeps the lines of a person' || fail 'prefix keeps the lines of a person'
[ "$(cat "$HOME/.local/share/herdspace/manifest.tsv")" = "$before" ] && pass 'prefix leaves the manifest of a changed file' || fail 'prefix leaves the manifest of a changed file'
contains "$(hs prefix default)" 'The prefix: Alt+Space' 'prefix default goes back to alt+space'
[ ! -e "$HOME/.config/herdspace/prefix" ] && pass 'prefix default removes the saved choice' || fail 'prefix default removes the saved choice'
# With no Herdr configuration, as on a client, the choice is only saved.
rm -f "$conf"
contains "$(hs prefix ctrl+a)" 'no Herdr configuration yet' 'prefix with no configuration says so'
[ "$(cat "$HOME/.config/herdspace/prefix" 2>/dev/null)" = ctrl+a ] && pass 'prefix with no configuration saves the choice' || fail 'prefix with no configuration saves the choice'
rm -f "$tmp/bin/herdr" "$HOME/.config/herdspace/prefix"

# theme and color: the same saved choices, in the [theme] and [theme.custom]
# tables. The stub herdr names five themes, two of them light.
cat >"$tmp/bin/herdr" <<'STUB'
#!/usr/bin/env bash
echo "herdr $*" >>"$HOME/herdr.log"
case "$*" in
  "config check")
    if grep -q 'herdspace-no-theme' "$HERDR_CONFIG_PATH"; then printf 'config: issues found\nunknown theme name; valid themes: catppuccin, catppuccin-latte, dracula, nord, one-light\n'; exit 1; fi
    echo 'config: ok' ;;
  "session list --json") echo '{"sessions":[{"name":"work","running":true}]}' ;;
  *) exit 0 ;;
esac
STUB
chmod 755 "$tmp/bin/herdr"
cp "$ROOT/config/herdr/config.toml" "$conf"
printf '%s\t%s\n' "$conf" "$(sha "$conf")" >"$HOME/.local/share/herdspace/manifest.tsv"
grep -qx 'name = "dracula"' "$conf" && pass 'the repository theme is dracula, as THEME_DEFAULT' || fail 'the repository theme is dracula, as THEME_DEFAULT'
out="$(hs theme)"
contains "$out" 'The mode: dark. The theme of the dark mode: dracula. The theme of the light mode: catppuccin-latte.' 'theme shows the mode and the themes'
contains "$out" 'The themes: catppuccin catppuccin-latte dracula nord one-light' 'theme lists the themes of the installed Herdr'
contains "$(hs theme Nord)" 'The theme: nord, for the dark mode. An update keeps it.' 'theme nord changes the theme'
grep -qx 'name = "nord"' "$conf" && pass 'theme writes the [theme] table' || fail 'theme writes the [theme] table'
[ "$(cat "$HOME/.config/herdspace/theme" 2>/dev/null)" = nord ] && pass 'theme saves the choice' || fail 'theme saves the choice'
out="$(hs theme fancy 2>&1)"; rc=$?
contains "$out" "'fancy' is not a theme of Herdr" 'theme with a wrong name says so'
[ "$rc" -eq 2 ] && pass 'theme with a wrong name exits 2' || fail "theme with a wrong name exits 2: ${rc}"
hs theme random >/dev/null
new_theme="$(cat "$HOME/.config/herdspace/theme" 2>/dev/null || echo dracula)"
case "$new_theme$(cat "$HOME/.config/herdspace/theme-light" 2>/dev/null)" in nord) fail 'theme random picks another theme: nord' ;; *) pass 'theme random picks another theme' ;; esac
hs theme default >/dev/null
[ ! -e "$HOME/.config/herdspace/theme" ] && grep -qx 'name = "dracula"' "$conf" && pass 'theme default goes back to dracula' || fail 'theme default goes back to dracula'
hs mode default >/dev/null
cmp -s "$ROOT/config/herdr/config.toml" "$conf" && pass 'theme default gives back the file of the repository' || { fail 'theme default gives back the file of the repository'; diff "$ROOT/config/herdr/config.toml" "$conf"; }

# mode: auto lets Herdr follow the terminal of the client, with a theme for
# each mode. The dark row color goes to [theme.custom.dark].
table_line() { awk -v t="[$1]" '/^\[/{inside = ($0 == t); next} inside && $0 ~ "^"k" *=" {print}' k="$2" "$conf"; }
contains "$(hs mode)" 'The mode: dark.' 'mode shows the dark mode by default'
contains "$(hs mode auto)" 'The mode: auto, with dracula in the dark and catppuccin-latte in the light. An update keeps it.' 'mode auto changes the mode'
[ "$(cat "$HOME/.config/herdspace/mode" 2>/dev/null)" = auto ] && pass 'mode auto saves the choice' || fail 'mode auto saves the choice'
[ "$(table_line theme auto_switch)" = 'auto_switch = true' ] && pass 'mode auto turns on auto_switch, with no quotes' || fail "mode auto turns on auto_switch: [$(table_line theme auto_switch)]"
[ "$(table_line theme dark_name)" = 'dark_name = "dracula"' ] && [ "$(table_line theme light_name)" = 'light_name = "catppuccin-latte"' ] && pass 'mode auto names a theme for each mode' || fail 'mode auto names a theme for each mode'
[ -z "$(table_line theme.custom active_row_bg)" ] && [ -n "$(table_line theme.custom.dark active_row_bg)" ] && pass 'mode auto keeps the dark row color for the dark mode only' || fail 'mode auto keeps the dark row color for the dark mode only'
contains "$(hs theme one-light)" 'The theme: one-light, for the light mode.' 'theme with a light theme changes the light theme'
[ "$(table_line theme light_name)" = 'light_name = "one-light"' ] && [ "$(cat "$HOME/.config/herdspace/mode")" = auto ] && pass 'in auto, a light theme keeps the mode' || fail 'in auto, a light theme keeps the mode'
hs mode light >/dev/null
[ "$(table_line theme name)" = 'name = "one-light"' ] && [ "$(table_line theme auto_switch)" = 'auto_switch = false' ] && [ -z "$(table_line theme dark_name)" ] && pass 'mode light uses the light theme' || fail "mode light uses the light theme: $(table_line theme name)"
[ -z "$(table_line theme.custom active_row_bg)" ] && [ -z "$(table_line theme.custom.dark active_row_bg)" ] && pass 'mode light uses the row color of the theme' || fail 'mode light uses the row color of the theme'
hs theme nord >/dev/null
[ "$(table_line theme name)" = 'name = "nord"' ] && [ "$(cat "$HOME/.config/herdspace/mode" 2>/dev/null || echo dark)" = dark ] && pass 'in light, a dark theme changes the mode to dark' || fail 'in light, a dark theme changes the mode to dark'
contains "$(hs mode dark)" 'Nothing to change' 'mode dark in the dark mode changes nothing'
out="$(hs mode fancy 2>&1)"; rc=$?
contains "$out" "'fancy' is not a mode" 'mode with a wrong word says so'
[ "$rc" -eq 2 ] && pass 'mode with a wrong word exits 2' || fail "mode with a wrong word exits 2: ${rc}"
# An older herdspace saved a light theme in the file theme: the mode is light.
rm -f "$HOME/.config/herdspace/theme-light" "$HOME/.config/herdspace/mode"
echo catppuccin-latte >"$HOME/.config/herdspace/theme"
contains "$(hs mode)" 'The mode: light. The theme of the dark mode: dracula. The theme of the light mode: catppuccin-latte.' 'a light theme of an older herdspace means the light mode'
hs mode dark >/dev/null
[ "$(table_line theme name)" = 'name = "dracula"' ] && pass 'mode dark after an older light theme uses the dark theme' || fail "mode dark after an older light theme: $(table_line theme name)"
hs theme default >/dev/null
hs mode default >/dev/null
# The setup says which choices stay, in the order of older releases.
mkdir -p "$HOME/.config/herdspace" && echo ctrl+a >"$HOME/.config/herdspace/prefix" && echo nord >"$HOME/.config/herdspace/theme" && echo auto >"$HOME/.config/herdspace/mode" && echo '#ec4899' >"$HOME/.config/herdspace/accent"
list="$(bash -c 'source "$1/lib/herdspace/common.sh"; source "$1/lib/herdspace/herdrconf.sh"; source "$1/lib/herdspace/prefix.sh"; hc_saved_list' _ "$ROOT")"
[ "$list" = 'prefix Ctrl+A, mode auto, theme nord, accent #ec4899' ] && pass 'the list of saved choices keeps its order' || fail "the list of saved choices keeps its order: ${list}"
rm -f "$HOME/.config/herdspace/prefix" "$HOME/.config/herdspace/theme" "$HOME/.config/herdspace/mode" "$HOME/.config/herdspace/accent"
contains "$(hs color)" 'the color of the theme' 'color shows the color of the theme by default'
contains "$(hs color pink)" 'The accent color: pink (#ec4899). An update keeps it.' 'color pink changes the accent'
[ "$(awk '/^\[theme.custom\]/{t=1;next} /^\[/{t=0} t && /^accent/' "$conf")" = 'accent = "#ec4899"' ] && pass 'color writes the [theme.custom] table' || fail 'color writes the [theme.custom] table'
[ "$(grep -c '^accent' "$conf")" -eq 1 ] && pass 'color keeps one accent line' || fail 'color keeps one accent line'
contains "$(hs color '#AABBCC')" 'The accent color: #aabbcc.' 'color takes a #rrggbb value'
out="$(hs color fancy 2>&1)"; rc=$?
contains "$out" "'fancy' is not a color" 'color with a wrong name says so'
[ "$rc" -eq 2 ] && pass 'color with a wrong name exits 2' || fail "color with a wrong name exits 2: ${rc}"
hs color random >/dev/null
case "$(cat "$HOME/.config/herdspace/accent")" in '#'??????) pass 'color random picks a color of the list' ;; *) fail 'color random picks a color of the list' ;; esac
hs color default >/dev/null
[ ! -e "$HOME/.config/herdspace/accent" ] && ! grep -q '^accent' "$conf" && pass 'color default removes the accent' || fail 'color default removes the accent'
sha_now="$(sha "$conf")"
grep -qF "${conf}	${sha_now}" "$HOME/.local/share/herdspace/manifest.tsv" && pass 'theme and color keep the manifest up to date' || fail 'theme and color keep the manifest up to date'
cmp -s "$ROOT/config/herdr/config.toml" "$conf" && pass 'the defaults give back the file of the repository' || { fail 'the defaults give back the file of the repository'; diff "$ROOT/config/herdr/config.toml" "$conf"; ls "$HOME/.config/herdspace"; }
rm -f "$tmp/bin/herdr"

echo "RESULT failures=${failures}"
exit $((failures > 0))
