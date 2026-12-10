---
name: herdspace
description: Use herdspace, the human side of Herdr: open projects with hopen, add a project to a list, split a tab with a pane template, read and find files (the code viewer, the Markdown reader, the project tree, quick open, search, the command palette), choose the editor, change the look of the viewer, see the Herdr integrations of agents, and check, update, or remove the setup and an old Neovim. Use it for a request to open, add, or arrange projects in Herdr, to read or find a file in a pane, for hopen or herdspace, or to install, update, or remove herdspace.
license: MIT
metadata:
  source: "https://github.com/MussaCharles/herdspace"
---

# Use herdspace

Herdr runs coding agents, and herdspace helps a person stay in the loop with them from one terminal: open (`hopen`, the Open picker, templates), find (the command palette, quick open, and search), read (the code viewer, the project tree, and the Markdown reader), and review (lazygit with delta). It has two parts. `hopen` opens the projects of a list in one Herdr session. `bootstrap.sh` sets up a machine. A list is a `herdspace.toml` file in a folder, or a VS Code workspace file. Each list becomes one Herdr session, with the name of the folder or the file.

If `hopen --version` fails, herdspace is not installed. `hopen` needs Python 3.11 or later, which the server setup installs. Follow the agent install steps at `https://raw.githubusercontent.com/MussaCharles/herdspace/main/install.md`.

## Answer a how-to question

When a person asks how to do something, read the task guide first and answer from it. The guides are in `https://github.com/MussaCharles/herdspace/blob/main/docs/guides/README.md`, in a clone at `docs/guides/`. Each guide links the reference page for the details.

| The question is about | Guide |
|-----------------------|-------|
| Opening the tree of a folder, moving in it, opening files from it, the branch changes | `folders.md` |
| Reading a file of code: search, symbols, folds, blame, git colors, copy | `viewer.md` |
| Reading Markdown | `markdown.md` |
| Opening a folder, a list, or a workspace file, and the Open action | `workspaces.md` |
| Panes, tabs, and templates | `panes.md` |
| Leaving and returning, SSH, stopping | `sessions.md` |
| Starting agents and seeing their state | `agents.md` |
| lazygit, reviewing changes, worktrees | `git.md` |
| The palette, quick open, search | `palette.md` |
| Editing a file in the editor of the person | `editor.md` |
| Mode, theme, accent color, syntax style | `themes.md` |
| lazydocker, btop, ncdu, the GPU view | `tools.md` |
| Updating or removing herdspace | `updating.md` |

## Open projects

| The person wants to | Run |
|---------------------|-----|
| Open the projects of the list `my-projects` | `hopen my-projects --no-attach` |
| Open one folder, with no list | `hopen ~/code/api --no-attach` |
| Open every list | `hopen --all` |
| See every list and its state | `hopen --list` |
| Open new projects with a template | `hopen my-projects --template code --no-attach` |
| See every template | `hopen --templates` |
| See the tasks of the project of the current folder | `hopen --task </dev/null` |
| Run a task of the project | `hopen --task test`. In a Herdr pane, the task opens a new pane. Outside Herdr, it runs in the current terminal. |
| Show or hide a terminal below the editor, like `Cmd+J` in VS Code | `hopen --terminal`, or `Cmd+J` (Mac) and `Ctrl+Shift+J` (Linux) in Herdr |
| Give one project of a list its own icon in the Herdr sidebar | `icon = "🌐"` in the `[[project]]` of `herdspace.toml`, or `"hopen.icon": { "website": "🌐" }` in the settings of a `.code-workspace` file. `none` shows the name only. |
| See which programs listen on a TCP port, and their projects | `hopen --ports` |

Each project that `hopen` opens gets an icon before its name in the Herdr sidebar: one for a project of a `herdspace.toml`, one for a project of a VS Code workspace file, and one for a single folder. `hopen --icons on`, `off`, or `auto` shows or hides the workspace icons and the file icons.

## Read, find, and look at files

Reading is not editing. The viewer is the default reader: every way to open a file of code (quick open, the search, the project tree, the palette, `hopen --find`, and `hopen --grep`) shows it in the viewer, with syntax colors, line numbers, and the git changes. A Markdown file opens in the reader, rendered. The editor of the person edits: press `e` in the viewer, or `Ctrl+E` in quick open, to open it at the line. A Neovim or Vim that already runs in the focused pane gets the file instead. `HOPEN_CODE=editor` still opens each file of code in the editor, and it will go in a later release.

