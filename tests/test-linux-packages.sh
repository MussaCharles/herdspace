#!/usr/bin/env bash
# test-linux-packages.sh checks which packages the Linux server setup asks apt
# for, with stub commands. A tool that already works from another source than
# apt (NodeSource, nvm, a GitHub .deb, cargo) gets no package, an installed or
# held package stays in the list, and a missing tool gets its package.
# It needs bash, and no network and no apt.
# Usage: tests/test-linux-packages.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0
pass() { echo "PASS $1"; }
fail() { echo "FAIL $1"; failures=$((failures + 1)); }
contains() { case " $1 " in *" $2 "*) pass "$3" ;; *) fail "$3: wanted [$2] in [$1]" ;; esac; }
lacks() { case " $1 " in *" $2 "*) fail "$3: found [$2] in [$1]" ;; *) pass "$3" ;; esac; }

LIST="ca-certificates curl git zsh python3 ripgrep fd-find bat build-essential nodejs npm imagemagick"

# packages INSTALLED HELD COMMANDS...: the list that apt gets. dpkg-query
# reports each package in INSTALLED as installed and in HELD as held. Only the
# stub COMMANDS are on PATH.
packages() {
  local dir="$tmp/case$RANDOM" installed="$1" held="$2" cmd
  shift 2
  mkdir -p "$dir"
  cat >"$dir/dpkg-query" <<STUB
#!/bin/sh
for name in $installed; do [ "\$name" = "\$4" ] && { printf 'install ok installed'; exit 0; }; done
for name in $held; do [ "\$name" = "\$4" ] && { printf 'hold ok installed'; exit 0; }; done
exit 1
STUB
  for cmd in "$@"; do printf '#!/bin/sh\nexit 0\n' >"$dir/$cmd"; done
  chmod 755 "$dir"/*
  ln -s "$(command -v grep)" "$dir/grep"
  PATH="$dir" "$BASH" -c '
    source "$1/bootstrap/lib/common.sh"
    source "$1/bootstrap/lib/linux-tools.sh"
    skip_other_sources $2 2>/dev/null | { out=""; while read -r p; do out="$out $p"; done; echo "${out# }"; }' _ "$ROOT" "$LIST" 2>/dev/null
}

out="$(packages '' '')"
[ "$out" = "$LIST" ] && pass "no tools: apt gets every package" || fail "no tools: apt gets every package: [$out]"

out="$(packages 'nodejs' '' node npm)"
contains "$out" nodejs "NodeSource: the installed nodejs package stays in the list"
lacks "$out" npm "NodeSource: apt gets no npm package, because npm works"

out="$(packages '' '' node npm)"
lacks "$out" nodejs "nvm: apt gets no nodejs package"
lacks "$out" npm "nvm: apt gets no npm package"

out="$(packages '' '' node)"
contains "$out" npm "node with no npm: apt gets the npm package"

out="$(packages '' '' bat rg fd)"
lacks "$out" bat "bat from a GitHub .deb: apt gets no bat package"
lacks "$out" ripgrep "rg from cargo: apt gets no ripgrep package"
lacks "$out" fd-find "fd from a GitHub .deb: apt gets no fd-find package"

out="$(packages '' '' fdfind batcat)"
lacks "$out" fd-find "fdfind works: apt gets no fd-find package"
lacks "$out" bat "batcat works: apt gets no bat package"

out="$(packages '' '' cc)"
contains "$out" build-essential "cc with no make: apt gets build-essential"
out="$(packages '' '' gcc make)"
lacks "$out" build-essential "gcc and make: apt gets no build-essential"

out="$(packages '' '' git curl zsh python3)"
for p in git curl zsh python3; do lacks "$out" "$p" "$p works: apt gets no $p package"; done
contains "$out" ca-certificates "ca-certificates has no command, so it stays in the list"

out="$(packages 'git' 'zsh' git zsh)"
contains "$out" git "an installed package stays in the list"
contains "$out" zsh "a held package stays in the list"

# apt_ready sees a held package as installed.
mkdir -p "$tmp/held"
printf '#!/bin/sh\nprintf "hold ok installed"\n' >"$tmp/held/dpkg-query"
chmod 755 "$tmp/held/dpkg-query"
ln -s "$(command -v grep)" "$tmp/held/grep"
held="$(PATH="$tmp/held" "$BASH" -c 'source "$1/bootstrap/lib/common.sh"; source "$1/bootstrap/lib/linux-tools.sh"; apt_ready zsh && echo yes || echo no' _ "$ROOT" 2>/dev/null)"
[ "$held" = yes ] && pass "apt_ready sees a held package as installed" || fail "apt_ready sees a held package as installed: [$held]"

out="$(packages '' '' convert)"
lacks "$out" imagemagick "convert of ImageMagick 6 works: apt gets no imagemagick package"
out="$(packages '' '')"
contains "$out" imagemagick "no ImageMagick: apt gets the imagemagick package"

# apt_install runs apt-get with NEEDRESTART_SUSPEND=1, so that needrestart of
# Ubuntu shows no screen (a pending kernel, the services to restart) for the
# apt commands of herdspace. The settings of the system stay.
dir="$tmp/needrestart"
mkdir -p "$dir"
printf '#!/bin/sh\nexit 1\n' >"$dir/dpkg-query"
printf '#!/bin/sh\necho "apt-get $1 NEEDRESTART_SUSPEND=${NEEDRESTART_SUSPEND:-unset} DEBIAN_FRONTEND=${DEBIAN_FRONTEND:-unset}" >>"$APT_LOG"\n' >"$dir/apt-get"
chmod 755 "$dir"/*
APT_LOG="$tmp/apt.log" PATH="$dir:$PATH" "$BASH" -c '
  source "$1/bootstrap/lib/common.sh"
  source "$1/bootstrap/lib/linux-tools.sh"
  run_root() { "$@"; }
  apt_install some-package' _ "$ROOT" >/dev/null 2>&1
apt_log="$(tr '\n' ' ' <"$tmp/apt.log" 2>/dev/null)"
grep -qxF 'apt-get update NEEDRESTART_SUSPEND=1 DEBIAN_FRONTEND=noninteractive' "$tmp/apt.log" && pass 'apt-get update runs with needrestart suspended' || fail "apt-get update runs with needrestart suspended: [$apt_log]"
grep -qxF 'apt-get install NEEDRESTART_SUSPEND=1 DEBIAN_FRONTEND=noninteractive' "$tmp/apt.log" && pass 'apt-get install runs with needrestart suspended' || fail "apt-get install runs with needrestart suspended: [$apt_log]"

# A package that fails to download (a mirror in the middle of a sync answers 404): the
# setup reads the package lists again and tries once more. A second failure ends the step.
dir="$tmp/mirror-sync"
mkdir -p "$dir"
printf '#!/bin/sh\nexit 1\n' >"$dir/dpkg-query"
cat >"$dir/apt-get" <<'STUB'
#!/bin/sh
echo "apt-get $1" >>"$APT_LOG"
if [ "$1" = install ]; then
  n="$(grep -c '^apt-get install' "$APT_LOG")"
  if [ "$n" -le "$APT_FAILS" ]; then
    echo "E: Failed to fetch http://security.ubuntu.com/ubuntu/pool/main/libh/libheif/libheif1_1.deb  404  Not Found"
    echo "E: Unable to fetch some archives, maybe run apt-get update or try with --fix-missing?"
    exit 100
  fi
fi
exit 0
STUB
chmod 755 "$dir"/*
for fails in 1 5; do
  : >"$tmp/apt2.log"
  out="$(APT_LOG="$tmp/apt2.log" APT_FAILS="$fails" HS_APT_RETRY_WAIT=0 PATH="$dir:$PATH" "$BASH" -c '
    set -o pipefail
    source "$1/bootstrap/lib/common.sh"
    source "$1/bootstrap/lib/linux-tools.sh"
    run_root() { "$@"; }
    apt_install some-package' _ "$ROOT" 2>&1; echo "exit=$?")"
  apt2="$(tr '\n' ' ' <"$tmp/apt2.log")"
  if [ "$fails" = 1 ]; then
    [ "$apt2" = 'apt-get update apt-get install apt-get update apt-get install ' ] && pass 'a failed download reads the package lists again and tries once more' || fail "a failed download reads the package lists again and tries once more: [$apt2]"
    case "$out" in *'trying once more'*) pass 'the setup says that it tries again' ;; *) fail "the setup says that it tries again: [$out]" ;; esac
    case "$out" in *exit=0) pass 'the second try passes' ;; *) fail "the second try passes: [$out]" ;; esac
  else
    [ "$apt2" = 'apt-get update apt-get install apt-get update apt-get install ' ] && pass 'a download that fails again is tried only once more' || fail "a download that fails again is tried only once more: [$apt2]"
    case "$out" in *'exit=1') pass 'a second failure ends the step with the errors shown' ;; *) fail "a second failure ends the step with the errors shown: [$out]" ;; esac
    case "$out" in *'Failed to fetch'*) pass 'the error of apt-get shows' ;; *) fail "the error of apt-get shows: [$out]" ;; esac
  fi
done

echo "RESULT failures=${failures}"
[ "$failures" -eq 0 ]
