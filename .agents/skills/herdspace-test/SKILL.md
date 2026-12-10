---
name: herdspace-test
description: Run the herdspace tests on the sandboxes that this machine supports, and check a published release in a fresh sandbox. Use it for a pull request, a release, a new or changed test, or a trial of the features.
---

# Run the tests

The tests run in sandboxes. Linux tests use Docker containers. macOS tests use a Tart VM, or a temporary home folder with stub commands. A machine can support some of them and not others. Find out first, run the tests for each sandbox that exists, and report each one that you skipped. The [testing guide](../../../docs/testing.md) explains each test.

## Only in a sandbox

A test must never change the real home folder of the person or talk to their Herdr server. Three mistakes did that before. A loop over each `tests/test-*.sh` file ran the setup in the real home folder, and reloaded the configuration of the running Herdr sessions. A part of `tests/verify-server.sh`, cut out and run by hand, made a workspace in a session of the person, and wrote a file in their cache. A manual `HOME=<sandbox> herdr server stop` in a Herdr pane stopped the server of the person and closed all of its panes: the pane had `HERDR_SOCKET_PATH`, and Herdr uses it before `HOME` and the XDG folders.

- Start a test that runs the setup, Herdr, or `hopen` only through its `tests/run-*.sh` script. That script gives it a container, or a temporary home folder and its own Herdr server.
- `tests/test-upgrade.sh`, `tests/test-upgrade-client.sh`, `tests/test-rollback.sh`, `tests/test-live-update.sh`, and `tests/test-idempotent.sh` run in a container only. Do not run every `tests/test-*.sh` file in a loop.
- `tests/verify-server.sh` runs only inside the sandbox of `tests/run-linux.sh` or `tests/run-macos.sh`. Do not run a part of it by hand.
- A new test that runs the setup in the home folder must source `tests/sandbox-guard.sh`. It stops the test on the real home folder, outside a container.
- To try a change by hand, use a container, or set `HOME` to a temporary folder and start a Herdr server with its own session. Do not use the Herdr server of the person.
- Send every manual Herdr command for a sandbox through `tests/sandbox-herdr.sh DIR ARGS...`. It removes each inherited `HERDR_*` variable, uses the socket in DIR, and refuses `server stop`, `session stop`, and `session delete` when `herdr status` shows a socket outside DIR. `HOME=DIR herdr ...` alone is not enough in a Herdr pane. Keep DIR short, for example `/tmp/hs.1`, because a socket path has a length limit.
- `tests/sandbox-guard.sh` also removes the inherited `HERDR_*` variables. `tests/test-sandbox-herdr.sh` tests both.

## 1. Find the sandboxes of this machine

Run each check. Do not install a missing tool without the agreement of the person.

| Sandbox | Signs that it is ready | The tests that need it |
|---------|----------------|------------------------|
| Linux containers | `docker info` answers | `tests/run-linux.sh`, `tests/run-systemd.sh`, `tests/run-prereqs.sh`, `tests/capture-media.sh` |
| Ghostty in a container | Docker answers, and the machine can build `tests/Dockerfile.client` | `tests/run-client-linux.sh` (real key presses) |
| macOS stubs | `uname -s` is `Darwin`, and Homebrew has the server tools (Herdr and the others) and Python 3.11 or later. The test uses the real tools, with a temporary home folder. Only commands that change the system are stubs. | `tests/run-macos.sh` |
| macOS VM | `uname -m` is `arm64` on a Mac, `tart` is installed, and `tart list --quiet` shows the base image (`tahoe-base`) | the macOS part of `tests/run-release-check.sh` |
| Any machine | bash, git, and Python 3.11 or later | The fast tests: `tests/test-*.sh`, and `shellcheck`. `docs/testing.md` lists each one. `tests/test-extras-keys.sh` and `tests/test-extras-ls.sh` also need zsh. CI runs them with zsh 5.8 in an `ubuntu:22.04` container too. |

## 2. Run the tests that the change touches

