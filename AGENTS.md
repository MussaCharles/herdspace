# herdspace

The human side of Herdr, the terminal multiplexer for coding agents. Herdr runs the agents. herdspace helps a person stay in the loop with them from one terminal: open projects (`hopen`), find (the command palette, quick open, and search), read (the viewer and the Markdown reader), and review (lazygit with delta), set up with one command. These instructions are for every coding agent that works in this repository. Codex and other agents read this file. Claude Code reads `CLAUDE.md`, a link to this file.

## The parts

[The code layout](docs/code-layout.md) says what each module does, and how to add a palette action or a `herdspace` command.

| Path | What it is |
|------|------------|
| `bin/hopen` | The command that opens the projects of a list (`herdspace.toml`, or a VS Code workspace file) in one Herdr session. A short bash file that finds `lib/hopen/`, picks Python 3.11 or later, and starts it. |
| `lib/hopen/` | `hopen` in Python, with only the standard library: one module for each part, for example `main.py`, `lists.py`, `sessions.py`, and `quickopen.py`. `lib/hopen/palette/` holds the command palette, with one file for each group of its actions. The unit tests are in `tests/python/`. The setup installs the package to `~/.local/lib/hopen/`. |
| `bin/herdspace` | The `herdspace` command: `update`, `uninstall`, `editor`, `keys`, `prefix`, `theme`, `color`, and `version`. It holds the help and the dispatch, and loads its modules from `lib/herdspace/`. |
| `lib/herdspace/` | The modules of the `herdspace` command, one file for each command, `common.sh` for the shared helpers, and `herdrconf.sh` for the choices that go into the Herdr configuration (the prefix, the theme, and the accent color). The setup installs them to `~/.local/lib/herdspace/`. |
| `config/templates/` | The pane templates of `hopen`. |
| `bootstrap.sh` | The entry point of the setup. It picks a script in `bootstrap/platforms/` from the role and the system. |
| `bootstrap/lib/` | The shared steps of the setup scripts. `common.sh` holds the shared values and options, and loads `ui.sh`, `files.sh`, `ask.sh`, `run.sh`, and `tools.sh`. |
| `config/` | The configuration files that the setup installs. |
| `install.sh` | Installs only `hopen` from a release. |
| `install.md` | Steps that a coding agent follows to install herdspace for a person. |
| `tools/release.sh` | Builds and publishes a release. |
| `tools/sign-tag.sh` | Makes and checks the signed tag of a release. |
| `tools/wait-release-files.sh` | Waits until the files of a published release download. The Release check runs it. |
| `tests/` | The tests. `docs/testing.md` explains each one. |
| `skills/herdspace/` | The user skill: it teaches an agent to use herdspace on any machine. |
| `.agents/skills/` | The contributor skills: they teach an agent to change this repository. |

## Skills

Read the skill for the part that you change. Each skill is in `.agents/skills/<name>/SKILL.md`. `.claude/skills/` has a symbolic link to each one, so that Claude Code finds them.

If you add a skill, add its link in the same pull request, and add the skill to the table below:

```bash
ln -s ../../.agents/skills/<name> .claude/skills/<name>
```

If you rename or remove a skill, change or remove its link too. `tests/test-skills.sh` fails for a skill with no link, and for a broken link.

| Skill | Use it when you |
|-------|-----------------|
| `herdspace-hopen` | Change `bin/hopen`, a module in `lib/hopen/`, or a template. |
| `herdspace-ci` | Change a workflow, a repository setting, or find the cause of a failed CI job. |
| `herdspace-bootstrap` | Change a setup script, the `herdspace` command, a configuration file, or a pinned version. |
| `herdspace-docs` | Write or change a doc, the README, or a skill. |
| `herdspace-release` | Update the changelog, or make a release. |
| `herdspace-test` | Run the tests on the sandboxes of this machine, or check a published release. |
| `simple-english` | Write any text that a person reads. |

## Rules for every change

