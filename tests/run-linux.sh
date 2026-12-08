#!/usr/bin/env bash
# run-linux.sh runs a full server bootstrap in throwaway containers.
# Usage: tests/run-linux.sh [image ...]   Default: ubuntu:24.04 debian:12
# Set FULL=1 to install the Neovim language tools too.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
# shellcheck source=tests/lib-docker.sh
source tests/lib-docker.sh
mkdir -p tests/.work
[ "$#" -gt 0 ] || set -- ubuntu:24.04 debian:12
flags="--skip-login-service"
[ "${FULL:-0}" = "1" ] || flags="${flags} --skip-nvim-tools"
status=0
for base in "$@"; do
  tag="hb-test-$(printf '%s' "$base" | tr -c 'a-z0-9' '-')"
  log="tests/.work/${tag}.log"
  # A STEP line names each phase, so that a job that hangs shows where.
  echo "STEP $(date -u +%H:%M:%S) build ${base}"
  # shellcheck disable=SC2046 # build_flags prints one option or nothing.
  docker build -q $(build_flags) --build-arg "BASE=${base}" -f tests/Dockerfile.linux -t "$tag" . >"$log" 2>&1 || { echo "FAIL build ${base}"; tail -n 20 "$log"; status=1; continue; }
  apt_cache_args "$base"
  echo "STEP $(date -u +%H:%M:%S) run ${base}"
  docker run --rm --name "${tag}-$$" ${APT_CACHE[@]+"${APT_CACHE[@]}"} "$tag" bash -c "
    set -eo pipefail
    # A package source with no signature makes apt-get update fail, as a local
    # driver repository can on a real server. The setup must warn and go on.
    for arch in amd64 arm64; do sudo mkdir -p /var/unsigned-repo/dists/stable/main/binary-\$arch; sudo touch /var/unsigned-repo/dists/stable/main/binary-\$arch/Packages; done
    printf 'Suite: stable\\nCodename: stable\\nComponents: main\\nArchitectures: amd64 arm64\\n' | sudo tee /var/unsigned-repo/dists/stable/Release >/dev/null
    echo 'deb file:/var/unsigned-repo stable main' | sudo tee /etc/apt/sources.list.d/unsigned.list >/dev/null
    # An export in ~/.bashrc. With no terminal, the setup names it and changes nothing.
    echo 'export HS_TEST_TOKEN=test-value' >>\$HOME/.bashrc
    # The machine before the setup, to compare after the uninstall.
    dpkg -l | awk '/^ii/ {print \$2}' | sort >/tmp/pkgs-before
    getent passwd tester | cut -d: -f7 >/tmp/shell-before
    # A setup that a kill -9 stops in the middle, for example in apt-get. The
    # next run must clean up after it and finish.
    echo \"STEP \$(date -u +%H:%M:%S) stopped setup\"
    # setsid gives the setup its own process group. The kill stops the whole
    # group, also a Neovim that the setup started in the background, and the
    # test waits until no process of the group is left.
    setsid ./bootstrap.sh server ${flags} >/tmp/stopped.log 2>&1 </dev/null &
    pg=\$!
    sleep 25
    kill -KILL -- -\$pg 2>/dev/null || true
    wait \$pg 2>/dev/null || true
    # The living processes of the group that belong to the test account. A
    # zombie, a dead process that its parent did not reap yet, does not count.
    # An apt-get of root (through sudo) can keep running on purpose: the kill
    # cannot reach it, and the next run must wait for it.
    group_left() { ps -A -o pid=,pgid=,stat=,user=,args= | awk -v g=\"\$1\" -v u=\"\$(id -un)\" '\$2 == g && \$3 !~ /^Z/ && \$4 == u'; }
    for _ in \$(seq 1 50); do [ -z \"\$(group_left \$pg)\" ] && break; sleep 0.2; done
    if [ -n \"\$(group_left \$pg)\" ]; then echo 'FAIL processes of the stopped setup are still alive'; group_left \$pg; exit 1; fi
    test -f \$HOME/.local/share/herdspace/run-in-progress || { tail -n 20 /tmp/stopped.log; exit 1; }
    echo RESULT stopped-setup-marked
    start=\$(date +%s)
    ./bootstrap.sh server ${flags} 2>&1 | tee /tmp/setup.log
    grep -q 'stopped before its end. This run cleans up' /tmp/setup.log
    test ! -f \$HOME/.local/share/herdspace/run-in-progress
    echo RESULT stopped-setup-finished
    grep -q 'export variables that zsh does not have: HS_TEST_TOKEN' /tmp/setup.log
    grep -q '^export HS_TEST_TOKEN=test-value' \$HOME/.bashrc
    ! grep -q 'test-value' /tmp/setup.log
    echo RESULT bash-export-named
    # herdspace update reads the role and the options of the last setup.
    grep -qx 'role=server' \$HOME/.local/share/herdspace/last-setup || { cat \$HOME/.local/share/herdspace/last-setup; exit 1; }
    grep -qx 'arg=--skip-login-service' \$HOME/.local/share/herdspace/last-setup
    \$HOME/.local/bin/herdspace help | grep -q 'herdspace update'
    echo RESULT setup-saved
    # The stopped run can do the apt-get update, so either log can have the warning.
    grep -q 'apt-get update failed' /tmp/setup.log /tmp/stopped.log
    echo RESULT unsigned-source-warned
    echo \"RESULT bench setup=\$((\$(date +%s) - start))s\"
    tests/verify-server.sh linux
    tests/bench-hopen.sh
    tests/test-install.sh
    echo '== idempotent'
    tests/test-idempotent.sh bootstrap.sh \$HOME/.config/herdr/config.toml server ${flags}
    backups=\$(find \$HOME -name '*.bak-*' -not -path '*/.cache/*' -not -path '*/.oh-my-zsh/*' -not -path '*/.local/*' | wc -l)
    echo \"RESULT backups=\$backups\"
    [ \"\$backups\" -eq 0 ]
    getent passwd tester | grep -q zsh
    echo RESULT login-shell-zsh
    # A system with a glibc older than 2.39 gets the pinned tree-sitter in
    # ~/.local/bin. A newer one gets none, because Mason's file runs there.
    glibc=\$(getconf GNU_LIBC_VERSION | awk '{print \$2}')
    if [ \"\$(printf '%s\\n2.39\\n' \"\$glibc\" | sort -V | head -n 1)\" = 2.39 ]; then
      test ! -e \$HOME/.local/bin/tree-sitter
      echo \"RESULT tree-sitter-not-needed glibc=\$glibc\"
    else
      \$HOME/.local/bin/tree-sitter --version | grep -Eq '^tree-sitter 0\\.(2[6-9]|[3-9][0-9])'
      echo \"RESULT tree-sitter-installed glibc=\$glibc \$(\$HOME/.local/bin/tree-sitter --version)\"
    fi
    echo \"RESULT parsers=\$(ls \$HOME/.local/share/herdspace-nvim/site/parser 2>/dev/null | wc -l)\"
    # 27 parsers on Ubuntu 24.04. The limit catches a system with none or a few.
    if [ \"${FULL:-0}\" = 1 ]; then [ \"\$(ls \$HOME/.local/share/herdspace-nvim/site/parser | wc -l)\" -ge 20 ]; fi
    echo \"RESULT mason=\$(ls \$HOME/.local/share/herdspace-nvim/mason/packages 2>/dev/null | tr '\\n' ' ')\"
    if [ \"${FULL:-0}\" = 1 ]; then ls \$HOME/.local/share/herdspace-nvim/mason/packages | grep -q pyright; fi
    echo '== update with a live session'
    tests/test-live-update.sh ${flags}
    echo '== both on one machine'
    ./bootstrap.sh both --no-ghostty ${flags}
    grep -q 'BOOTSTRAP_ROLE=both' \$HOME/.config/herdspace/env.zsh
    ./bootstrap.sh both --check --no-ghostty ${flags} >/tmp/both-check.log 2>&1 || { cat /tmp/both-check.log; exit 1; }
    echo RESULT both-check-clean
    echo '== uninstall'
    \$HOME/.local/bin/herdspace uninstall --check >/tmp/un-check.log 2>&1 || { cat /tmp/un-check.log; exit 1; }
    test -x \$HOME/.local/bin/hopen
    test -d \$HOME/.local/share/herdspace
    grep -q 'restore   the login shell' /tmp/un-check.log || { cat /tmp/un-check.log; exit 1; }
    grep -q 'The setup installed these packages' /tmp/un-check.log || { cat /tmp/un-check.log; exit 1; }
    \$HOME/.local/bin/herdspace uninstall --yes --remove-packages >/tmp/un.log 2>&1 || { cat /tmp/un.log; exit 1; }
    # The machine is as before the setup: the login shell and the packages.
    getent passwd tester | cut -d: -f7 | cmp -s - /tmp/shell-before || { cat /tmp/un.log; getent passwd tester; exit 1; }
    echo RESULT uninstall-login-shell-back
    dpkg -l | awk '/^ii/ {print \$2}' | sort | diff /tmp/pkgs-before - || { cat /tmp/un.log; exit 1; }
    echo RESULT uninstall-packages-back
    test ! -e \$HOME/.local/bin/hopen
    test ! -e \$HOME/.local/bin/herdspace
    test ! -e \$HOME/.local/share/herdspace
    test ! -e \$HOME/.config/herdspace/zshrc.zsh
    ! grep -qs '>>> herdspace' \$HOME/.zshrc \$HOME/.zprofile
    grep -q HS_TEST_TOKEN \$HOME/.bashrc
    test -x \$HOME/.local/bin/herdr
    test ! -e \$HOME/.local/bin/tree-sitter
    echo RESULT uninstall-clean
  " >>"$log" 2>&1
  rc=$?
  log_summary "$log"
  echo "${base}: exit ${rc}"
  [ "$rc" -eq 0 ] || status=1
  remove_images "$tag"
done
exit "$status"