| You changed | Run |
|-------------|-----|
| `bin/hopen`, `lib/hopen/`, or a template | `python3 -B -m unittest discover -s tests/python`, then `tests/run-linux.sh` and `tests/run-macos.sh server` |
| A setup script or a configuration file | `tests/test-install.sh`, `tests/run-macos.sh`, `tests/run-linux.sh` |
| `bin/herdspace` or `lib/herdspace/` | `tests/test-herdspace-cmd.sh` and `tests/test-uninstall.sh`, then `tests/run-linux.sh` and `tests/run-rollback.sh`, which runs `herdspace update --version` |
| A file in `bootstrap/lib/` | `tests/test-ui.sh` and the other fast tests, then every `tests/run-*.sh` script |
| How the setup writes a file, the run marker, or the uninstall | `tests/test-partial-setup.sh` and `tests/test-uninstall.sh`, then `tests/run-macos.sh server` and `tests/run-linux.sh`. Both stop a real setup in the middle; `run-macos.sh` stops its whole process group, as a Ctrl-C does. On a Mac, also run both scripts with a folder that links `bash` to `/bin/bash` first on the `PATH`: a Homebrew bash hides bash 3.2 problems. A path for `cp`, `mv`, or `rm` never comes from a `$(...)`: a Ctrl-C can empty it, and bash still runs the command |
| How the setup finds Python | `tests/test-python-path.sh` |
| What a Ctrl-C at a terminal does, or how a message prints a path | `tests/test-ctrl-c.sh` (macOS, through `curl \| bash` in a pseudo terminal) and `tests/test-ui.sh`, which also runs `ui_home` with `/bin/bash`, the bash 3.2 of macOS |
| A key, or the client setup | `tests/run-client-linux.sh` too |
| The login service | `tests/run-systemd.sh` too |
| The prerequisites step | `tests/run-prereqs.sh` |
| A skill or `AGENTS.md` | `tests/test-skills.sh` |
| A Markdown file | `tests/test-links.sh` |
| `tools/check-docs-gate.sh` | `tests/test-docs-gate.sh` |
| A guide in `docs/guides/`, or `skills/herdspace/SKILL.md` | `tests/test-guides.sh` |
| `config/shell/extras.zsh` | `tests/test-extras-keys.sh` and `tests/test-extras-ls.sh`, also in an `ubuntu:22.04` container (zsh 5.8) |
| `config/shell/zshrc.zsh` | `tests/test-omz-update.sh`, and `tests/run-linux.sh` |
| The package list of the Linux setup | `tests/test-linux-packages.sh` |
| The agents of the server setup | `tests/test-agents.sh` |
| The removal of the Neovim of an older release | `tests/test-remove-neovim.sh`, and `tests/run-upgrade.sh` |
| The plugin programs of a Herdr server that the setup stops | `tests/test-plugin-stop.sh` (stubs only), and the check at the end of `tests/run-macos.sh` |
| A change to the screenshots or the videos | `tests/capture-media.sh` or the `tests/shot-*.sh` script of the feature. The `herdspace-docs` skill says how. |
| `tools/known-hashes.sh` | `tests/test-known-hashes.sh` |
| `tools/wait-release-files.sh` | `tests/test-wait-release-files.sh` |
| A screen of `hopen` (the viewer, the tree, the Open picker, or the reader) | `python3 -B -m unittest discover -s tests/python` on your machine and in a Linux container. The speed goals have tests in `test_viewer.py`, `test_folder_view.py`, `test_tree.py`, and `test_opener.py`; `tools/bench-viewer.py` prints the numbers. |
| The palette, quick open, or a pane helper of `hopen` | `tests/run-linux.sh`, also once with less than one CPU (see "A slow machine") |
| The output or a question of the setup | `tests/test-ui.sh` |
| `tests/apt-retry.sh`, or the `apt-get` steps of a test image | `tests/test-apt-retry.sh`. A test image or container runs `apt-get` through `tests/apt-retry.sh` (quiet progress, visible errors, 3 tries), never through `apt-get -qq ... >/dev/null`. |
| The report of `tests/run-release-check.sh` | `tests/test-release-report.sh` |
| A key of `config/herdr/config.toml` | `tests/python/test_config_keys.py` (no key with two actions) |
| A release, before you publish it | every test above. `tools/release.sh --preflight` runs `tests/run-release-check.sh --dist` on the built files. |
| A release, after you publish it | `tests/run-release-check.sh` |

