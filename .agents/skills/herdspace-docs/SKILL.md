---
name: herdspace-docs
description: Write or change the herdspace docs, the README, install.md, a skill (including its reference files), or the screenshots and videos. Use when you add a guide, change a sentence that a person reads, add a link, review the skills, or record media again.
---

# Write the docs

The docs are for a person who does not know Herdr or herdspace. Write each sentence so that the person understands it on one read.

If you add, move, or split a module in `lib/` or `bootstrap/lib/`, update the tables of `docs/code-layout.md` in the same pull request.

## The task guides, and the docs gate

`docs/guides/` has one guide for each feature area, named `<area>.md`, and the index `docs/guides/README.md`. A guide walks one job from start to end: what the feature is for, the steps with the keys for a Mac and for Linux and the palette action, one image from `docs/media/`, and "Go further" links to the reference sections. A guide teaches the path and links the facts. It never copies a key table or a long rule, so a fact stays in one place. Check each key, flag, palette label, and default against the code (`lib/hopen/`, `config/herdr/config.toml`, `lib/herdspace/`, `bin/`).

A guide must be short and direct, about 40 to 80 lines, so that it fits on one screen. Its shape is: a title "Working with ...", one goal line, numbered steps with one instruction each (20 words at most), at most one image, and a "Go further" list of links. No background paragraph, no repeated fact, and no tour of features. If a guide grows past 80 lines, split it, or move the detail to the reference page. Write it in Plain mode of the `simple-english` skill, and run its document self-check before you commit.