- A setup script must be safe to run again. A second run changes nothing.
- A setup script must ask before it replaces a file that a person changed.
- Do not add personal data, host names, private project names, or secrets to a file, a commit, an issue, or a pull request. This repository is public.
- Add or change a test for each change in behavior. Make sure that the test fails without the change.
- Open an issue before you start a fix or a feature, and put `Closes #N` in the description of its pull request, so that the merge closes the issue. A routine pull request whose description says everything, for example a release, a skill review, or a refresh of `bootstrap/known-hashes.tsv`, needs no issue. Follow the common practice of open source projects: an issue must carry a report, a plan, a checklist, or a discussion. After the merge, make sure that the issue is closed.
- Run a test that runs the setup only in a container, or through a `tests/run-*.sh` script, which gives it a temporary home folder. Never run it on your real home folder or against the Herdr server of the person. The `herdspace-test` skill says which test needs which sandbox. Send a manual Herdr command for a sandbox through `tests/sandbox-herdr.sh`: in a Herdr pane, `HERDR_SOCKET_PATH` wins over `HOME`, so `HOME=<sandbox> herdr server stop` stops the server of the person.
- Before you open a pull request, run the tests that the change touches. Put the `RESULT` lines in the description.
- CI runs the tests again for each pull request. Merge only after every CI job passes. `docs/ci.md` explains the jobs.
- If you change a workflow in `.github/workflows/`, follow the security rules in `docs/ci.md`.
- Shell scripts must pass `shellcheck -S warning` with no output.
- Each new command that a person runs at a terminal (a `herdspace` command, a `hopen` option, or a new value of one) gets a command palette action in the same pull request, so that the person can also find it in the palette. The `herdspace-hopen` skill says how to add one. A command that the palette must not run, for example `herdspace uninstall`, needs its reason in the pull request.
- Follow the [docs gate](#the-docs-gate): change the docs and the guides in the same pull request as the code.
- Add each change that a person can see to `CHANGELOG.md`, under `## [Unreleased]`.
- Write the docs in simple English. Follow the `simple-english` skill.
- If the person did not ask for a release, do not run `tools/release.sh --publish`.

## The docs gate

1. A pull request that adds or changes anything that the docs describe (a key, a flag, a command, a palette action, a setting, a default, a file location, an install step, or a behavior) must update the reference page and the guide of its area in `docs/guides/` before it is merged. If the area has no guide, add one and list it in `docs/guides/README.md`. The reviewer, or the agent that merges, checks this and does not merge until the docs match. The `herdspace-docs` skill says how to check.
2. Before a release, check every `CHANGELOG.md` entry since the last release against the docs and the guides. The release waits until they match. `tools/release.sh --preflight` checks the part that a script can check (`tools/check-docs-gate.sh`), and the `herdspace-release` skill lists the manual step.

## Keep the skills current

At the end of each task, before you report that it is done, review the skills:

1. List what you learned in the task that no skill has yet. For example: a mistake that broke something, a quirk of a tool, a rule, a command, or a fact of the code.
2. Find the skill that owns that part, from the table in [Skills](#skills). Add the lesson there, or fix the fact that is no longer true.
3. If no skill covers the part, and the lesson can help in a later task, add a new skill. Link it for Claude Code, and add it to the table.
4. Put the skill change in the same pull request as the task, or in a pull request right after it. Run `tests/test-skills.sh`.

A lesson goes to one skill only. Other skills link to it. Write only public facts: no names of machines, accounts, or private projects.

### Before each release

Before each release, review every skill against the changes since the last tag. The `herdspace-release` skill has the steps.

## Commands

```bash
shellcheck -S warning bin/hopen bin/herdr-update-check bin/herdspace bootstrap.sh bootstrap/lib/*.sh bootstrap/platforms/*.sh tests/*.sh tools/*.sh install.sh
```

```bash
tests/test-install.sh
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
tests/test-ui.sh
```

```bash
tests/test-extras-keys.sh
```

```bash
tests/test-extras-ls.sh
```

```bash
tests/run-prereqs.sh
```

```bash
tests/run-macos.sh
```

```bash
tests/run-linux.sh
```

`tests/run-linux.sh`, `tests/run-systemd.sh`, `tests/run-client-linux.sh`, `tests/run-prereqs.sh`, `tests/capture-media.sh`, and the Linux part of `tests/run-release-check.sh` need Docker. A command that runs for more than two minutes goes in the background, with its output in a log file.

## Pull requests

- Make one change for each branch and pull request.
- Only the owner, or an agent of the owner, can merge. Follow "Merge a pull request" in the `herdspace-ci` skill.
- Write a commit subject in the imperative mood, for example `Add the both command`.
- Follow `.github/CONTRIBUTING.md`.