These commands only read, so an agent can run them in a pane of the person:

| The person wants to | Run |
|---------------------|-----|
| View a file of code, or list a folder with the git changes of its files | `hopen --view FILE` (`FILE:N`, `--search TEXT`), `hopen --view FOLDER` |
| Read a Markdown file, rendered, with its images and, with mermaid-cli, its Mermaid diagrams | `hopen --read FILE` (`--line N`, `--search TEXT`) |
| Show, focus, or hide a read-only project tree on the left, with the git status of each file | `hopen --tree`, or `Cmd+B` (Mac) and `Ctrl+Shift+B` (Linux) in Herdr |

The keys of each screen are in [references/viewer-keys.md](references/viewer-keys.md): search, go to a line, symbols and the outline, folding, blame, the git changes, copy and select, the tree, and the reader. `F1` or `g?` in the viewer shows the same keys.

The look of these screens has one setting for each choice, and the palette has an action for each one (the Layout group):

| The person wants to | Run |
|---------------------|-----|
| Use another theme than the theme of Herdr | `hopen --theme NAME` (`hopen --theme herdr` follows Herdr again) |
| Choose the syntax style of the viewer (the colors of the theme, the look of Neovim with its color scheme, or the look of lazygit with a frame around each pane) | `hopen --syntax-style herdspace`, `neovim`, or `lazygit` |
| Choose whether the viewer paints its background | `hopen --background auto`, `on`, or `off` |
| Choose how the viewer shows the git changes (backgrounds and deleted lines, backgrounds only, or the strip only) | `hopen --diff full`, `colors`, or `strip`, or `D` in the viewer |
| Show or hide the path at the top of the viewer, the folder view, and the reader | `hopen --breadcrumbs on` or `off` |
| Make the project tree follow the file of the viewer, or not (default on) | `hopen --auto-reveal on` or `off` |
| Change how many lines the viewer scrolls past the end of the file (default 3) | `hopen --scroll-past 5`, `hopen --scroll-past 0` for none |

The light or dark mode, the Herdr theme, and the accent color have their own commands: see "Change the prefix key, the theme, or the accent color" below.

## Commands that open a menu

These commands are for the person, in their own terminal. They open a menu or an editor, so do not run them yourself:

| Command | What it does |
|---------|--------------|
| `hopen --open` | Choose a file, a folder, or a workspace (a `herdspace.toml` or a `.code-workspace` file) to open, with the last ones first, like File > Open and Open Recent of VS Code. In Herdr, `Cmd+O` (Mac) or `Alt+Space`, then `Shift+O` (Linux). |
| `hopen --quick-open` | Like Quick Open of VS Code. In Herdr, `Cmd+P` (Mac) or `Alt+Space`, then `F` (Linux). A file of code opens in the viewer, and a Markdown file in the reader, in the focused shell or in a new split on the right. `Ctrl+E` opens the editor instead. `Ctrl+V`, `Alt+V`, `Ctrl+S`, `Alt+S`, and `Ctrl+T` choose the right, the left, below, above, or a new tab. |
| `hopen --quick-folder` | Choose a folder of the project, and view it in the folder list of the viewer (the default), `cd` there in the current shell, or open a shell there in a new pane on any side or in a new tab. In Herdr, `Cmd+Shift+O` (Mac) or `Ctrl+Shift+O` (Linux). Outside Herdr, it prints the folder. |
| `ff`, or `hopen --find` | Choose a file with fzf, and open it in the viewer (the reader for Markdown). |
| `fif TEXT`, or `hopen --grep TEXT` | Search the files, and open a result at its line. |
| `hopen --find --with-ignored FOLDER`, or `hopen --grep TEXT --with-ignored FOLDER` | Search only FOLDER, with the files that `.gitignore` names, but not `node_modules`, `.venv`, and other folders of dependencies. |
| `hopen --edit [FILE[:LINE]]` | Open a file in the editor of the person, at the line. With no file, it lists the files of the folder first. See "Choose the editor" below. |
| `hopen --palette` | The command palette, like the one of VS Code: a menu of every action in groups (projects, tasks, files, git, agents, layout, tabs, sessions, ports, Docker, the system, herdspace, Herdr, and help). In Herdr, `Cmd+Shift+P` (Mac) or `Ctrl+Shift+P` (Linux). Each action shows its key or its command at the right. An action that opens a file, a folder, or a program asks where it opens: a new pane on any side, a new tab, or for some actions the popup. The place of the last time comes first. A person runs it. An agent uses the commands of each action. |

