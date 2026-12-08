---
name: herdspace-bootstrap
description: Change the herdspace setup scripts, add a tool or a configuration file to the setup, or update a pinned version. Use when you change bootstrap.sh, bootstrap/lib/, bootstrap/platforms/, bootstrap/service/, config/, tools/versions.env, or the herdspace command in bin/herdspace and lib/herdspace/.
---

# Change the setup

`bootstrap.sh` sets up a server machine, a client machine, or both on one machine. The [setup guide](../../../docs/setup.md) is the user view. This skill is the code view.

## How it works

1. `bootstrap.sh` reads the role (`server`, `client`, or `both`) and the system (`macos`, `linux`, or `wsl`).
2. From `curl`, it downloads the release archive, compares its checksum with `SHA256SUMS`, unpacks it to `~/.local/share/herdspace/<tag>`, and runs the copy there.
3. It runs one script in `bootstrap/platforms/`. For `both`, it runs the server script and then the client script, and it gives each script only its own options.
4. A platform script calls the shared steps in `bootstrap/lib/`.

## The building blocks

| Function | File | Use |
|----------|------|-----|
| `run_part LABEL READY_FN APPLY_FN` | `run.sh` | One step. If `READY_FN` exits 0, the step is done, and the script skips it. |
| `install_file SRC DEST [MODE]` | `files.sh` | Make a file match the repository version. It updates a file that the script wrote. It asks before it replaces a file that a person changed. The mode is 644 by default. |
| `install_tree SRC_DIR DEST_DIR` | `files.sh` | `install_file` for each file of a folder, for example `config/nvim` and the templates. A file in `SEED_ONLY` goes through `seed_file`, which writes only a missing file. Neovim changes `lazy-lock.json` after the first start, so it is seeded. |
| `ensure_block FILE NAME TEXT` | `files.sh` | Keep a marked block of lines in a file that the person owns, for example `~/.zprofile`. |
| `git_pin URL DIR REF` | `tools.sh` | Clone a repository at one pinned commit. |
| `setup_shell ROLE` | `shell.sh` | The shell files and the prompt color. |
| `finish_run NEXT_STEP` | `run.sh` | Print the result. With `--check`, exit 1 if a step is not done. |

The manifest at `~/.local/share/herdspace/manifest.tsv` keeps the checksum of each file that the script wrote. `install_file` uses it to know if a person changed a file. A file with no manifest entry is compared with `bootstrap/known-hashes.tsv`, the hashes of the older versions of each file from `config/` and `bin/`. If you change such a file, run `tools/known-hashes.sh` and commit the list. The tool reads the commits of `HEAD`, so run it after you commit the change, and commit the list in a second commit. CI's "List of older file versions" fails when the list lags. `lib/` is in its roots too, so a change to `lib/herdspace/` needs it. When two branches both change the list, merge `main` into the second one and run the tool again. CI runs `tools/known-hashes.sh --check`.

## Output and questions

`bootstrap/lib/common.sh` holds the shared values and the options, and it loads the other shared files: `ui.sh` (the output), `files.sh` (the manifest and the install of files and blocks), `ask.sh` (the questions about a changed file), `run.sh` (the parts of a run and the summary), and `tools.sh` (pinned repositories and Homebrew). A platform script sources only `common.sh`. A file there defines functions, and only `common.sh` and `ui.sh` set values when they load. A new shared file needs a `source` line with a `# shellcheck source=` line in `common.sh`.

Each line of the setup goes through the functions of `bootstrap/lib/ui.sh`: `info`, `ok`, `warn`, `die`, `note_todo`, `step`, `ui_item`, `ui_indent`, and `ui_wait`. Do not print a status line with `printf` or `echo` in a step.

