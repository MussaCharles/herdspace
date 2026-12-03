#!/usr/bin/env bash
# lib-docker.sh holds the Docker options that the Linux tests share. Scripts in
# tests/ source it.
#
# By default, the tests keep their images, and they share the apt downloads of
# one base image between runs, in two Docker volumes. Each test still starts
# from a new container and runs the full setup. Only the downloads are reused.
# NO_CACHE=1 builds each image from the start, removes it after the run, and
# downloads every package again.

# A git worktree has a .git file that points to a path on the host, so git
# does not work in a container that copies the repository. Then this file
# makes a normal clone at the same commit in a temporary folder, copies the
# changed and the new files of the worktree into it, removes the deleted ones,
# and runs the script again from there. A normal clone, as in CI, skips this.
# The scripts that source this file run from the root of the repository.
if [ -f .git ] && [ -z "${HS_STAGED:-}" ]; then
  hs_stage="$(mktemp -d)/repo"
  git clone -q "$PWD" "$hs_stage" && git -C "$hs_stage" checkout -q "$(git rev-parse HEAD)" || {
    echo "FAIL could not clone the worktree to ${hs_stage}"
    exit 1
  }
  git ls-files -z -m -o --exclude-standard | tar --null -T - -cf - | tar -xf - -C "$hs_stage"
  git ls-files -z -d | (cd "$hs_stage" && xargs -0 rm -f)
  echo "  A git worktree: the test runs from a clone in ${hs_stage}. Its logs are in ${hs_stage}/tests/.work."
  cd "$hs_stage" || exit 1
  HS_STAGED=1 exec "$hs_stage/tests/$(basename "$0")" "$@"
fi

# build_flags prints the extra options for docker build. APT_MIRROR_UBUNTU and
# APT_MIRROR_DEBIAN name a mirror that apt tries before the default one. If
# the mirror fails, apt uses the default mirror. tests/apt-mirror.sh does it.
build_flags() {
  [ "${NO_CACHE:-0}" = "1" ] && printf '%s\n' --no-cache
  [ -n "${APT_MIRROR_UBUNTU:-}" ] && printf '%s\n' --build-arg "APT_MIRROR_UBUNTU=${APT_MIRROR_UBUNTU}"
  [ -n "${APT_MIRROR_DEBIAN:-}" ] && printf '%s\n' --build-arg "APT_MIRROR_DEBIAN=${APT_MIRROR_DEBIAN}"
  return 0
}

# apt_cache_args BASE sets APT_CACHE to the docker run options that share the
# apt downloads of BASE, for example ubuntu:24.04.
apt_cache_args() {
  local name
  APT_CACHE=()
  [ "${NO_CACHE:-0}" = "1" ] && return 0
  name="herdspace-test-apt-$(printf '%s' "$1" | tr -c 'a-z0-9' '-')"
  # shellcheck disable=SC2034 # The scripts that source this file read APT_CACHE.
  APT_CACHE=(-v "${name}-archives:/var/cache/apt/archives" -v "${name}-lists:/var/lib/apt/lists")
}

# remove_images removes the test images, but only with NO_CACHE=1.
remove_images() {
  [ "${NO_CACHE:-0}" = "1" ] || return 0
  docker rmi -f "$@" >/dev/null 2>&1 || true
}

# log_summary LOG prints what a person needs from the log of a sandbox run:
# each RESULT line, each FAIL line in full (at most 1000 characters), and the
# next lines of the message of a failure, up to the next PASS, FAIL, RESULT, or
# "==" line, at most 20. A failure with a message of more than one line, for
# example the output of a setup, then shows its cause in a CI log.
log_summary() {
  awk '
    /^(PASS|FAIL|RESULT)/ || /^== / { more = 0 }
    more > 0 && more <= 20 { print substr($0, 1, 1000); more++; next }
    /^FAIL/ { print substr($0, 1, 1000); more = 1; next }
    /^RESULT/ || /^  (screen|before|ls):/ { print substr($0, 1, 200) }
  ' "$1"
}