`ff` and `fif` load only in an interactive zsh. A person who comes from VS Code can read the VS Code guide: `https://github.com/MussaCharles/herdspace/blob/main/docs/vscode.md`. The keys and commands for each task are in the documentation index: `https://github.com/MussaCharles/herdspace/blob/main/docs/README.md`.

## Choose the editor

herdspace installs no editor. To change a file, it opens the editor of the person: `HOPEN_EDITOR` (for herdspace only), then the choice that `herdspace editor COMMAND` saved, then `$VISUAL`, then `$EDITOR`, then `nano`, or `vi` when there is no `nano`. `nvim`, `vim`, `vi`, and `nano` get the line number. `herdspace editor` shows the editor and where it comes from, `herdspace editor COMMAND` chooses one for herdspace only (it never changes `$EDITOR` of the shell), and `herdspace editor default` forgets the choice. The palette has the action "herdspace: Choose the editor that herdspace opens for editing".

When you run `hopen` yourself, add `--no-attach`. You cannot use the session. Tell the person to attach in their own terminal:

```bash
hopen my-projects
```

`hopen` is safe to run again. It starts a stopped session, adds only the folders that have no workspace, and closes nothing.

## Add a project to a list

1. Find the list file with `hopen --list`. A list is at `~/<name>/herdspace.toml`, or, as a VS Code workspace file, at `~/<name>.code-workspace` or `~/<name>/<name>.code-workspace`.
2. Before you change the file, ask the person.
3. In a `herdspace.toml` list, add a `[[project]]` table with `name` and `path`. In a VS Code workspace file, add one entry to `folders`, for example `{ "name": "api", "path": "./code/api" }`. A path is relative to the folder of the list file. Keep the comments and the other entries. The settings for a start command, environment values, and extra tabs are in the hopen guide: `https://github.com/MussaCharles/herdspace/blob/main/docs/hopen.md`.
4. Run `hopen <name> --no-attach`. It adds a workspace only for the new folder.

## Split a tab with a template

`hopen --apply grid` splits the current tab with the `grid` template. It works only inside Herdr, in a tab that has only one pane. The templates are in `~/.config/hopen/templates`. Each line of a template file is one pane: `NAME FROM DIRECTION SIZE COMMAND`.

## Agents and their Herdr integrations

herdspace never installs or updates an agent program. The person installs each agent. The server setup adds the Herdr integration and the Herdr skill for each agent that it finds. To find an agent, the setup looks for a command of the agent on the `PATH`, for example `claude`, `codex`, or `cursor-agent`. The folder where the agent keeps its files must exist too. The agent makes that folder at its first start. Herdr supports 18 integrations. Gemini CLI has none: Herdr shows its state from the screen only.

| The person wants to | Run |
|---------------------|-----|
| See the integrations | `herdr integration status` |
| Add the integration of one agent | `herdr integration install NAME`, for example `herdr integration install codex`. Ask the person first, because it changes the files of the agent. |
| Add the integrations of all agents found | Run the server setup again, as in the next section. |

The list of agents, commands, and folders is in `https://github.com/MussaCharles/herdspace/blob/main/docs/agents.md#agent-programs-and-integrations`.

## Check or update the setup

The client setup prepares the machine that the person uses: Ghostty, its keys, and the shell. It installs no Herdr there, and it does not connect to a server. The server setup installs Herdr, `hopen`, and lazygit, and it runs on the server itself. It installs no editor and no Neovim.

On a server machine, a client machine, or one machine as both, `--check` reports what is done and what is missing. It changes nothing in the setup. From `curl`, it only downloads the release files first. If an item is not done, it exits with status 1:

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/bootstrap.sh | bash -s -- server --check
```

Use `client` or `both` in place of `server`, for the role of the machine. The client setup needs no server name: an old `--server NAME` is accepted and ignored. If the person wants to keep the keys of their own terminal, add `--keep-terminal-keys` to a client or `both` run. The setup saves the choice. Show the person the output of `--check` first, and ask before an update.

To update a machine that has herdspace 0.8.0 or later, run `herdspace update`. It runs the setup of the latest release with the role and the options of the last setup. Add an option after `update` for one run, for example `herdspace update --keep-existing`. If the latest release is already installed, it changes nothing. To run the setup again anyway, add `--force`. To go back to an older release after a bad update, run `herdspace update --version <tag>`, for example `herdspace update --version 0.9.0`. The tag has no `v` in front. Tell the person that the setup leaves out each saved option that the older release does not know. To see the installed and the latest version, run `herdspace --version`. On an older version, run the `curl` command above with no `--check`.

`--yes` (or `-y`) answers every question of the setup with no prompt: a file that the person changed gets the herdspace version after a backup, and the summary lists each answer. Use it only when the person asks for no questions. If a setup stopped before its end, run the same command again: the next run cleans up and finishes. `--check` lists a stopped setup.

To update only `hopen`:

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/install.sh | bash
```