- With no terminal, or with `NO_COLOR`, the output stays plain, with the words `[ok]`, `[todo]`, `[warn]`, and `[err]`. The tests, `install.md`, and coding agents read them. At a terminal, the same functions draw boxes, marks, and colors.
- `ui_count WORD N` writes `1 file` and `2 files`. Use it for each count.
- A step that runs a long program in the background shows its progress with `ui_wait PID LABEL TOTAL COUNT_FN`. With no terminal, it prints a line every 30 seconds.
- `brew_install` sets no question of its own: `HOMEBREW_NO_ASK=1` is set, because the person agreed to the setup.
- `finish_run ROLE` prints the summary, the kept files, the backups with the command that puts each file back, and the next steps of ROLE: `server`, `client`, `both`, or `none` for the server part of a run of `both`. The links use `HS_DOC_BASE`, the docs of the release, which `bootstrap.sh` sets.
- Name the default of each question, for example `[Y/n] (Enter = yes)`. The question about a changed file lists the changed files first, from a silent `--check` of the same script.
- `tests/test-ui.sh` tests the output, with `tests/pty_run.py` for the terminal.

## Prerequisites

Each platform script adds its prerequisites with `prereq_add LABEL KIND READY_FN APPLY_FN PASSWORD FIX`, and then calls `run_prereqs`. The functions are in `bootstrap/lib/prereqs.sh`. KIND is `necessary` or `optional`. APPLY_FN is `-` when the setup cannot install the item, and then FIX tells the person what to do. `--yes` installs with no question. With no terminal, the step installs only the items that need no password.

Never add a prerequisite that turns on remote access, installs an SSH server, or copies a key to a server. Remote access is a choice of the owner of the server.

`tests/run-prereqs.sh` tests the step on Linux. `HS_PREREQS_ONLY=1` stops a run after the step.

## Modes

| Option | Effect |
|--------|--------|
| (none) | Do what is missing, and ask about each changed file. With no terminal, keep the file. |
| `--check` | Change nothing. Report each step as `[ok]`, `[todo]`, or `[diff]`. |
| `--keep-existing` | Do what is missing, and change no existing file. |
| `--replace-all` | Replace each changed file, with a backup. |

## Roles

The role goes to `~/.config/herdspace/env.zsh` as `BOOTSTRAP_ROLE`. The `~/.zprofile` block does not keep the role. The block starts `herdr-update-check` only for a server role. For `both`, `bootstrap.sh` sets `HS_ROLE=both`, so that the server script and the client script write the same role. Do not run `server` and then `client` on one machine. Each one undoes a part of the other.

## Keys

`bootstrap/lib/client.sh` keeps two choices: the keys and the look, each `herdspace` (the default) or `terminal`. `--keep-terminal-keys`, `--use-herdspace-keys`, `--keep-terminal-look`, and `--use-herdspace-look` change them, and `load_keys` saves them in `~/.config/herdspace/keys` and `~/.config/herdspace/look`. With no saved key choice, `load_keys` asks at a terminal. `install_ghostty_config` never replaces the Ghostty file of the person: it copies the sections `# herdspace appearance` and `# herdspace keys` of `config/ghostty/*.ghostty` into marked blocks at the top of the file, and removes a block for the `terminal` choice. The macOS client also gives the `Ctrl` arrow keys back to Mission Control for `terminal`. If you add a key, put it in the keys section, give the Ghostty action a replacement key, and add both to `docs/keyboard-shortcuts.md`.

Before you add a Herdr key, compare it with the default keys of Herdr. For example, `prefix+shift+p` renames a pane, and `prefix+shift+t` renames a tab. `prefix+o` opens the target of a notification, and `prefix+shift+g` makes a new worktree. If Ghostty uses a key that Herdr must get, add `keybind = <key>=unbind` to the Ghostty file of each system where Ghostty takes it, between the marks, and a replacement key with Alt that keeps the Ghostty action. A Ghostty action that is "performable" acts only when it can, and passes the key on otherwise: on a Mac, `Cmd+J` (scroll to the selection) reaches Herdr when Ghostty has no selection, so it needs no unbind. Read the default keys of Ghostty in `src/config/Config.zig` of the Ghostty source. `tests/run-client-linux.sh` presses the real keys.

## Add a tool or a file