The rule is in the [docs gate](../../../AGENTS.md#the-docs-gate) of `AGENTS.md`. To apply it:

1. List what the pull request changes that a person sees: a key, a flag, a command, a palette action, a setting, a default, a file location, an install step, or a behavior.
2. For each one, search the docs for it (`grep -rn`), and fix the reference page and the guide of its area. If the area has no guide, add one, and list it in `docs/guides/README.md`.
3. Run `tests/test-guides.sh` and `tests/test-links.sh`. A user skill (`skills/herdspace/SKILL.md`) names each guide, so add a new guide there too.
4. When you review or merge a pull request, do the same search, and do not merge until the docs match.

## Language

Follow the `simple-english` skill for every doc. These rules matter most here:

- Short sentences, active voice, and simple tenses.
- Put a condition before the command: "If the check fails, run it again."
- Use `can`, `must`, and `will`. Do not use `should`, `may`, `might`, or `could`.
- No contractions, no semicolons, and no em-dashes.
- Use one word for one meaning in all docs. For example, "machine" and not "computer".

## Words of this project

| Word | Meaning |
|------|---------|
| server machine | The machine that runs Herdr, the projects, and the agents. |
| client machine | The machine that the person uses. It connects to the server machine with SSH. |
| one machine as both | One machine that is the server machine and the client machine. |
| SSH name | A short name for a server in `~/.ssh/config`, for example `my-server`. |
| list | The file of projects that `hopen` reads: `herdspace.toml` first, and a VS Code workspace file for people who come from VS Code. The example list of the docs is `my-projects`. Do not use `work`, which reads as an ordinary word, or a name with `workspace`, which is one project in Herdr. |
| Herdr | The terminal program `herdr`, from `curl -fsSL https://herdr.dev/install.sh \| sh` or `brew install herdr`. The Herdr website calls it Herdr TUI, and its docs are at `https://herdr.dev/tui`. The first page of herdr.dev is about the Herdr App, a different program on top of herdr-core (`hc`), which `hopen` cannot use. They do not share agents. Say which one you mean. Issue #241 keeps the record of the three products. |
| setup | The script `bootstrap.sh`. Name it in each place where a person runs it. `hopen` is the second part, and the server setup installs it. |

Define each of these at its first use in a doc, before you use it.

## Links

- Link text is a name, not a file name: `[setup guide](docs/setup.md)`, not `[setup.md](docs/setup.md)`. The target keeps `.md`, because GitHub needs it.
- Link to the section that answers the question: `docs/setup.md#one-machine-as-server-and-client`.
- The `curl` commands use `https://github.com/MussaCharles/herdspace/releases/latest/download/`. Do not put a fixed tag in a doc.
- The agent prompts read `install.md` from `main`.
- `CHANGELOG.md` text goes to the release page, where a relative link does not work. In the changelog, name a file as text, for example `docs/hopen.md`.

## Structure

- Each guide starts with a `Scope:` line that says what the guide covers.
- Commands go in their own code block, one command for each block. Explanations go in the text.
- A list is for three or more items. A table is for items with the same fields.
- A fix lives in one doc. Other docs link to it.
- If you add a reference page, add it to the documentation index, `docs/README.md`. A task guide goes in `docs/guides/` instead (see above).
- The keys and commands live on task pages: `docs/navigation.md`, `docs/layout.md`, `docs/files.md` (quick open, the viewer, the tree, Open, and the editor), `docs/git.md`, `docs/sessions.md`, and `docs/agents.md`. The look settings (theme, mode, icons, syntax style) live in `docs/look.md`, and the keys that the setup changes live in `docs/keyboard-shortcuts.md`. Each one starts with links to the documentation index, the cheat sheet, and the words. Put a new key or command on the page of its task. The cheat sheet keeps only the daily commands, the words, the direct keys, the palette, the configuration, and the problems, with a "By task" table.
- The README starts with the tagline "Stay in the loop with your coding agents: open, find, read, and review, from one terminal.", the workspace video, the links to the docs, and a table with one tile for each of Open, Find, Read, and Review. herdspace is the human side of Herdr: Herdr runs the agents. Name a Herdr part, such as the Goto picker, as a Herdr part. Use the same description in `AGENTS.md`, `install.md`, `docs/setup.md`, `docs/README.md`, and the user skill, and in the GitHub description. After the tiles come the quick start, the projects, the templates, "Find your way in Herdr", and "Commands". Keep the important parts near the top. `tests/run-release-check.sh` reads the install commands from the `###` sections of the quick start, so keep those headings.
- The community files are in `.github/`: `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`, and `SECURITY.md`. GitHub reads that folder first. A link in them starts with `/`, from the root of the repository, for example `[Testing](/docs/testing.md)`. GitHub also shows `CONTRIBUTING.md` on the Contributing tab of the repository, and that tab reads a relative link such as `../AGENTS.md` from the wrong folder. A link that starts with `/` works on both pages. `LICENSE`, `README.md`, `CHANGELOG.md`, `AGENTS.md`, and `install.md` stay in the root folder.

## Write a skill

A skill is for an agent, and a person can read it too, so write it in the same plain English. Keep `SKILL.md` short (the test fails at 500 lines, and the goal is about 120). Put long detail in a file of `references/` next to it, and link it from `SKILL.md` with a table or a sentence that says when to read it. A reference file needs no frontmatter. The `description` says what the skill does and when to use it: name the files or the tasks that make an agent pick it. A lesson lives in one skill, and the others link to it. Write facts that stay true: no machine names, no accounts, no private projects, and no dates of a bug that a test already guards. When a feature goes away, remove its steps from the skills, and keep only the path that removes it from an old setup.

## Add a skill

1. Put a contributor skill in `.agents/skills/<name>/SKILL.md`, and the user skill in `skills/<name>/SKILL.md`.
2. Link each contributor skill for Claude Code, in the same pull request:

   ```bash
   ln -s ../../.agents/skills/<name> .claude/skills/<name>
   ```

3. Add the skill to the table of skills in `AGENTS.md`.
4. Run `tests/test-skills.sh`. It fails for a missing link, a broken link, a link to a missing reference file, or a skill that `AGENTS.md` does not list.

If you rename or remove a skill, change or remove its link too.

## Changes that the maintainer asks for

For a wording change that the maintainer asks for, show a preview of the new text first. Change the file only after the maintainer approves it.

## Screenshots and videos

The scripts that record `docs/media` run real Ghostty in containers. [media.md](references/media.md) lists each script, and the rules for the images: the README grid, the speed of the videos, the pull request screenshots, and what must never show in one. A pull request that changes something a person sees has screenshots in its description.

## Make sure that it works

1. Run `tests/test-links.sh`. It checks each relative link and anchor, and the `/` rule of the community files.
2. Make sure that each new external link opens.
3. Make sure that a new `curl` command runs.