## Update or remove an old Neovim

herdspace 0.31.0 and older installed Neovim with LazyVim, its plugins, the language tools of Mason, and the parsers of Tree-sitter. Since 0.32.0, the viewer reads files and the editor of the person edits, so herdspace installs none of them. `herdspace update` removes what an older release installed, and says so first. To do it by hand, run `herdspace remove neovim`. It removes only what the manifest says herdspace installed: the program (or its Homebrew formula), `~/.config/herdspace-nvim`, and the plugins, tools, parsers, and caches of that configuration. A configuration file that the person changed gets a backup first. A Neovim that the person or the system installed, and `~/.config/nvim`, stay. To keep the old Neovim, add `--keep-neovim` to a setup run, and `herdspace update --keep-neovim` keeps it on an update. The command `herdspace editor reader` or `normal` works only while that old Neovim is installed.

## Remove herdspace

To remove herdspace, run `herdspace uninstall --check` first. It lists what the uninstall changes, and it changes nothing. Then run `herdspace uninstall`. It asks once. With no terminal, add `--yes`, and only after the person asks for the uninstall. It removes the files that the setup wrote and no person changed, and the marked blocks of herdspace. For a setup from 0.30.0 or later, it also puts back the files that the setup replaced and the login shell. It removes the packages that the setup added only with `--remove-packages` or a yes at its question, so never add that flag unless the person asks. It never removes a project, a Herdr session, or Herdr.

## Change the prefix key, the theme, or the accent color

On a server, `herdspace prefix KEY` changes the prefix key of Herdr, for example `herdspace prefix ctrl+a`. `herdspace mode auto|light|dark` chooses the light or dark mode: `auto` follows the light or dark mode of the computer of the person. `herdspace theme NAME` changes the Herdr theme of a mode: a light theme is the theme of the light mode, and a dark theme the theme of the dark mode. `herdspace color NAME` changes the accent color, the color of the headers. theme and color take `random` and `default` too, and each command shows the current value with no argument. The palette has the same four actions in the herdspace group. Do not edit these values in `~/.config/herdr/config.toml` by hand: the commands save the choice, so that an update keeps it and asks no question.

## Optional tools

On a server, `herdspace add` lists the optional tools: lazydocker, a terminal UI for Docker, btop, a live view of the machine, ncdu, an interactive view of disk use, and mermaid-cli, which lets `hopen --read` draw Mermaid diagrams. mermaid-cli takes about 800 MB with its Chromium, and on Linux it can ask to install the system packages of Chromium. `herdspace add NAME` adds one, and `herdspace remove NAME` removes one that herdspace added. Add a tool only when the person asks for it. A tool that the person installed is theirs: herdspace does not change it. If that copy is too old for the palette (ncdu older than 2.5), `herdspace add ncdu` adds a new copy to `~/.local/bin` for the person only, and the old copy stays. `herdspace update` keeps the added tools current.

## Rules

- Do not stop the Herdr server, and do not close a workspace, a tab, or a pane of the person.
- Before you change a list file or a template, ask the person.
- A list can run commands and set environment values. With no terminal, `hopen` uses them only with `--trust`. Show the person the entries of the list that run commands or set values. In a `herdspace.toml` list, they are `on_open`, `tabs`, `tasks`, `env`, and `env_file`. In a VS Code workspace file, they are `hopen.onOpen`, `hopen.tabs`, `hopen.tasks`, `hopen.env`, and `hopen.envFile`. Add `--trust` only after the person agrees. Do not print the values of an env file, because they can be secrets.
- If a command asks for a password, stop. Give the command to the person to run in their own terminal.
- Do not print the contents of `~/.ssh` or of another secret file.