1. Read what Herdr and the installed tools already do. If one of them does the job, use it, and install nothing new.
2. Decide where it belongs: `bootstrap/lib/server.sh` for every server, one script in `bootstrap/platforms/` for one system, or `config/` for a configuration file.
3. Add the step with `run_part` and a ready function, so that a second run skips it.
4. Use `install_file` for a file that herdspace owns, and `ensure_block` for lines in a file that the person owns.
5. Pin each download. On macOS, Homebrew installs the tools, and their versions are not pinned. For an old pin, the weekly workflow "Pinned tools" opens an issue. `tools/check-pins.sh` shows the same report on your machine. If you add a tool to `tools/update-versions.sh`, the report covers it. `tools/update-versions.sh` writes the release files and their checksums to `tools/versions.tsv`, and the Git commits to `tools/versions.env`. It takes only a release or a commit that is at least 7 days old, and it never moves a pin back. Review its output before you commit it. If you add a Neovim plugin, add its repository to `tools/nvim-plugins.tsv`. If the person did not agree, do not run `curl | sh` from a new source. The git pins of the shell (Oh My Zsh, Powerlevel10k, the zsh plugins) follow a branch that changes each day, so the report lists a newer commit for information, and counts the pin as old only after 30 days (`SHELL_PIN_MAX_AGE_DAYS`). The herdspace shell sets `zstyle ':omz:update' mode disabled` before Oh My Zsh loads, because newer Oh My Zsh reads the zstyle before `DISABLE_AUTO_UPDATE`, and a release brings the updates.
6. Add a check to `tests/verify-server.sh`, or to the test of the client.
7. Add the tool to "What the setup installs" in `docs/setup.md`, and to `docs/credits.md`.
8. Add a line to `CHANGELOG.md`.

## Optional tools

`lib/herdspace/tools.sh` holds the optional tools (lazydocker, btop, ncdu, and mermaid-cli): `herdspace add`, `herdspace remove`, and the setup step `setup_optional_tools` in `bootstrap/lib/server.sh`. Both `bin/herdspace` and the setup load it, so it uses `STATE` or else `STATE_DIR`, and its own helpers. The setup copies `tools/versions.tsv` to the state folder, because `herdspace add` runs later with no repository. `${STATE}/tools` lists the tools that herdspace installed: update, remove, and uninstall touch only those. At a terminal, the setup asks about each missing or too old tool one time for each herdspace version (`tools_offer "${HS_RELEASE:-}"`), with no as the default. `bootstrap.sh` exports `HS_RELEASE`, because the platform scripts run as their own processes and do not see `RELEASE`. It asks nothing with `--yes` or no terminal. `${STATE}/tools-asked` holds the version of the last questions. A setup from the repository counts as the version `repository`. `tool_floor` names the oldest version that the palette supports (ncdu 2.5, for `-t`). For an older copy that the person installed, `tool_old` succeeds, and `herdspace add` puts a new copy in `~/.local/bin` for the person only. `lib/hopen/system.py` has the same floor in `NCDU_FLOOR`, and passes `-t` only to a new ncdu. To add a tool, add it to `OPTIONAL_TOOLS` and `tool_about`, to `TOOLS` in `tools/update-versions.sh` and `lib/hopen/palette/herdspace.py`, and pin it. A tool that is not on GitHub, as ncdu, needs its own source in `tools/update-versions.sh`: ncdu reads the download page of its author and hashes the files. Before you commit a new ncdu pin, check each file with its `.asc` signature and the key of the author. `tests/test-optional-tools.sh` tests it with stub commands.