Run a test that takes more than two minutes in the background, with its output in a log file in `tests/.work`. Watch it with a quiet script. The script prints a line in two cases: the test ends, or the log stops growing for five minutes. Start such a script with `bash` by name, because your own shell can be zsh. If a test stops moving, find the cause. For example, a question can wait for an answer. Do not wait forever.

## The Python unit tests on Linux

A unit test can take another code path on Linux than on macOS. For example, `ports.py` reads `/proc` on Linux and runs `lsof` on macOS. On a Mac, run the unit tests in a Linux container too, before you push:

```bash
docker run --rm -v "$PWD:/src:ro" -w /src ubuntu:24.04 bash -c "apt-get update -qq >/dev/null && apt-get install -y -qq python3 git >/dev/null 2>&1 && python3 -B -m unittest discover -s tests/python"
```

Use `ubuntu:24.04` with `git`, not `python:3.12-slim`. The slim image has no `git` and no `/usr/bin/python3`, so 5 tests fail there, also on `main`. In a git worktree, copy the files first (`git archive HEAD | tar -x -C DIR`), because the `.git` file of a worktree points outside the container.

A test can also check a process by its command line, as the client test does for the palette. Such a check breaks when a command starts another program in its place, for example `bin/hopen`, which runs Python. Match a part of the command line that each form has.

## A slow machine

A CI runner, and an arm64 runner most of all, is slower than your machine. A race that never shows on your machine can fail there. A change can touch the palette, quick open, or another step that waits for Herdr or an editor. Before you push it, run the Linux test once with less than one CPU. Make a copy of `tests/run-linux.sh` that adds `--cpus 0.7` to `docker run`, and run the copy. Do not commit the copy.

## CI

GitHub Actions runs the tests on fresh runners for each pull request, each release, and once a week. The [CI guide](../../../docs/ci.md) lists the jobs. CI does not replace a local run: run the tests of the change before you push. If a test passes on your machine and fails in CI, the test can depend on your machine. Make the test create what it needs, for example a stub program or a terminal description. The `herdspace-ci` skill lists the CI failures that happened before. The Tart check stays local, because no hosted runner can start a macOS VM.

## 3. Report

Copy the `FAIL` and `RESULT` lines into the pull request or the reply. Name each sandbox that this machine does not have, and the tests that did not run for that reason. If you skipped a sandbox, do not say that all tests pass.

## Check a release after the publish

`tests/run-release-check.sh` runs each option of the Quick start of the README: `server`, `client`, `both`, and `hopen`. It reads each command from `README.md`, and installs the published release in fresh containers and fresh clones of the Tart image. Then it checks the result, and runs `tests/tour-release.sh` where `hopen` is installed. The testing guide has a table of what it does for each option.

```bash
tests/run-release-check.sh --version 0.5.0
```

- Name options to run only them, for example `client hopen`. `--only linux` or `--only macos` runs one kind of sandbox. A sandbox that the machine cannot run prints a `SKIP` line.
- If you change a command in the Quick start, the check runs the new command. If you add an option to the Quick start, add it to the check.
- If you add a feature that a person can see, add a step for it to `tests/tour-release.sh`. If the feature needs a tool of the setup, skip the step in `--only-hopen` mode.
- The sandboxes have no Ghostty window, so the check does not press the keys. `tests/run-client-linux.sh` does that before the release.

## Pitfalls that broke tests before

The list is long, and each item broke a test one time. Read [pitfalls.md](references/pitfalls.md) before you write or change a test that uses a pseudo terminal, a container, a Herdr server, or a git repository. Three rules come first:

- Bound each wait, and give each new helper a time limit, so that one stuck command fails the test and does not hang the job.
- Wait for what the test needs (a prompt, a pane that runs the program, a ready mark), never for a fixed time.
- Clear the variables of your machine (`HERDR_*`, `HOPEN_*`, `XDG_*`, `EDITOR`, `VISUAL`) in a test that sets its own `HOME`.

## Rules

- Do not run a test against the Herdr server of the person, and do not close their panes. The tests make their own sessions in a sandbox.
- Do not run `tests/tour-release.sh` on your own machine. It starts a Herdr server and writes lists in the home folder.
- A failed check can be a mistake in the test. Before you change the code, find out where the mistake is, and tell the person.
