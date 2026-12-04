---
name: herdspace-docs
description: Write or change the herdspace docs, the README, install.md, a skill, or the screenshots and videos. Use when you add a guide, change a sentence that a person reads, add a link, or record media again.
---

# Write the docs

The docs are for a person who does not know Herdr or herdspace. Write each sentence so that the person understands it on one read.

If you add, move, or split a module in `lib/` or `bootstrap/lib/`, update the tables of `docs/code-layout.md` in the same pull request.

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
- If you add a guide, add it to the documentation index, `docs/README.md`.
- The keys and commands live on task pages: `docs/navigation.md`, `docs/layout.md`, `docs/files.md`, `docs/git.md`, `docs/sessions.md`, and `docs/agents.md`. Each one starts with links to the documentation index, the cheat sheet, and the words. Put a new key or command on the page of its task. The cheat sheet keeps only the daily commands, the words, the direct keys, the palette, the configuration, and the problems, with a "By task" table.
- The README starts with the tagline "Stay in the loop with your coding agents: open, find, read, and review, from one terminal.", the workspace video, the links to the docs, and a table with one tile for each of Open, Find, Read, and Review. herdspace is the human side of Herdr: Herdr runs the agents. Name a Herdr part, such as the Goto picker, as a Herdr part. Use the same description in `AGENTS.md`, `install.md`, `docs/setup.md`, `docs/README.md`, and the user skill, and in the GitHub description. After the tiles come the quick start, the projects, the templates, "Find your way in Herdr", and "Commands". Keep the important parts near the top. `tests/run-release-check.sh` reads the install commands from the `###` sections of the quick start, so keep those headings.
- The community files are in `.github/`: `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`, and `SECURITY.md`. GitHub reads that folder first. A link in them starts with `/`, from the root of the repository, for example `[Testing](/docs/testing.md)`. GitHub also shows `CONTRIBUTING.md` on the Contributing tab of the repository, and that tab reads a relative link such as `../AGENTS.md` from the wrong folder. A link that starts with `/` works on both pages. `LICENSE`, `README.md`, `CHANGELOG.md`, `AGENTS.md`, and `install.md` stay in the root folder.

## Add a skill

1. Put a contributor skill in `.agents/skills/<name>/SKILL.md`, and the user skill in `skills/<name>/SKILL.md`.
2. Link each contributor skill for Claude Code, in the same pull request:

   ```bash
   ln -s ../../.agents/skills/<name> .claude/skills/<name>
   ```

3. Add the skill to the table of skills in `AGENTS.md`.
4. Run `tests/test-skills.sh`. It fails for a missing link, a broken link, or a skill that `AGENTS.md` does not list.

If you rename or remove a skill, change or remove its link too.

## Changes that the maintainer asks for

For a wording change that the maintainer asks for, show a preview of the new text first. Change the file only after the maintainer approves it.

## Screenshots and videos

`tests/capture-media.sh` records the images and videos in `docs/media` with real Ghostty and real key presses. For the Docker group, the script starts a throwaway `docker:dind` container, copies its `docker` command to the server, and points a docker context at it, so the screenshots show only sample containers (web, api, db, cache, and two jobs), never the containers of your machine. It also adds lazydocker, btop, and ncdu with `herdspace add`, and starts two programs that listen on a port. `palette_shot QUERY NAME KEYS` takes a screenshot of a palette result. The server container has the host name `my-server`, so no random id shows in the title. The README shows a 3x3 grid of screenshots in an HTML table: keep 9 images, one for each main feature, and give each a short caption. The other screenshots stay in the guides. The grid shows features, not templates. The screenshots of the templates are only in `docs/templates.md`, and the README links to that page. The screenshots of Neovim and lazygit come from `tests/run-client-linux.sh`, in `tests/.work/shots`. Run it with `FULL=1`, so that the language tools are installed first. Without them, Neovim installs them at the first start, and its notifications cover the editor in the screenshot. The files go to `tests/.work/media`. Before you copy a file to `docs/media`, look at it. The GIF files play 3 times faster than the recording, and `SPEED` changes it. The workspace video of the README plays at 1.5 times. A screenshot with no Ghostty window fails at once. Before, `import` with no window id waited for a mouse click, and the script stopped for an hour. Run the script in the background and watch its output, so that a stop shows. `tests/shot-reader.sh` takes the screenshots of `hopen --read` in a Herdr pane. `docs/media/reader.png` comes from `reader-readme-page.png`, `reader-contents.png` from `reader-guide.png`, and `reader-search.png` from `reader-search.png`. `WIDE=1 tests/shot-reader.sh` opens a window 300 cells wide, and `reader-wide.png` comes from its `reader-wide-search.png`. `tests/shot-viewer.sh` takes the screenshots of `hopen --view` on a sample repository in the server container. From a git worktree, the scripts run from a clone in a temporary folder, and the shots stay in that clone: the script prints its path. A pull request that changes something a person sees has screenshots in its description. Host them on the branch `pr-media` (an orphan branch, not in the history of main), in a folder for the feature, and link them by their raw URL. Take them only in the containers, with sample files, and look at each one before you attach it: no real home path, host name, user name, session name, or private repository.

## Make sure that it works

1. Run `tests/test-links.sh`. It checks each relative link and anchor, and the `/` rule of the community files.
2. Make sure that each new external link opens.
3. Make sure that a new `curl` command runs.
