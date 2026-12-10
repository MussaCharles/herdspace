# Testing

Scope: the tests of this repository, what each test proves, and how to run it.

GitHub Actions runs most of these tests for each pull request, each release, and once a week. See the [CI guide](ci.md).

The Linux tests use throwaway Docker containers. The macOS test runs on a Mac with a temporary home folder and stub commands. For a test of the real macOS setup, use a VM. See [Test in a sandbox](#test-in-a-sandbox). No test changes your own account.

## The tests

| Test | What it proves |
|------|----------------|
| `tests/run-linux.sh` | A full server setup works in Ubuntu and Debian containers, and a second run changes nothing. |
| `tests/run-systemd.sh` | The login service starts Herdr in a container with real systemd, and it starts Herdr again after a crash. |
| `tests/run-client-linux.sh` | A Linux client connects to a server in a second container. Real Ghostty key presses reach Herdr over SSH. |
| `tests/run-macos.sh` | The macOS scripts work with a temporary home folder and stub commands. It needs Python 3.11 or later from Homebrew. `tests/run-macos.sh upgrade` installs each older release (`UPGRADE_TAGS`, by default 0.32.0, 0.31.0, and 0.30.1) with a stub Homebrew, once with a Neovim of the person and once with none, and updates to this folder: the update removes the herdspace Neovim and keeps the one of the person. It downloads the old releases, so it is not in the default list. |
| `tests/test-install.sh` | A release builds, `install.sh` installs `hopen`, and `bootstrap.sh` from `curl` picks the right script. A download that stops in the middle runs nothing. |
| `tests/test-running-sessions.sh` | With a stub `herdr`, the setup reloads the configuration of each running session after a change, names a session with an older Herdr, and stops no session. It runs in a second. |
| `tests/test-live-update.sh` | In a test container, `tests/run-linux.sh` installs the latest release, starts a session with a running program, and updates to this folder with a changed `config.toml`. The server, the program, and the panes stay, and the session gets the new configuration. The update asks about no file. |
| `tests/run-upgrade.sh` | For each of the last 3 releases, a fresh container installs the release and updates to this folder. The update asks about no file, also when the manifest is missing, as in an install from before the manifest. A file that the test changed stays, and only that file differs. A second update changes nothing. The older release has its own Neovim, a Neovim of the person (a stub in `/usr/local/bin`), and an own `~/.config/nvim`. An update with `--keep-neovim` keeps the old Neovim, and says once how to remove it. The next update removes the herdspace Neovim, its configuration, plugins, and data, and gives a changed configuration file a backup. The Neovim and the configuration of the person stay and work. `hopen --view` and `hopen --find` open the viewer, and `hopen --edit` opens the editor at the line. A second update changes nothing. The client part installs the client of each release with `--server`, and runs the setup of this folder with the saved options: it connects to no server, and the saved setup drops `--server`. |
| `tests/run-rollback.sh` | A fresh container installs the newest release, goes back to the release before it with `herdspace update --version`, and goes forward again. After each step, a `--check` of the target release finds no changed file, so the setup asked no question about a file that herdspace wrote. |
| `tools/known-hashes.sh --check` | `bootstrap/known-hashes.tsv` lists each older version of each installed file. CI runs it in the fast checks. |
| `tests/test-verify-release.sh` | `tools/verify-release.sh` accepts release files that match the build, and finds a changed script, a changed or new file in an archive, an extra file, and a file that does not match `SHA256SUMS`. It needs no network. |
| `tests/run-prereqs.sh` | The prerequisites step finds and installs a missing locale, stops with a fix when `sudo` is missing, works as root, and reports a server with no SSH. |
| `tests/python/` | Unit tests for the Python modules, with `unittest` from the standard library. `test_lists.py` reads lists in a temporary folder with `lib/hopen/lists.py`: the lines of each list, the refused template names, comments in a VS Code file, control characters, and the rules of `find_lists` for two lists with one session. `test_hopen_list.py` reads each list setting, refuses crafted lists, and keeps session names safe. It also runs `bin/hopen` with a temporary home folder for `--task`, `--convert`, `--find`, `--grep`, the message of a missing list, and the completion scripts. `test_palette_groups.py` runs `hopen --palette --print` in Herdr and outside it, with stub commands, and checks that each action has exactly one group in `lib/hopen/palette/` that runs it. `test_herdr_json.py` tests `tests/herdr_json.py`, the helper that `tests/verify-server.sh` uses to read the JSON of `herdr`. They need no Herdr and no network. `test_mouse_select.py` tests the selection of text with the mouse in the viewer: the cells, the copied text, the double and triple click, the scroll at the edge, and a drag in a pseudo terminal that checks the OSC 52 output. `test_scrollpast.py` checks the scroll limit at the end of a file, a short file, the setting, and the folder view. `test_diffview.py` checks the hunks, the changed characters, the three modes, the deleted lines on the screen, and the contrast of the colors of every theme. `test_reader_shared.py` checks the map from a rendered line to its source line, the copy keys, the selection and the mouse in the reader, the padding, the git strip, and the switch with `m`. `test_config_keys.py` checks that no key of `config/herdr/config.toml` has two actions, and that the project tree has `prefix+e` and the scrollback editor has `prefix+shift+e`. `test_crumbs.py` tests the path at the top of the viewer, the folder view, and the reader: the parts from the root of the repository, the shrink, the setting, the state of the file, and a click on a folder. |
| `tests/bench-hopen.sh` | Measures how long `hopen` takes with 20 projects. `tests/run-linux.sh` runs it after the server setup. See [Benchmark](#benchmark). |
| `tests/test-remove-neovim.sh` | `herdspace remove neovim` and the setup step that does the same on an update, in temporary home folders with a fake old setup. The herdspace Neovim (program, configuration, plugins, data, and marks) goes. A configuration file that the person changed gets a backup, and the output names it. A Neovim and a configuration of the person stay. A second run changes nothing. A Homebrew formula goes only when the "before" record says that the setup added it (stub `brew` and `uname`). `--keep-neovim` and `--keep-existing` keep everything, and the note comes once. |
| `tests/test-ci-changes.sh` | `tools/ci-changes.sh` finds a pull request that changes only docs, in a temporary git repository. |
| `tests/test-links.sh` | Each relative link of each Markdown file points at a file that exists, and each `#anchor` matches a heading. A link in a community file in `.github/` starts with `/`. It needs no network. |
| `tests/test-ghostty.sh` | How the client setup writes the Ghostty file: the marked blocks at the top, your own lines below them, the file of an older herdspace, the key and look choices, and the key question. It needs no network. |
| `tests/test-sandbox-herdr.sh` | `tests/sandbox-herdr.sh`, which runs a Herdr command against a sandbox server only, and the part of `tests/sandbox-guard.sh` that removes the inherited `HERDR_*` variables. A stub stands in for Herdr. |
| `tests/test-lib-docker.sh` | `log_summary` of `tests/lib-docker.sh`, which the sandbox tests use for their output: each `FAIL` line in full, with the next lines of its message, and no passed checks. It needs no Docker and no network. |
| `tests/test-apt-retry.sh` | `tests/apt-retry.sh` with a stub `apt-get`: a run that passes prints nothing, a run that fails twice is shown and tried again, and a run that always fails gives up with the code of `apt-get`. The test images and the test containers use this script for each `apt-get`, so a failed download explains itself. |
| `tests/test-release-report.sh` | `report()` of `tests/run-release-check.sh`: a run that fails with no `PASS` line prints the step that failed and the end of its log. |
| `tests/test-wait-release-files.sh` | `tools/wait-release-files.sh` with a stub `curl`: files that answer at once or after errors, a late `releases/latest` link, and a file that never answers. It needs no network. |
| `tests/test-plugin-stop.sh` | The stop of the plugin programs of Herdr (Auto Title) when the setup stops its own server, with stub programs that have a plugin path as their name: the plugins of the socket stop, and a plugin of another socket of the same home keeps running. It skips on a bash that macOS protects, because `ps` cannot show its environment. It needs no network and never starts Herdr. `tests/run-macos.sh` also fails when a process of its sandbox home is still running at the end. |
| `tests/test-agents.sh` | The agents that get the Herdr integration in the server setup, with stub `herdr` and agent commands: the command names of the Herdr registry, the folder of each integration, and an experimental status line. It needs no network. |
| `tests/test-linux-packages.sh` | The packages that the Linux server setup asks apt for, with stub commands: a tool that works from another source (NodeSource, nvm, a GitHub `.deb`, cargo) gets no package, an installed or held package stays, and a missing tool gets its package. It needs bash, and no apt and no network. |
| `tests/test-known-hashes.sh` | `tools/known-hashes.sh` in a temporary repository: each older version of a file is in the list, also a version that only a merge commit made, and the version of HEAD is not. It needs git and Python 3, and no network. |
| `tests/test-sign-tag.sh` | `tools/sign-tag.sh` in a temporary repository, with a temporary SSH key: a signed tag, `git tag -v`, a key that is not a release key, and a tag with no signature. It needs git and ssh-keygen, and no network. |
| `tests/test-bash-env.sh` | The move of exports from `~/.bashrc` and `~/.bash_profile` to `~/.zshenv`: which lines move and which stay, the question, the backups with mode 600, the test after the move that puts the files back, and that no value appears in the output. It needs bash, zsh, and Python 3, and no network. |
| `tests/test-herdspace-cmd.sh` | The `herdspace` command with a stub `curl`: `--version` and `version`, the notice once a day, `HERDSPACE_UPDATE_CHECK=0`, no network, and `herdspace update` with the saved role and options and a wrong checksum, and `herdspace update --version` with its checks of the tag. It needs no network. |
| `tests/test-uninstall.sh` | `herdspace uninstall` in temporary home folders with a fake install: `--check` changes nothing, no terminal needs `--yes`, the default answer is no, a file with no change goes, a changed file stays and is named, the marked blocks go and your own lines stay, the block of moved exports stays, the login service is disabled and not stopped, and the Mission Control keys come back. With the record of the machine before the setup, a replaced file or folder goes back from its backup, the login shell goes back only when the setup changed it, and the packages that the setup added go only with `--remove-packages`, never one from before the setup. It uses stub `systemctl`, `defaults`, `brew`, `apt-get`, `dpkg-query`, and `chsh` commands, and it needs no network. |
| `tests/test-extras-keys.sh` | `config/shell/extras.zsh` in a terminal with stub `fzf` and `hopen` commands: a free key gets the fzf widget, a key that you bound before keeps your widget, the file prints no error, and the rest of the file loads. CI also runs it with zsh 5.8 in an `ubuntu:22.04` container. It needs zsh and Python 3, and no network. The terminal helper stops a zsh that does not end after 30 seconds (`PTY_LIMIT` changes it) and prints a `TIMEOUT` line, and the test checks that. |
| `tests/test-omz-update.sh` | `config/shell/zshrc.zsh` with a stub Oh My Zsh that prints its update mode: the mode is `disabled`, also when `~/.zshrc` set another mode before the herdspace shell. It needs zsh, and no network. |
| `tests/test-extras-ls.sh` | `ls` and `ll` of `config/shell/extras.zsh` in a terminal, with stub `eza` and `ls` commands: the flags that run `eza`, the flags that run the standard `ls`, `-F` as `--classify=always`, a name after `--`, an own alias or function, and the herdspace shell. CI also runs it with zsh 5.8. It needs zsh and Python 3, and no network. |
| `tests/test-partial-setup.sh` | A setup that stops before its end. Stub `cp` and `mv` commands stop the setup with a kill at chosen points. Each file stays the whole old file, a `~/.zshrc` link stays a link and keeps its file permissions, the stop prints how to finish or undo the setup, `--check` lists it, the next run cleans up and finishes (also after a stop that left a git lock file in a pinned repository), and the uninstall works after a stop. It sends Ctrl-C many times while the setup writes a file, and checks that no file appears in the current folder, and that no `cp`, `mv`, or `rm` takes a path from a `$(...)`. It needs no network. `tests/run-macos.sh server` also stops a real setup at three points, and `tests/run-linux.sh` stops one with `kill -9` during the packages. On macOS, CI runs this test and `tests/test-uninstall.sh` again with `/bin/bash` (bash 3.2) first on the `PATH`, because a Homebrew bash hides problems of the bash that macOS ships. |
| `tests/test-python-path.sh` | How the setup and `hopen` find a Python 3.11 or later when an older `python3` comes first on PATH, with fake Pythons. It checks the Homebrew folders, the check after `brew install python`, the message of a failed install, the saved Python, and `bin/hopen`. It needs no network. |
| `tests/test-ctrl-c.sh` | macOS only. Runs the server setup as the quick start does, with `curl` piped to `bash` (from a file URL), in a pseudo terminal, with stub commands and a failing Python step. It presses Ctrl-C at the first question and while `brew` runs, and checks that the setup stops at once with exit 130, says how to finish or undo it, prints `~/` paths, and leaves no process. With no Ctrl-C, the failed step must end the setup by itself. It needs no network. |
| `tests/test-ui.sh` | The output and the questions of the setup. It tests plain text with no terminal, and boxes and colors at a terminal. It tests the answers for a changed file, the own lines, the backups, and the next steps. It needs no network. |
| `tests/test-docs-gate.sh` | `tools/check-docs-gate.sh` stops when a feature file changed between two commits with no change of a reference page and of a guide. `tools/release.sh --preflight` runs it. |
| `tests/test-guides.sh` | Each file in `docs/guides/` is in the index `docs/guides/README.md` with a line of text, each file that the index names exists, the documentation index and the README link the index, and the user skill names every guide. It takes an optional repository folder. It needs no network. |
| `tests/test-skills.sh` | Each skill follows the Agent Skills specification, and each Claude Code link points at its skill. |
| `tests/run-release-check.sh` | Each option of the Quick start works from a published release, with the command of the README, in fresh containers and macOS VMs. See [After a release](#after-a-release). |

Do not run every `tests/test-*.sh` file in a loop on your computer. `tests/test-upgrade.sh`, `tests/test-rollback.sh`, `tests/test-live-update.sh`, and `tests/test-idempotent.sh` run the setup in the home folder. The `run-*.sh` scripts start them in a container or with a temporary home folder. Outside a container, on your real home folder, each of them stops at once with exit code 2 (`tests/sandbox-guard.sh`).

A container cannot run macOS. For that reason, `tests/run-macos.sh` does not change macOS shortcuts or install Homebrew packages.

## Run the tests

To test one module, load it with `source` in a test, with the modules that it needs. The [code layout](code-layout.md#check-and-test-a-module) shows how.

Run each command from the root folder of this repository:

```bash
tests/run-linux.sh
```

```bash
tests/run-systemd.sh
```

```bash
tests/run-client-linux.sh
```

```bash
tests/run-macos.sh
```

```bash
tests/run-upgrade.sh
```

```bash
tests/run-rollback.sh
```

```bash
tests/test-install.sh
```

```bash
tests/test-verify-release.sh
```

```bash
tests/test-sign-tag.sh
```

```bash
tests/test-known-hashes.sh
```

```bash
tests/test-linux-packages.sh
```

```bash
tests/test-agents.sh
```

```bash
tests/test-plugin-stop.sh
```

```bash
tests/test-wait-release-files.sh
```

```bash
tests/test-lib-docker.sh
```

```bash
tests/test-sandbox-herdr.sh
```

```bash
tests/run-prereqs.sh
```

```bash
python3 -B -m unittest discover -s tests/python
```

```bash
tests/test-skills.sh
```

```bash
tests/test-links.sh
```

```bash
tests/test-guides.sh
```

```bash
tests/test-docs-gate.sh
```

```bash
tests/test-ui.sh
tests/test-python-path.sh
tests/test-ctrl-c.sh
```

```bash
tests/test-extras-keys.sh
```

```bash
tests/test-extras-ls.sh
```

```bash
tests/test-omz-update.sh
```

```bash
tests/test-ghostty.sh
```

Each test prints one `PASS` or `FAIL` line for each check, and a `RESULT` line at the end. The logs go to `tests/.work`.

| Option | Effect |
|--------|--------|
| `tests/run-linux.sh ubuntu:26.04` | Test another image. The default images are `ubuntu:24.04` and `debian:12`. |
| `NO_CACHE=1` | Build each image from the start, remove it after the run, and download every package again. |
| `APT_MIRROR_UBUNTU=<address>` | Try this Ubuntu mirror before the default one. On an ARM machine, use a mirror with `ubuntu-ports`, for example `http://<mirror>/ubuntu-ports`. |
| `APT_MIRROR_DEBIAN=<address>` | Try this Debian mirror before the default one, for example `http://<mirror>/debian`. |
| `CLIENT_BASE=<image>` | `run-client-linux.sh`: test another client image. |
| `tests/run-macos.sh server` | Test only some parts: `server`, `client`, `prereqs`, `keys`, or `both`. `partial` runs only the stops of the server setup. The test runs from an empty folder in its sandbox, and at the end checks that this folder and the repository did not change. When a stop leaves a file, the test prints the process of the file, its time against the uninstall, and the output of the uninstall. |

## Benchmark

`tests/run-linux.sh` prints the time of the server setup and of `hopen` with a list of 20 projects:

```text
RESULT bench setup=<seconds>s
RESULT bench plain first=<seconds>s second=<seconds>s projects=20
RESULT bench code first=<seconds>s second=<seconds>s projects=20
```

`first` is the run that creates 20 workspaces. `second` is a run that adds nothing. `plain` opens one pane in each workspace, and `code` splits each workspace into the panes of the `code` template. The benchmark fails only if a workspace is missing. To use another count, run `tests/bench-hopen.sh 50` on a server machine.

Compare a new run with this reference run. If a time is much longer, find the cause before a release.

| Measure | Time |
|---------|------|
| `setup`, with the download cache | 42 s |
| `plain`, first run | 0.5 s |
| `plain`, second run | 0.0 s |
| `code`, first run | 1.3 s |
| `code`, second run | 0.0 s |

The reference run used `ubuntu:24.04` in Docker, on an Apple M4 Pro, on 2026-11-11.

## Test in a sandbox

Run the tests, and each manual trial of the setup, in a sandbox. A sandbox is a throwaway system that you delete after the test, so that a test never changes your own machine.

### Linux: Docker containers

The Linux tests make their own containers, so they need only Docker, for example Docker Desktop, OrbStack, or Docker Engine. For a manual trial, start a new Ubuntu container:

```bash
docker run --rm -it ubuntu:24.04 bash
```

In the container, install `curl` and `sudo` with `apt-get`, and run the setup command from the README. The container goes away when you leave it.

### macOS: a Tart VM

A container cannot run macOS. On a Mac with Apple silicon, [Tart](https://github.com/openai/tart) runs macOS virtual machines (VMs) with Apple's Virtualization framework. A VM is a full macOS, so you can test the real setup with no stubs.

1. Install Tart. It needs `softnet`, a network helper from the same Homebrew tap, and Homebrew asks you to trust it:

   ```bash
   brew tap openai/tools
   ```

   ```bash
   brew trust --formula openai/tools/softnet
   ```

   ```bash
   brew install openai/tools/tart
   ```

2. Download a clean macOS image one time, and keep it. It has the user `admin`, Homebrew, and `sudo` with no password. The download is about 33 GB:

   ```bash
   tart clone ghcr.io/cirruslabs/macos-tahoe-base:latest tahoe-base
   ```

3. For each test, clone the image, and start the clone with no window. `--dir` shares this repository with the VM as read-only:

   ```bash
   tart clone tahoe-base hs-test
   ```

   ```bash
   tart run hs-test --no-graphics --dir=herdspace:$PWD:ro &
   ```

4. Run the setup in the VM:

   ```bash
   tart exec hs-test zsh -lc 'cp -R "/Volumes/My Shared Files/herdspace" ~/herdspace && cd ~/herdspace && ./bootstrap.sh both --yes </dev/null'
   ```

5. Delete the clone. The image stays for the next test:

   ```bash
   tart stop hs-test && tart delete hs-test
   ```

Apple allows two macOS VMs at a time on one Mac. If the VM cannot resolve host names, set a public DNS server in it, for example with `tart exec hs-test sudo networksetup -setdnsservers Ethernet 1.1.1.1`.

## The download cache

By default, the Linux tests keep their Docker images, and they share the apt downloads of each base image between runs. Each test still starts from a new container and runs the full setup. Only the downloads are reused, so a second run is faster, and a slow package mirror costs less time.

The downloads are in Docker volumes with names that start with `herdspace-test-apt-`. To test a fresh download, run a test with `NO_CACHE=1`:

```bash
NO_CACHE=1 tests/run-linux.sh
```

If the default mirror is slow or does not answer, give a mirror that is near you. apt tries that mirror first. If it fails, apt uses the default mirror:

```bash
APT_MIRROR_UBUNTU=http://<mirror>/ubuntu-ports APT_MIRROR_DEBIAN=http://<mirror>/debian tests/run-linux.sh
```

To remove the cache, remove the volumes:

```bash
docker volume ls -q --filter name=herdspace-test-apt- | xargs docker volume rm
```

## Make the screenshots and videos again

`tests/capture-media.sh` records the images and videos in `docs/media` with real Ghostty and real key presses. The files go to `tests/.work/media`. `tests/lib-pair.sh` starts Ghostty, and `start_herdr` starts it again when it crashes right after the first frame of Herdr (the exit code of Ghostty is in `/tmp/ghostty.exit` in the client container). Look at them, and then copy the ones that you want to `docs/media`.

```bash
tests/capture-media.sh
```

The GIF files play 3 times faster than the recording. To change the speed, set `SPEED`, for example `SPEED=2`.

`tests/shot-reader.sh` takes screenshots of `hopen --read` in a Herdr pane in real Ghostty: the README with its grid of images, a guide with the contents, and a search. They show whether the images pass through Herdr. The files go to `tests/.work/shots`.

`tests/shot-viewer.sh` takes screenshots of `hopen --view` in a Herdr pane in real Ghostty, on a sample git repository with a changed, an added, and a removed block, and a new file: the syntax colors and the git marks, `gs`, `go`, and `zM` (`SHOTS=symbols`, and `SHOTS=style` for the three syntax styles), the next change, a search, an untracked file, and the light mode. The files go to `tests/.work/shots`, and their names start with `viewer`. `SHOTS=symbols`, `SHOTS=style`, or `SHOTS=blame` takes only that group (the blame group uses a repository with made-up authors).

`tests/shot-tree.sh` takes screenshots of the project tree in a Herdr pane in real Ghostty, on a sample project: the tree next to a viewer, the search with `/` (`SHOTS=search`), one click on a row (`SHOTS=click`), and the tree that follows quick open to a deep file (`SHOTS=reveal`). The files go to `tests/.work/shots`, and their names start with `tree-`.

`tests/shot-open.sh` takes screenshots of `hopen --open` in a Herdr pane in real Ghostty, with the real keys (`Alt+Space`, then `Shift+O`) and the sample projects: the picker, a filter, a folder that opens as a workspace with the tree, the recent list, a folder of 5,000 files, and a workspace file. The files go to `tests/.work/shots`, and their names start with `open`.

`tests/shot-workspaces.sh` takes screenshots of the workspace icons: the Herdr sidebar with a list that has its own icons, a VS Code workspace file, and one folder, `hopen --list`, and the picker. The files go to `tests/.work/shots`, and their names start with `workspaces`.

`tests/shot-icons.sh` takes screenshots of the file icons in a Herdr pane in real Ghostty, on a sample project with many kinds of files: the folder list of the viewer, the project tree, and quick open, in the dark and the light mode. The files go to `tests/.work/shots`, and their names start with `icons`.

`tests/shot-themes.sh THEME` takes screenshots of the viewer, the project tree, and the Markdown reader in a theme of Herdr, in a Herdr pane in real Ghostty. Ghostty gets the background and the text color of the theme, because Herdr does not paint the background of a pane. `tests/shot-themes.sh live FROM TO` shows an open viewer in the theme FROM, and again after `herdspace theme TO` in a pane next to it. The files go to `tests/.work/shots`, and their names start with `themes`.

## Before a release

Run every test above. All tests must pass. `tests/run-upgrade.sh` proves that an update from an older release asks about no file that the person did not change.

Then follow [Make a release](updating.md#make-a-release).

## After a release

`tests/run-release-check.sh` runs each option of the Quick start of the README as a person does. It reads the command of each option from `README.md`, so the docs and the test cannot drift apart. It installs the published release in a fresh sandbox, checks the result, and runs `tests/tour-release.sh` where `hopen` is installed.

| Option | Command of the README | Linux | macOS | After the install |
|--------|-----------------------|-------|-------|-------------------|
| `server` | `bootstrap.sh server` | A fresh container for each image | A fresh clone of the Tart image | `--check` finds nothing to do, and the tour |
| `client` | `bootstrap.sh client` | A server container with SSH, and a client container that connects to it | No: it needs a second machine | `--check`, SSH reaches `hopen` on the server, and the client has no `hopen` |
| `both` | `bootstrap.sh both` | A fresh container | A fresh clone, with the Ghostty app | `--check`, and the tour |
| `hopen` | `install.sh` | A fresh container with the terminal program `herdr` from its release | A fresh clone with `brew install herdr` | The tour with `--only-hopen`: no features of the setup, and nothing else installed |

```bash
tests/run-release-check.sh --version 0.5.0
```

To run some options only, name them, for example `tests/run-release-check.sh client hopen`. `--only linux` or `--only macos` runs one kind of sandbox. The check prints a `SKIP` line for each sandbox that the machine cannot run. The macOS part needs Tart and the `tahoe-base` image. See [macOS: a Tart VM](#macos-a-tart-vm). The VMs and the containers are deleted at the end. A run that ends with a failure and no `PASS` line prints the step that failed and the end of its log. Before a release, `--dist dist/<tag> --version <tag>` runs the Linux options on the files that `tools/release.sh <tag>` built, in place of a published release, so that a tour that fails shows before the tag exists. `tools/release.sh <tag> --preflight` does this. See [Make a release](updating.md#make-a-release).

The test adds options for a sandbox after the command of the README: `--yes`, and in a container `--skip-login-service`. A container has no display, so the client parts use `--no-ghostty`. The client test of CI presses the real keys of Ghostty.

`--here OPTION` runs one option on the machine itself, with no sandbox. The workflow "Release check" uses it on a macOS runner. It refuses to run unless `CI=true` or `HS_THROWAWAY_MACHINE=1` is set, because it changes the machine.

Do not run `tests/tour-release.sh` on your own machine. It starts a Herdr server and writes lists in the home folder.

## Pitfalls in tests

These mistakes broke tests before:

- A fixed port can be in use. Use a random port, and stop each server that a test starts.
- `pgrep -f` finds its own command line. Write a pattern such as `"hopen [-]-palette"`.
- If the keys hold a filter and Enter, fzf can take Enter first. Send only Enter.
- fzf draws nothing with no `TERM`. A test of the numbered menu sets `TERM=dumb`.
- The zsh setup loads `ff`, `fif`, and the completion only in a terminal. Run zsh with `tests/pty_run.py`, not with `zsh -ic` and no terminal.
- On macOS, `/var` is a link to `/private/var`. Compare folders by their real paths.
- A small Linux image has no `ss` or `lsof`. Do not depend on a tool that the setup does not install.
