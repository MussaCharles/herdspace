---
name: herdspace
description: Use herdspace to open projects in Herdr with hopen, add a project to a list, split a tab with a pane template, see the Herdr integrations of agents, and check or update the setup. Use it for a request to open, add, or arrange projects in Herdr, for hopen or herdspace, for an agent integration in Herdr, or to install or update herdspace.
license: MIT
metadata:
  source: "https://github.com/MussaCharles/herdspace"
---

# Use herdspace

Herdr runs coding agents, and herdspace helps a person stay in the loop with them from one terminal: a command palette, quick open and search, project templates, and lazygit. It has two parts. `hopen` opens the projects of a list in one Herdr session. `bootstrap.sh` sets up a machine. A list is a `herdspace.toml` file in a folder, or a VS Code workspace file. Each list becomes one Herdr session, with the name of the folder or the file.

If `hopen --version` fails, herdspace is not installed. `hopen` needs Python 3.11 or later, which the server setup installs. Follow the agent install steps at `https://raw.githubusercontent.com/MussaCharles/herdspace/main/install.md`.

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
| Show, focus, or hide a read-only project tree on the left, with the git status of each file | `hopen --tree`, or `Cmd+B` (Mac) and `Ctrl+Shift+B` (Linux) in Herdr |
| Use another theme for the viewer, the folder list, the tree, and the reader than the theme of Herdr | `hopen --theme NAME` (`hopen --theme herdr` follows Herdr again) |
| Show or hide the file icons of the tree, the folder list, and quick open, and the icons before the names of the workspaces (a list, a workspace file, one folder) | `hopen --icons on`, `off`, or `auto` |
| Show or hide the path at the top of the viewer, the folder view, and the reader (`src › app › user.py`, with the git state of the file) | `hopen --breadcrumbs on` or `off` |
| Select text in the viewer, and copy it | Drag with the left button (a double click: a word, a triple click: a line). Shift+drag is the selection of the terminal. |
| Go to a symbol (a function, a class, a heading) in the viewer, or show its outline | `gs`, `go`, and `]]`, `[[` for the next symbol of the top level |
| Show the git blame of the chosen line in the viewer, or its commit | `gb` toggles it (kept), `gB` shows the commit of the line |
| Fold the code in the viewer | `za` toggle, `zc` close, `zo` open, `zM` close all, `zR` open all |
| Change how many lines the viewer and the folder view scroll past the end of the file (default 3) | `hopen --scroll-past 5`, `hopen --scroll-past 0` for none |
| Choose the syntax style of the viewer (the colors of the theme, or the look of Neovim with its color scheme and background) | `hopen --syntax-style herdspace` or `neovim` |
| Choose whether the viewer paints its background | `hopen --background auto`, `on`, or `off` |
| Choose how the viewer shows the git changes (backgrounds and deleted lines, backgrounds only, or the strip only) | `hopen --diff full`, `colors`, or `strip`, or `D` in the viewer |
| Copy, select with the mouse, see the git changes, and switch to the source in the Markdown reader | `yy`, `yp`, `yl`, `ys`, `v`, a drag, and `m` in `hopen --read FILE.md`. `m` in `hopen --view FILE.md` shows it rendered. |
| Give one project of a list its own icon in the Herdr sidebar | `icon = "🌐"` in the `[[project]]` of `herdspace.toml`, or `"hopen.icon": { "website": "🌐" }` in the settings of a `.code-workspace` file. `none` shows the name only. |
| See which programs listen on a TCP port, and their projects | `hopen --ports` |
| Read a Markdown file, rendered, with its images and, with mermaid-cli, its Mermaid diagrams. Quick open and the search open a Markdown file in this reader too. | `hopen --read FILE` (`--line N`, `--search TEXT`) |
| View a file of code with syntax colors and its git changes, or list a folder with the git changes of its files | `hopen --view FILE` (`FILE:N`, `--search TEXT`), `hopen --view FOLDER` |

These commands are for the person, in their own terminal. They open a menu or an editor, so do not run them yourself:

| Command | What it does |
|---------|--------------|
| `hopen --open` | Choose a file, a folder, or a workspace (a `herdspace.toml` or a `.code-workspace` file) to open, with the last ones first, like File > Open and Open Recent of VS Code. In Herdr, `Cmd+O` (Mac) or `Alt+Space`, then `Shift+O` (Linux). |
| `hopen --quick-folder` | Choose a folder of the project, and view it in the folder list of the viewer (the default), `cd` there in the current shell, or open a shell there in a new pane on any side or in a new tab. In Herdr, `Cmd+Shift+O` (Mac) or `Ctrl+Shift+O` (Linux). Outside Herdr, it prints the folder. |
| `hopen --quick-open` | Like Quick Open of VS Code. In Herdr, `Cmd+P` (Mac) or `Alt+Space`, then `F` (Linux) opens it. A file of code opens in the viewer (`hopen --view`), and a Markdown file in the reader, in the focused shell or in a new split on the right. A Neovim or Vim that runs in the focused pane gets the file instead. `Ctrl+E` opens the editor of the person instead (see `hopen --edit`). `HOPEN_CODE=editor` still opens each file of code in the editor, and it will go in a later release. The focus moves to the file. |
| `ff`, or `hopen --find` | Choose a file with fzf, and open it in the viewer (the reader for Markdown). |
| `hopen --edit [FILE[:LINE]]` | Open a file in the editor of the person, at the line: `HOPEN_EDITOR` (for herdspace only), then the editor that `herdspace editor COMMAND` saved, then `$VISUAL`, then `$EDITOR`, then `nano` or `vi`. With no file, it lists the files of the folder first. The palette has the action "Files: Edit a file in your editor". |
| `fif TEXT`, or `hopen --grep TEXT` | Search the files, and open a result at its line. From the palette in Herdr, the result opens like quick open. |
| `hopen --find --with-ignored FOLDER`, or `hopen --grep TEXT --with-ignored FOLDER` | Search only FOLDER, with the files that `.gitignore` names, but not `node_modules`, `.venv`, and other folders of dependencies. The palette action "Files: Choose folders, and search them with the ignored files" does the same. |
| `hopen --palette` | A menu of every action, in groups like the command palette of VS Code. The groups are projects, tasks, files, git, agents and their Herdr integrations, layout, tabs, sessions, ports, Docker, the system, herdspace, Herdr, and help. The Docker group (when `docker` is installed) and the System group (disk, memory, CPU, users, uptime, and the GPU with `nvidia-smi`) only read. In Herdr, `Cmd+Shift+P` (Mac) or `Ctrl+Shift+P` (Linux) opens it. Each action shows its key or its command at the right. After a result in the popup, Enter closes it, and Esc goes back to the palette. Each action that opens a file, a folder, or a program (btop, lazygit, the editor, an agent) asks where it opens: a new pane on any side, a new tab, or for some actions the popup. The place of the last time comes first. In place of Enter, `Ctrl+V` opens it on the right, `Alt+V` on the left, `Ctrl+S` below, `Alt+S` above, and `Ctrl+T` in a new tab, with no question. A person runs it. An agent uses the commands of each action. |

`ff` and `fif` load only in an interactive zsh. A person who comes from VS Code can read the VS Code guide: `https://github.com/MussaCharles/herdspace/blob/main/docs/vscode.md`. The keys and commands for each task are in the documentation index: `https://github.com/MussaCharles/herdspace/blob/main/docs/README.md`.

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

The client setup prepares the machine that the person uses: Ghostty, its keys, and the shell. It installs no Herdr there, and it does not connect to a server. The server setup installs Herdr, `hopen`, and lazygit, and it runs on the server itself. It installs no editor: the viewer reads, and the editor of the person edits (`herdspace editor` shows and chooses it). Older releases installed Neovim. The update removes what they installed (`herdspace remove neovim` does it by hand, `--keep-neovim` keeps it), and never touches a Neovim or an `~/.config/nvim` of the person.

On a server machine, a client machine, or one machine as both, `--check` reports what is done and what is missing. It changes nothing in the setup. From `curl`, it only downloads the release files first. If an item is not done, it exits with status 1:

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/bootstrap.sh | bash -s -- server --check
```

Use `client` or `both` in place of `server`, for the role of the machine. The client setup needs no server name: an old `--server NAME` is accepted and ignored. If the person does not want the editor keys of herdspace, add `--keep-terminal-keys` to a client or `both` run. The setup saves the choice. Show the person the output of `--check` first, and ask before an update.

To update a machine that has herdspace 0.8.0 or later, run `herdspace update`. It runs the setup of the latest release with the role and the options of the last setup. Add an option after `update` for one run, for example `herdspace update --keep-existing`. If the latest release is already installed, it changes nothing. To run the setup again anyway, add `--force`. To go back to an older release after a bad update, run `herdspace update --version <tag>`, for example `herdspace update --version 0.9.0`. The tag has no `v` in front. Tell the person that the setup leaves out each saved option that the older release does not know. To see the installed and the latest version, run `herdspace --version`. On an older version, run the `curl` command above with no `--check`.

`--yes` (or `-y`) answers every question of the setup with no prompt: a file that the person changed gets the herdspace version after a backup, and the summary lists each answer. Use it only when the person asks for no questions. If a setup stopped before its end, run the same command again: the next run cleans up and finishes. `--check` lists a stopped setup.

To remove herdspace, run `herdspace uninstall --check` first. It lists what the uninstall changes, and it changes nothing. Then run `herdspace uninstall`. It asks once. With no terminal, add `--yes`, and only after the person asks for the uninstall. It removes the files that the setup wrote and no person changed, and the marked blocks of herdspace. For a setup from 0.30.0 or later, it also puts back the files that the setup replaced and the login shell. It removes the packages that the setup added only with `--remove-packages` or a yes at its question, so never add that flag unless the person asks. It never removes a project, a Herdr session, or Herdr.

To update only `hopen`:

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/install.sh | bash
```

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