mermaid-cli is an npm tool (`tool_npm`). Its command is `mmdc` (`tool_command`). `lib/herdspace/mermaid-cli` holds `package.json` and `package-lock.json`, and `npm ci` installs them in `${STATE}/npm/mermaid-cli`. `~/.local/bin/mmdc` is a wrapper that passes `puppeteer.json`: `--no-sandbox` for root, and on Linux on ARM the `chromium` of Debian, because Google publishes no Chromium for Linux on ARM. Puppeteer 25 needs Node.js 22.12 (`NODE_FLOOR`), and Debian 12 and Ubuntu 24.04 have Node.js 18. On Linux with an older Node.js, `tool_npm_install` runs `node_fetch`: it downloads the `node` row of `tools/versions.tsv` (a nodejs.org tarball, pinned by `tools/update-versions.sh` from the signed `SHASUMS256.txt` of the newest settled LTS) to `${STATE}/node/VERSION`, runs `npm ci` with that `bin` first on the `PATH`, and writes the wrapper to run `mmdc` with that `node`. `installed/mermaid-cli` holds `tool_npm_stamp`: the lockfile checksum, plus `node-VERSION` when the Node.js of herdspace is used, so a new Node.js pin or a newer system Node.js installs again. macOS uses the Node.js of Homebrew, and prints an error if it is too old. Never change the system Node.js. Puppeteer 24 had `extract-zip` (two alerts with no fix); Puppeteer 25 uses `@puppeteer/browsers` 3 without it, and unpacks the Chromium zip with the system `unzip`, so `tool_npm_install` stops early without it. npm 12 runs no install script that `allowScripts` in `package.json` does not name, so keep `"puppeteer@VERSION": true` there in step with the Puppeteer version: without it the postinstall that downloads Chromium is skipped, `npm ci` still succeeds, and `mmdc` fails later. The same happens when the Chromium download fails (no network, a full disk): `npm ci` still succeeds. So `tool_npm_check` draws a one-line diagram after the install, and a failure removes the install, prints a warning with the retry command, returns 1, and sets `PART_RESULT=failed` (or `TOOLS_FAILED` for an offer, which `setup_optional_tools` adds to the summary). `tests/test-optional-tools.sh` fakes the failed download with `FAKE_CHROMIUM_FAIL`. A package with a security alert gets its fixed version through `overrides` in `package.json`. `.github/dependabot.yml` ignores the majors of Puppeteer and mermaid-cli: a person moves to a new major and checks its Node.js need. After a change, draw a diagram with `mmdc` in a Debian 12 container with Node.js 18, also one with KaTeX math. To update, change the versions in `package.json`, run `npm install --package-lock-only --ignore-scripts` in that folder, and install it in a fresh Debian and Ubuntu container on x86_64 and on ARM. `chromium_libs_missing` keeps each command output in a variable: with `pipefail`, `apt-cache policy | grep -q` failed at random.

## The tree-sitter pin

nvim-treesitter (the `main` branch that LazyVim uses) builds each parser with `tree-sitter` 0.26.1 or later. The Linux files of the tree-sitter project (0.26.1 to 0.27.2, checked 2026-12-09, also the nightly) need glibc 2.39, so Mason's copy does not start on Debian 12 (glibc 2.36), and `RESULT parsers=0`. Upstream ships no older-glibc or static file, so `tools/versions.tsv` pins files that `.github/workflows/tree-sitter.yml` builds (`tools/build-tree-sitter.sh`, in an `ubuntu:22.04` container, `cargo install --locked`). `setup_tree_sitter` in `bootstrap/lib/linux-tools.sh` installs the file to `~/.local/bin` only when the glibc is older than 2.39 and no working `tree-sitter` 0.26.1 or later is on the `PATH` (`tree_sitter_needed`; a test sets `HS_GLIBC_VERSION`). `installed/tree-sitter` holds the checksum of the file that the setup wrote: a new pin installs again, and `herdspace uninstall` (`un_tree_sitter`) removes the file only when its checksum still matches. Lessons:

- Do not build a static (musl) file. A static program cannot `dlopen`, and `tree-sitter build` loads the parser that it just built, so it exits 1 (`Error opening dynamic library ... dlopen failed`). Build a normal glibc file on the oldest supported system.
- `tree-sitter generate` needs Node.js with its default runtime. The CLI has a built-in JavaScript runtime: `--js-runtime native`. The build test uses it.
- To move to a new version: change `tools/tree-sitter-cli.version`, open a pull request (the workflow runs for it), check the run, run `tools/publish-tree-sitter.sh <run-id>`, put its rows in `tools/versions.tsv`, and push. Do not change a file that the workflow watches after that push, because a new run builds new bytes, and the pinned checksums no longer match the attestation of the run. `tools/update-versions.sh` keeps the rows, and `tests/test-tree-sitter-setup.sh` checks them.
- A `Mason` copy of `tree-sitter-cli` can come first on the `PATH` inside Neovim. Check which copy builds the parsers when you change this.

## Pitfalls

Each of these mistakes broke the setup one time:

- From `curl ... | bash`, stdin is the script, not the terminal. `bootstrap.sh` runs the downloaded copy with `</dev/tty`, so that the questions about changed files still get an answer. With no terminal, a question takes the safe answer.
- The last command of `~/.zshrc` sets the status of the first prompt. If the file is missing, `[[ -f FILE ]] && source FILE` ends with status 1. Use `if`. `tests/verify-server.sh` checks that a new shell starts with status 0.
- If another account can write to the Oh My Zsh folders, Oh My Zsh warns at each start. The setup runs `chmod -R go-w` on the folder.
- Neovim starts a language server only for a matching file. The setup installs the Mason packages by name, so that the first real start shows no install messages.
- `bootstrap.sh` saves `~/.local/share/herdspace/version` and `last-setup` after each setup that passes, for `bin/herdspace update`. If you add an option for one run only, leave it out in `save_setup`, as `--replace-all` is.
- `move_bash_exports` in `shell.sh` must never print a value of an export. `tests/test-bash-env.sh` fails if a value appears in the output.
- The herdspace Neovim runs with `NVIM_APPNAME=herdspace-nvim`: its files are in `~/.config/herdspace-nvim`, and its data in `~/.local/share/herdspace-nvim`. Start it with `hs_nvim` in `server.sh`. Never write in `~/.config/nvim`. `move_old_nvim` moves that folder to a backup with no question only if it holds only files of an older herdspace. For an own `~/.config/nvim`, `decide_own_nvim` decides: `--keep-existing` keeps it and `--replace-all` replaces it. Else a saved answer in `~/.local/share/herdspace/own-nvim`, or no terminal, keeps it. Else the setup asks: keep, replace (`backup_old_nvim` moves the folder to a backup), or show the difference. `tests/test-ui.sh` tests each answer.
- The Python check (`find_python` in `prereqs.sh`) never trusts the first `python3` on PATH: pyenv, conda, or python.org can put an older one there. It tries each name on PATH, then `HOMEBREW_PREFIX`, `/opt/homebrew`, and `/usr/local` (`HS_BREW_DIRS` in tests), and runs each to check the version. `save_hopen_python` in `server.sh` writes the result to `~/.local/share/herdspace/python` (the real program behind a pyenv shim), and `bin/hopen` reads that file first. An install function that fails sets `PREREQ_REASON`, so the warning says why and does not repeat the fix command. `tests/test-python-path.sh` covers it with fake Pythons.
- The setup installs the Python package of `hopen` to `~/.local/lib/hopen` before `~/.local/bin/hopen`, so that a new `hopen` never runs with old modules. Then `prune_tree` in `files.sh` removes each file there that the release no longer ships, for example the bash modules of `hopen` 0.16.0 and older. It removes a file only if its checksum is in the manifest or in `bootstrap/known-hashes.tsv`, so a file that a person changed stays. It changes nothing in a check. `.local/lib` is in `SHARED_DIRS` of `bin/herdspace`, so that the uninstall removes `~/.local/lib/hopen` but never `~/.local/lib`, which other programs share.
- The same holds for the `herdspace` command: the setup installs `lib/herdspace` to `~/.local/lib/herdspace` before `~/.local/bin/herdspace`. A module defines functions and variables, and runs nothing. A new module needs a `source` line with a `# shellcheck source=` line in `bin/herdspace`. The uninstall runs from the command and its modules, so `un_state` removes them last, and keeps them when you changed the command.
- On a slow first start, Neovim printed many messages at once (parser downloads, Mason, a linter that Mason did not install yet), and stopped at "Press ENTER". `config/nvim/lua/config/options.lua` sets `messagesopt = "wait:3000,history:500"`, and a linter of Mason runs only when its command exists (`condition` of LazyVim's nvim-lint). Keep both.
- Run each apt command with `DEBIAN_FRONTEND=noninteractive NEEDRESTART_SUSPEND=1` in front of it (with `run_root env`, or `sudo env`). On Ubuntu, the apt hook of needrestart otherwise shows a full-screen "Pending kernel upgrade" dialog and a list of services to restart. The variable stops the hook for that command only, so the settings of the system stay. `tests/test-linux-packages.sh` checks it.
- After a failed plugin download, `nvim --headless "+Lazy! restore" +qa` can still exit 0. The plugin step looks for `~/.local/share/herdspace-nvim/lazy/LazyVim`, checks that lazy.nvim loads (`nvim_lazy_loads`), and tries again. With the plugins still missing, it warns with the command to try again, writes no done mark, and sets `PART_RESULT=failed`, so the summary does not say "done". Check the result of a step, not only the exit code of the tool. `tests/test-nvim-plugins.sh` tests it.
- A headless Neovim never gets a key press, so code in `config/nvim` must not wait for one when `nvim_list_uis()` is empty. Each headless Neovim of the setup runs under `hs_limit SECONDS` (perl `alarm`, because macOS has no `timeout`).
- The client setup needs no server and connects to none. `bootstrap.sh` accepts the old `--server NAME`, prints one note, ignores it, and leaves it out of the saved setup, so that an old command and a saved setup of an older release still work. Do not add a step that connects to a server from the client setup.
- A Linux client has no Cmd key. Each Herdr key that uses `cmd+` also needs a `ctrl+shift+` key in `config/herdr/config.toml`.
- The person can change the prefix, the mode, the theme of each mode, and the accent color of `config/herdr/config.toml` with `herdspace prefix`, `herdspace mode`, `herdspace theme`, and `herdspace color`. The mode and the themes change more than one key (`name`, `auto_switch`, `dark_name`, `light_name`, and the row color in `[theme.custom]` or `[theme.custom.dark]`), so `hc_look` writes them, and `HC_CHOICES` has only the prefix and the accent. `LIGHT_THEMES` in `herdrconf.sh`, `LIGHT_THEMES` in `lib/hopen/mode.py`, and the list of `hs_mode` in `common.sh` must stay the same. The choices are in `~/.config/herdspace/`. `install_herdr_config` in `server.sh` writes them into a copy of the file with `hc_render` from `lib/herdspace/herdrconf.sh`, and installs the copy with `KNOWN_SRC` set, so that `known_old` reads the hashes of the repository file. Do not install `config/herdr/config.toml` with a plain `install_file`, or an update asks about the file of each person who changed a choice. A new choice of this kind goes in `HC_CHOICES`.
- The prefix must be a key that no program in the panes uses, because Herdr cannot pass the prefix on to a pane. The prefix is `alt+space`. Ctrl+Space is taken by LazyVim and blink.cmp, Ctrl+A by the shell, and Ctrl+Q by the herdspace Neovim.
- On macOS, `brew install --cask` writes to `/Applications`, so it works only from an admin account. The prerequisites step prints the command for an admin account.
- `server` and then `client` on one machine write two different roles. Use `both`.
- An apt package can conflict with a tool from another source, for example `npm` with the `nodejs` of NodeSource. Then apt stops the whole step with "held broken packages". For each package that is not installed, `skip_other_sources` looks at its commands. If they already work, the package stays out of the list. If you add a package to a list, add its commands to `package_commands` in `linux-tools.sh`.
- `AGENTS` in `server.sh` lists the integrations of Herdr. `agent_commands` uses the command names of the Herdr registry (`src/integration/registry.rs`), for example `cursor-agent`, not `cursor`, the command of the Cursor editor. `agent_folder` uses the folders of the Herdr integration docs. When Herdr adds an integration, add all three, and a case to `tests/test-agents.sh`.
- zsh 5.8 (Ubuntu 22.04) refuses `unset "arr[key]"` for a key with `[` in it, and the error stops the rest of the file. In `config/shell/extras.zsh`, avoid such an unset, and run the extras tests in an `ubuntu:22.04` container.
- zsh reads a whole block before it runs it. So an alias such as the `ls` of Oh My Zsh changes a later `ls() {` definition in the same block. Use `function ls {`.
- `ls` and `ll` are functions that run eza only for flags that mean the same in eza. If you change them, run `tests/test-extras-ls.sh` and the real eza with each flag.
- LazyVim loads `lua/config/keymaps.lua` after startup. Put a Neovim key that must work at once, such as `Ctrl+Q`, in the `keys` of a plugin spec that loads at startup. `config/nvim/lua/plugins/close.lua` is an example.

## Rules

- A second run must change nothing. `tests/test-idempotent.sh` proves it.
- Write a file of the person only with one rename: `write_file`, `write_in_place` (keeps permissions and links), `manifest_set`, and `install_bin` write `.NAME.hs-tmp.$$` next to the file first. Never `cat tmp >file` or `rm` then `cp`. The run marker `${STATE_DIR}/run-in-progress` (`start_run_mark` in `run_prereqs`, `end_run_mark` at the end of `finish_run`, `run_stopped` on EXIT) finds a stopped setup; `clean_partial_run` removes its leftovers. A new temporary name must match `.*.hs-tmp.*` or `.*.hs-new`, so that the cleanup and `un_partial` find it. `tests/test-partial-setup.sh` stops the setup with stub `cp` and `mv`.
- `bootstrap/lib/before.sh` records the machine before the first setup in `${STATE_DIR}/before` (`shell`, `shell-set` when `set_login_shell_zsh` changed it, `packages`, `files.tsv`, `added`, `run-start`). `save_before_state` runs at the start of `run_prereqs`, only when there is no manifest yet, and never in a check. `record_added_packages` runs in `finish_run`, and adds only the packages that appeared during that run. `write_file` and `backup_old_nvim` call `before_note_backup` for the first backup of a path. The uninstall (`un_restore_files`, `un_login_shell`, `un_packages` in `lib/herdspace/uninstall.sh`) reads it, has its own `un_packages_now`, removes packages only with consent or `--remove-packages`, and never touches a shell that the person chose after the setup. A function used under `set -e` with `pipefail` must not end on a failing test or `cat` a missing file. `tests/test-uninstall.sh` scenarios 4 to 8 cover it with stub package managers, and `tests/run-linux.sh` checks a real round trip.
- Replace a file that a person changed only after the person says yes, or with `--replace-all` or `--yes`.
- `--yes` (`-y`, `ASSUME_YES=1`) answers every question: a new question must check `ASSUME_YES` first, give the answer of Enter (for a changed file: replace after a backup), and record it with `yes_note TEXT`, which `finish_run` lists. It never skips `sudo`, and an explicit `--keep-existing` wins for files. `tests/test-ui.sh` and `tests/test-idempotent.sh` cover it.
- Do not change system settings beyond the steps of the script. Do not run `sudo` without a need.
- Read the source of a third-party plugin before you add it, and pin one commit.
- If the license of another project does not allow it, do not copy its configuration file.

## Test a change

```bash
tests/test-install.sh
```

```bash
tests/run-macos.sh
```

```bash
tests/run-linux.sh
```

The Linux tests reuse their apt downloads between runs. Add `NO_CACHE=1` to download every package again, for example after a change to a package list. For a login service change, also run `tests/run-systemd.sh`. For a client change, also run `tests/run-client-linux.sh`, which presses real keys in Ghostty. The macOS test uses a temporary home folder and stub commands, so it does not change the account of the person.
