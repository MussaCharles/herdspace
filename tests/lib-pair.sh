#!/usr/bin/env bash
# lib-pair.sh starts two throwaway containers: a server and a Linux client with
# a virtual display. Scripts in tests/ source it. It needs Docker.
#
# Set OPEN_CMD to the command that the Ghostty window runs on the client, and
# GHOSTTY_EXTRA to more options for Ghostty (for example, a background color).
cd "$(dirname "$0")/.." || exit 1
# shellcheck source=tests/lib-docker.sh
source tests/lib-docker.sh
mkdir -p tests/.work/shots
net="hb-test-net-$$"
srv="hb-test-srv-$$"
cli="hb-test-cli-$$"
# shellcheck disable=SC2329 # The trap calls this function.
cleanup() {
  docker rm -f "$srv" "$cli" >/dev/null 2>&1
  docker network rm "$net" >/dev/null 2>&1
  remove_images hb-test-srv hb-test-cli
}
trap cleanup EXIT
status=0
pass() { echo "PASS $1"; }
# shellcheck disable=SC2034 # The scripts that source this file read status.
fail() { echo "FAIL $1"; status=1; }

docker network create "$net" >/dev/null || exit 1
# shellcheck disable=SC2046 # build_flags prints one option or nothing.
docker build -q $(build_flags) --build-arg BASE=ubuntu:24.04 -f tests/Dockerfile.linux -t hb-test-srv . >/dev/null || exit 1
# shellcheck disable=SC2046
docker build -q $(build_flags) --build-arg "BASE=${CLIENT_BASE:-ubuntu:26.04}" -f tests/Dockerfile.client -t hb-test-cli . >/dev/null || exit 1
apt_cache_args ubuntu:24.04
docker run -d --name "$srv" --hostname my-server --network "$net" --network-alias my-server --user root ${APT_CACHE[@]+"${APT_CACHE[@]}"} hb-test-srv sleep 7200 >/dev/null || exit 1
apt_cache_args "${CLIENT_BASE:-ubuntu:26.04}"
docker run -d --name "$cli" --network "$net" ${APT_CACHE[@]+"${APT_CACHE[@]}"} hb-test-cli sleep 7200 >/dev/null || exit 1

# docker exec can start with no file mask, so set the usual one. Each command
# also gets a time limit, STEP_LIMIT seconds (15 minutes by default), so that a
# stuck command fails the test and does not block it.
in_mask=(timeout "${STEP_LIMIT:-900}" sh -c 'umask 022; exec "$@"' sh)
srv_root() { docker exec "$srv" "${in_mask[@]}" "$@"; }
srv_user() { docker exec -u tester -e LANG=C.UTF-8 -e PATH=/home/tester/.local/bin:/usr/local/bin:/usr/bin:/bin -w /home/tester/repo "$srv" "${in_mask[@]}" "$@"; }
cli_user() { docker exec -e LANG=C.UTF-8 -e DISPLAY=:9 -e LIBGL_ALWAYS_SOFTWARE=1 -e PATH=/home/tester/.local/bin:/usr/local/bin:/usr/bin:/bin -w /home/tester/repo "$cli" "${in_mask[@]}" "$@"; }


# pair_setup bootstraps both machines and connects them with an SSH key.
pair_setup() {
  srv_root bash -c 'set -e; /home/tester/repo/tests/apt-retry.sh update; DEBIAN_FRONTEND=noninteractive /home/tester/repo/tests/apt-retry.sh install -y --no-install-recommends openssh-server; mkdir -p /run/sshd; chmod 755 /run/sshd; /usr/sbin/sshd'
  flags="--skip-login-service"
  srv_user bash -c "./bootstrap.sh server ${flags}" >tests/.work/client-server.log 2>&1 || fail 'server bootstrap'
  srv_user bash tests/demo-projects.sh
  srv_user bash -c 'python3 tests/pty_run.py 14 "exit\r" zsh -i' >/dev/null 2>&1

  cli_user bash -c 'mkdir -p ~/.ssh && ssh-keygen -q -t ed25519 -N "" -f ~/.ssh/id_ed25519 && printf "Host my-server\n  StrictHostKeyChecking no\n  UserKnownHostsFile /dev/null\n  LogLevel ERROR\n" >~/.ssh/config'
  key="$(cli_user cat /home/tester/.ssh/id_ed25519.pub)"
  srv_user bash -c "mkdir -p ~/.ssh && echo '${key}' >>~/.ssh/authorized_keys && chmod 700 ~/.ssh && chmod 600 ~/.ssh/authorized_keys"
  if cli_user ./bootstrap.sh client >tests/.work/client.log 2>&1; then pass 'client bootstrap'; else fail 'client bootstrap'; tail -n 8 tests/.work/client.log; fi
}

# start_ghostty starts one Ghostty window that runs OPEN_CMD, and sets win to its
# window id. It returns 1 when no window shows, or when it closes during the wait.
# The shell around Ghostty writes its exit code to /tmp/ghostty.exit (139 is a
# crash, SIGSEGV), because Ghostty writes no line to its own log when it crashes.
start_ghostty() {
  cli_user rm -f /tmp/ghostty.exit
  cli_user bash -c "nohup bash -c 'dbus-run-session -- ghostty ${GHOSTTY_EXTRA:-} --window-width=${WINDOW_COLS:-150} --window-height=${WINDOW_ROWS:-42} --command=${OPEN_CMD:-/home/tester/repo/tests/open-demo.sh} >/tmp/ghostty.log 2>&1; echo \$? >/tmp/ghostty.exit' >/dev/null 2>&1 &"
  win=""
  for _ in $(seq 1 30); do
    win="$(cli_user xdotool search --onlyvisible --class ghostty 2>/dev/null | tail -n 1)"
    [ -n "$win" ] && break
    sleep 2
  done
  sleep 12
  [ -n "$win" ] && cli_user xdotool getwindowname "$win" >/dev/null 2>&1
}

