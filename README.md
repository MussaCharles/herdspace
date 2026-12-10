# herdspace

Stay in the loop with your coding agents: open, find, read, and review, from one terminal.

![Open the command palette, quick open a file in the viewer, and go to another project](docs/media/workspace.gif)

[Herdr](https://herdr.dev) runs your agents, and it keeps them running after you disconnect. herdspace is your side. It sets up Herdr and the tools around it with one command, so that you follow the agents and steer them in the same terminal, with no second app.

[Documentation index](docs/README.md) · [Setup guide](docs/setup.md) · [Cheat sheet](docs/cheat-sheet.md) · [Task guides](docs/guides/README.md) · [Keys by task](docs/cheat-sheet.md#by-task) · [Changelog](CHANGELOG.md)

## What you get

<table>
  <tr>
    <td align="center" width="33%"><a href="docs/media/palette.png"><img src="docs/media/palette.png" alt="The command palette: every action in groups"></a><br><sub>The command palette: every action in groups</sub></td>
    <td align="center" width="33%"><a href="docs/media/quick-open.png"><img src="docs/media/quick-open.png" alt="Quick open: find a file, with a preview"></a><br><sub>Quick open: find a file, with a preview</sub></td>
    <td align="center" width="33%"><a href="docs/media/search.png"><img src="docs/media/search.png" alt="Search the text of the files"></a><br><sub>Search the text of the files</sub></td>
  </tr>
  <tr>
    <td align="center" width="33%"><a href="docs/media/reader.png"><img src="docs/media/reader.png" alt="The Markdown reader: the images of a README in a grid"></a><br><sub>The Markdown reader: the images of a README in a grid</sub></td>
    <td align="center" width="33%"><a href="docs/media/reader-contents.png"><img src="docs/media/reader-contents.png" alt="The Markdown reader: the contents on the left"></a><br><sub>The Markdown reader: the contents on the left</sub></td>
    <td align="center" width="33%"><a href="docs/media/viewer.png"><img src="docs/media/viewer.png" alt="The code viewer: the git changes as colors"></a><br><sub>The code viewer: the git changes as colors</sub></td>
  </tr>
  <tr>
    <td align="center" width="33%"><a href="docs/media/lazygit.png"><img src="docs/media/lazygit.png" alt="lazygit with delta: what an agent changed"></a><br><sub>lazygit with delta: what an agent changed</sub></td>
    <td align="center" width="33%"><a href="docs/media/docker-containers.png"><img src="docs/media/docker-containers.png" alt="Docker: the containers, colored by state"></a><br><sub>Docker: the containers, colored by state</sub></td>
    <td align="center" width="33%"><a href="docs/media/btop.png"><img src="docs/media/btop.png" alt="btop: a live view of the machine"></a><br><sub>btop: a live view of the machine</sub></td>
  </tr>
</table>

- Open: `hopen` opens each project of a list as a Herdr workspace, with named panes for the agents, the tests, and a shell. A list is a `herdspace.toml` file or a VS Code workspace file.
- Find: the command palette has every action in groups (`Cmd+Shift+P`). Quick open finds a file (`Cmd+P`), and the search finds text in the files.
- Read: `hopen --read` shows a Markdown file as it looks, with its images, a table of contents, and search. It is fast, because the terminal gets each image only once. `m` switches between the rendered file and its source.
- View code: `hopen --view` shows a file of code with syntax colors, line numbers, and the git changes as colors. It has search, a list of symbols (`gs`), an outline pane (`go`), folds, the git blame of a line (`gb`), copy keys, and mouse selection. It never changes the file. `Enter` on a file in the project tree (`Cmd+B`) shows it there. See [View a file of code](docs/files.md#view-a-file-of-code). See also [Why a viewer and not an editor](docs/files.md#why-a-viewer-and-not-an-editor).
- Edit: herdspace installs no editor. Press `e` in the viewer to open the file in your own editor at the chosen line. See [Edit a file](docs/files.md#edit-a-file).
- Review: lazygit with delta shows what an agent changed (`Cmd+Shift+G`). The review template puts lazygit and the folder view side by side.
- Watch the machine: the Docker and System groups of the palette show the containers, the disks, the memory, the CPU, and the ports, with colors for the state. Green is good, yellow is a warning, and red is a problem. Safe cleanups free the space of Docker, and keep the volumes and the containers.
- Add tools: `herdspace add` adds lazydocker, btop, ncdu, and mermaid-cli. The palette opens the first three in a popup, and the reader draws Mermaid diagrams with mermaid-cli.

Make it yours: one setup command for macOS, Linux, and Windows with WSL, `herdspace update` and `herdspace uninstall`, the keys of VS Code in Ghostty, and the prefix key, theme, and accent color from the palette.

The keys are for a Mac. On Linux, use `Ctrl+Shift` in place of `Cmd`, and `Alt+Space`, then `F` for quick open. See [Find your way in Herdr](#find-your-way-in-herdr).

## Quick start

The server machine runs Herdr, your projects, and your agents. The client machine is the machine that you use, and it connects to the server with SSH. One machine can also be both. Each command below downloads the [setup](docs/setup.md) of the newest release, makes sure that its checksum is correct, and runs it. To update later, see [Update](#update). Read [Before you start](docs/setup.md#before-you-start) first.

### Server machine

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/bootstrap.sh | bash -s -- server
```

It installs Herdr, `hopen`, lazygit and its tools, and the shell. It installs no editor: the viewer reads, and your own editor edits.

The setup asks before it changes a file of yours. To answer every question with its default and see no prompt, add `--yes`. Each file that it replaces gets a backup first, and the summary lists every answer:

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/bootstrap.sh | bash -s -- server --yes
```

### Client machine

Run this on the machine that you type on:

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/bootstrap.sh | bash -s -- client
```

It installs Ghostty, the [Herdr keys](docs/keyboard-shortcuts.md), and the shell. It needs no server, and it does not connect to one. Then connect to each server with `ssh my-server`. If you have no SSH name for the server, follow [Connect to the server with SSH](docs/ssh.md).

### One machine as both

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/bootstrap.sh | bash -s -- both
```

### Only hopen

If a machine has the Herdr terminal program `herdr` already, this command installs only `hopen` and its templates, and changes nothing else. It needs curl and Python 3.11 or later. To install `herdr`, see [Install Herdr](https://github.com/herdrdev/herdr#install). The Herdr app (`herdr-app`, `hc`) is a different program, and `hopen` does not work with it.

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/install.sh | bash
```

To let a coding agent do the setup, paste a prompt from [Ask an agent to do the setup](docs/agent-setup.md#install-with-an-agent). The [setup guide](docs/setup.md) has every option, for example `--version <tag>`.

## Open your projects

A list is a file that you write yourself. It holds the projects of one Herdr session, and `hopen` opens each project as a Herdr workspace. The list of the session `my-projects` is `~/my-projects/herdspace.toml`:

```toml
[[project]]
name = "website"
path = "~/code/website"
template = "code"

[[project]]
name = "api"
path = "~/code/api"
```

| Command | Effect |
|---------|--------|
| `hopen my-projects` | Open the projects of one list, and attach to that session. |
| `hopen` | Choose a list from a menu. |
| `hopen .` | Open the current folder, with no list. |
| `hopen --all` | Open every list. |
| `hopen --list` | Show every list and its state. |
| `hopen my-projects --template code` | Split each new project with a template. |
| `hopen --templates` | Show every template. |
| `hopen --apply grid` | Split the current tab with a template. |

Run `hopen` again at any time. It starts a stopped session and adds only the new projects. It never closes anything. The [hopen guide](docs/hopen.md) has every command and setting, and how to use a VS Code workspace file as the list.

## Templates

A template splits a project into named panes, and it starts a program in each pane. herdspace has the templates `code`, `agent`, `grid`, and `review`, and the default is `plain`, one pane with a shell. The [templates guide](docs/templates.md) shows each template, and how to add your own.

## Find your way in Herdr

| Action | Mac | Linux |
|--------|-----|-------|
| Every action, in groups: the command palette | `Cmd+Shift+P` | `Ctrl+Shift+P` |
| Quick open a file of the project | `Cmd+P` | `Alt+Space`, then `F` |
| Open a file, a folder, or a workspace, with the last ones first | `Cmd+O` | `Alt+Space`, then `Shift+O` |
| Go to a folder of the project | `Cmd+Shift+O` | `Ctrl+Shift+O` |
| Go to any workspace, tab, or agent | `Cmd+K` | `Ctrl+Shift+K` |
| New tab, close tab | `Cmd+T`, `Cmd+W` | `Ctrl+Shift+T`, `Ctrl+Shift+W` |
| Next or previous pane | `Alt+Up`, `Alt+Down` | The same |
| lazygit over the pane | `Cmd+Shift+G` | `Ctrl+Shift+G` |
| Show or hide the terminal below the editor | `Cmd+J` | `Ctrl+Shift+J` |
| Show, focus, or hide the project tree, with the git status of each file | `Cmd+B` | `Ctrl+Shift+B` |

The palette lists every action, as in VS Code: projects, tasks, files, git, agents, layout, tabs, sessions, Docker, the system, and help. Type a few letters to find an action. See [The command palette](docs/hopen.md#the-command-palette).

For a walk-through of one job, start with the [task guides](docs/guides/README.md). The keys for each task have their own page: [move around](docs/navigation.md), [panes and layout](docs/layout.md), [files and the editor](docs/files.md), [git and worktrees](docs/git.md), [sessions](docs/sessions.md), and [agents](docs/agents.md).

## Commands

Each command runs in a shell on the server. In Herdr, the palette and the keys above run most of them for you.

| Command | Effect |
|---------|--------|
| `hopen --palette` | The command palette: every action, in groups. In Herdr, `Cmd+Shift+P`. |
| `hopen --open` | Open a file, a folder, or a workspace (a `herdspace.toml` or a VS Code workspace file), with the last ones first. In Herdr, `Cmd+O`. |
| `hopen --quick-open` | Choose a file of the project, and open it in the editor of the tab, with the focus on it. In Herdr, `Cmd+P`. |
| `hopen --quick-folder` | Choose a folder of the project, and go there, or open a shell there in a new pane or tab. In Herdr, `Cmd+Shift+O`. |
| `ff` | Find a file in the current folder, and open it. |
| `fif TEXT` | Search in the files, and open a result at its line. |
| `hopen --task test` | Run the task `test` of the current project. With no name, choose from a menu. See [Tasks](docs/hopen.md#tasks). |
| `hopen --read FILE` | Read a Markdown file, rendered, with its images, a table of contents, and search. See [Read a Markdown file](docs/files.md#read-a-markdown-file). |
| `hopen --view FILE` | View a file of code, with syntax colors and git changes. With a folder, list its files. See [View a file of code](docs/files.md#view-a-file-of-code). |
| `hopen --edit FILE:LINE` | Open a file in your editor at a line. See [Edit a file](docs/files.md#edit-a-file). |
| `hopen --tree` | Show, focus, or hide the project tree on the left, with the git status of each file. In Herdr, `Cmd+B`. See [The project tree](docs/files.md#the-project-tree). |
| `hopen --ports` | Show the ports that your programs listen on, and their projects. |
| `hopen --apply grid` | Split the current tab with a template. |
| `herdspace update` | Update herdspace to the latest release. See [Update](#update). |
| `herdspace --version` | Show the installed and the latest version. |
| `herdspace add` | On a server: list the optional tools (lazydocker, btop, ncdu, and mermaid-cli), or add one with `herdspace add NAME`. See [Optional tools](docs/setup.md#optional-tools). |
| `herdspace editor [COMMAND\|default]` | On a server: show or choose the editor that herdspace opens for editing. The default is `$VISUAL`, then `$EDITOR`, then `nano` or `vi`. |
| `herdspace remove neovim` | On a server: remove the Neovim that an older herdspace installed. The update does it by itself. |
| `herdspace keys normal` | On a client: give `Cmd+T`, `Cmd+W`, and `Cmd+K` back to Ghostty. `herdspace keys herdr` sends them to Herdr again. |
| `herdspace uninstall --check` | List what an uninstall changes, and change nothing. See [Uninstall](#uninstall). |

The [hopen guide](docs/hopen.md#commands) has every command of `hopen`, and `herdspace help` lists every command of `herdspace`.

## For coding agents

The herdspace skill teaches a coding agent, for example Claude Code or Codex, to use `hopen` and the setup: open your projects, add a project to a list, split a tab with a template, see the Herdr integrations, and check or update the setup. To install it for all your projects, use the [skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills add MussaCharles/herdspace --skill herdspace -g
```

The server setup also installs the Herdr skill for each agent that it finds, so that the agents can control Herdr. See [Teach your agent to use herdspace](docs/agent-setup.md#teach-your-agent-to-use-herdspace).

## Update

```bash
herdspace update
```

The command runs the setup of the latest release, with the role and the options of your last setup. `herdspace --version` shows the installed and the latest version. When a new release exists, the shell prints one line, at most once a day. See [Update herdspace](docs/setup.md#update-herdspace).

An update changes only the files of herdspace. Your own files stay yours:

| Your file | What herdspace does |
|-----------|---------------------|
| `~/.zshrc` | Adds a marked block that loads the herdspace shell, after a question. See [Your ~/.zshrc](docs/setup.md#your-zshrc). |
| Ghostty file | Adds marked blocks at the top. Your own lines below them win. See [Your Ghostty file](docs/keyboard-shortcuts.md#your-ghostty-file). |
| `~/.config/nvim` | Nothing. herdspace installs no Neovim, and it never changes your own. See [Remove the Neovim of an older herdspace](docs/setup.md#remove-the-neovim-of-an-older-herdspace). |
| `export` lines in `~/.bashrc` | On Linux, offers to move them to `~/.zshenv`, so that zsh and the agents have them. See [Exports from your bash files](docs/setup.md#exports-from-your-bash-files). |

If you changed a file of herdspace, the setup asks before it replaces it, and it makes a backup first.

You do not have to stop your Herdr sessions. The new commands work at once. An open shell gets the shell changes after `exec zsh`, and a session uses a new Herdr version after a restart. See [Running sessions](docs/updating.md#running-sessions).

## Uninstall

```bash
herdspace uninstall --check
herdspace uninstall
```

The first command lists what an uninstall changes, and changes nothing. The second removes the files that the setup wrote and the marked blocks in your shell and Ghostty files. A file that you changed stays. It never removes a project, a Herdr session, Herdr, or a package. See [Uninstall herdspace](docs/setup.md#uninstall-herdspace).

## Good to know

- On the client, herdspace sends `Cmd+T`, `Cmd+W`, and `Cmd+K` to Herdr (`Ctrl+Shift+T` and others on Linux). Outside Herdr, for example in an SSH session to another server, these keys do nothing. To give them back to Ghostty, run `herdspace keys normal` on the client. To send them to Herdr again, run `herdspace keys herdr`. See [Switch the keys later](docs/keyboard-shortcuts.md#switch-the-keys-later).
- herdspace sends no telemetry. The setup and the update checks only download files. See [Network use and privacy](docs/setup.md#network-use-and-privacy), and the [supported systems](docs/setup.md#supported-systems).
- A server without herdspace does not know the terminal type of Ghostty. herdspace turns on the `ssh-env` feature of Ghostty, so that the `ssh` command that you type works there. If you still see `'xterm-ghostty': unknown terminal type`, see [The terminal type on a server](docs/ssh.md#the-terminal-type-on-a-server).

## How the parts fit

<details>
<summary>The client connects to the Herdr server with SSH.</summary>

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {
  'fontFamily': 'Menlo, Consolas, Courier New, monospace', 'fontSize': '14px',
  'primaryColor': '#0d1117', 'primaryTextColor': '#e6edf3', 'primaryBorderColor': '#3fb950',
  'textColor': '#e6edf3', 'lineColor': '#58a6ff', 'secondaryColor': '#161b22', 'tertiaryColor': '#0d1117',
  'edgeLabelBackground': '#0b0f14', 'clusterBkg': '#0b0f14', 'clusterBorder': '#30363d', 'titleColor': '#d2a8ff',
  'actorBkg': '#0d1f12', 'actorBorder': '#3fb950', 'actorTextColor': '#7ee787', 'actorLineColor': '#30363d',
  'signalColor': '#58a6ff', 'signalTextColor': '#e6edf3', 'sequenceNumberColor': '#0b0f14'
}, 'flowchart': {'curve': 'basis', 'nodeSpacing': 34, 'rankSpacing': 42, 'wrappingWidth': 340}}}%%
flowchart LR
  classDef cmd fill:#0d1f12,stroke:#3fb950,stroke-width:2px,color:#7ee787
  classDef step fill:#0d1117,stroke:#58a6ff,stroke-width:1.5px,color:#c9e1ff
  classDef ask fill:#2a2000,stroke:#e3b341,stroke-width:2px,color:#f2cc60
  classDef host fill:#1a0f24,stroke:#bc8cff,stroke-width:2px,color:#d2a8ff
  classDef data fill:#082028,stroke:#39c5cf,stroke-width:1.5px,color:#a5f3fc
  classDef stop fill:#2a0f12,stroke:#ff7b72,stroke-width:2px,color:#ffa198
  subgraph client["CLIENT: macOS, Linux, or Windows with WSL"]
    term["Terminal<br/>Ghostty"]:::step
  end
  subgraph server["SERVER: Linux or macOS"]
    herdr["Herdr server"]:::host
    a["Workspace<br/>project A"]:::data
    b["Workspace<br/>project B"]:::data
    herdr --> a
    herdr --> b
  end
  term -- " ssh " --> herdr
  style client fill:#0b0f14,stroke:#58a6ff,color:#c9e1ff
  style server fill:#0b0f14,stroke:#bc8cff,color:#d2a8ff
```

</details>

Your terminals run on the server. Herdr keeps them running after you close Ghostty or lose the connection. If you come from VS Code or tmux, the [From VS Code](docs/vscode.md) and [From tmux](docs/tmux.md) guides have the match for each action.

## Documentation

The [documentation index](docs/README.md) lists each guide. herdspace builds on [Herdr](https://github.com/herdrdev/herdr). The [credits](docs/credits.md) name each tool that the setup installs.

## License

MIT. See [LICENSE](LICENSE).