# ghostty_alive is true while the Ghostty process runs and its window shows.
ghostty_alive() {
  ! cli_user test -s /tmp/ghostty.exit && cli_user xdotool getwindowname "$win" >/dev/null 2>&1
}

# restart_ghostty stops what is left of Ghostty, and starts it again.
restart_ghostty() {
  cli_user pkill -x ghostty >/dev/null 2>&1 || true
  sleep 2
  start_ghostty || return 1
  cli_user timeout 20 xdotool windowactivate --sync "$win" >/dev/null 2>&1
}

# open_ghostty starts the display and a Ghostty window that runs OPEN_CMD.
open_ghostty() {
  cli_user bash -c "Xvfb :9 -screen 0 ${SCREEN_SIZE:-1400x940}x24 +extension GLX >/tmp/x 2>&1 &"
  sleep 2
  # Openbox, like GNOME and KDE, opens its window menu with Alt+Space, the
  # Herdr prefix of herdspace. The docs tell Linux users to turn off that key,
  # and the test does the same.
  # shellcheck disable=SC2016 # The command runs in the client container.
  cli_user bash -c 'mkdir -p ~/.config/openbox && sed "/<keybind key=\"A-space\">/,/<\/keybind>/d" /etc/xdg/openbox/rc.xml >~/.config/openbox/rc.xml && openbox >/dev/null 2>&1 &'
  sleep 1
  local attempt
  # Ghostty can show no window, or close it during the wait, with no error in
  # the log. Then start Ghostty one more time.
  for attempt in 1 2; do
    start_ghostty && break
    if [ "$attempt" -eq 2 ]; then
      if [ -z "$win" ]; then fail 'ghostty window'; else fail 'ghostty window closed'; fi
      cli_user tail -n 20 /tmp/ghostty.log
      # Stop here. The key and screenshot steps wait forever without a window.
      echo "RESULT exit=1"
      exit 1
    fi
    echo "  Ghostty showed no window, or the window closed. Starting Ghostty again."
    cli_user tail -n 5 /tmp/ghostty.log
    cli_user pkill -x ghostty >/dev/null 2>&1 || true
    sleep 2
  done
  cli_user timeout 20 xdotool windowactivate --sync "$win" >/dev/null 2>&1
}

key() { cli_user xdotool key --clearmodifiers "$@"; sleep "${WAIT:-2}"; }
type_text() { cli_user xdotool type --delay "${TYPE_DELAY:-40}" "$1"; sleep 0.5; cli_user xdotool key Return; sleep "${WAIT:-2}"; }
# start_herdr [COMMAND] types COMMAND (default: herdr) in the Ghostty window, which
# starts the Herdr client, and checks that Ghostty is still there after the first
# frame. About one run in three of the media scripts lost its window right
# there: Ghostty 1.3 crashed with SIGSEGV (exit code 139) in its own code, and the
# Herdr client then logged "failed to present client frame: I/O error". It
# happens when the CPU is busy, and it does not depend on the script. The
# Herdr server keeps its session, so the fix is to start Ghostty again, and to
# type COMMAND again, up to 4 times. Set WAIT before the call, as for type_text.
start_herdr() {
  local cmd="${1:-herdr}" attempt
  for attempt in 1 2 3 4; do
    type_text "$cmd"
    ghostty_alive && return 0
    echo "  Ghostty exited right after the first frame of Herdr (exit code $(cli_user cat /tmp/ghostty.exit 2>/dev/null); 139 is a crash). Starting it again, try ${attempt} of 4."
    restart_ghostty || echo "  Ghostty did not start again."
  done
  fail 'ghostty keeps exiting after the first frame of Herdr'
  cli_user grep -v 'SGR attribute' /tmp/ghostty.log | tail -n 8
  echo "RESULT exit=1"
  exit 1
}

# shot NAME saves the Ghostty window as tests/.work/shots/NAME.png. If Ghostty
# replaced its window, it finds the new one first. It fails if no picture is made.
shot() {
  if ! cli_user xdotool getwindowname "$win" >/dev/null 2>&1; then
    win="$(cli_user xdotool search --onlyvisible --class ghostty 2>/dev/null | tail -n 1)"
    [ -n "$win" ] || win="$(cli_user xdotool search --class ghostty 2>/dev/null | tail -n 1)"
  fi
  # With no window id, import waits for a mouse click. Every later key and
  # shot would also wait its fixed time and fail, so a lost window cost a whole
  # run (6 minutes for tests/shot-viewer.sh). Stop at once, as open_ghostty does.
  if [ -z "$win" ]; then
    fail "screenshot $1: no Ghostty window"
    cli_user grep -v 'SGR attribute' /tmp/ghostty.log | tail -n 8
    echo "  The window of Ghostty was lost. This happens now and then: run the script again."
    echo "RESULT exit=1"
    exit 1
  fi
  if ! cli_user import -window "$win" "/tmp/$1.png" ||
    ! docker cp "$cli:/tmp/$1.png" "tests/.work/shots/$1.png" >/dev/null; then
    fail "screenshot $1"
  fi
}
