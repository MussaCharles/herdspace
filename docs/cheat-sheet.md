# Herdr cheat sheet

[Documentation index](README.md)

Scope: the commands and keys for daily use of Herdr, with the tools around it. The install steps are in the [setup guide](setup.md). The [keyboard shortcuts guide](keyboard-shortcuts.md) explains which keys the setup changes.

## By task

| Task | Page |
|------|------|
| Move between workspaces, tabs, and panes, and move in the lists | [Move around](navigation.md) |
| Split, swap, resize, and zoom panes, and use templates | [Panes and layout](layout.md) |
| Open, find, read, view, and edit files, Markdown, and code | [Files and the editor](files.md) |
| lazygit and worktrees | [Git and worktrees](git.md) |
| Start, leave, stop, and delete sessions | [Sessions](sessions.md) |
| Agents in panes | [Agents](agents.md) |
| Every key of herdspace, by program (Herdr, viewer, folder view, reader, tree, Open picker, quick open) | [Keyboard shortcuts](keyboard-shortcuts.md#where-a-key-works) |
| Find the key of a VS Code or tmux habit | [From VS Code](vscode.md), [From tmux](tmux.md) |

## Daily commands

| Task | Command or key |
|------|----------------|
| Start or attach to the default session | `herdr` |
| Open the projects of a list, and attach | `hopen my-projects` |
| Start or attach to a named session | `herdr --session my-projects` |
| Show the sessions | `herdr session list` |
| Leave the session, and keep every program running | `alt+space`, then `q` |
| Stop a named session, and end every program in it | `herdr session stop my-projects` |
| Stop the default session | `herdr server stop` |
| Delete a stopped session | `herdr session delete my-projects` |
| New tab, close tab, go to anything | `Cmd+T`, `Cmd+W`, `Cmd+K`. On Linux: `Ctrl+Shift+T`, `W`, `K` |
| Show the state of the server | `herdr status` |

The official Herdr docs have every command and key: [documentation](https://herdr.dev/tui/docs/), [CLI reference](https://herdr.dev/tui/docs/cli-reference/), [keyboard](https://herdr.dev/tui/docs/keyboard/), and [session state](https://herdr.dev/tui/docs/session-state/). [Stop and delete](sessions.md#stop-and-delete) explains what a stop ends.

## Words

A session holds workspaces, a workspace holds tabs, and a tab holds panes.

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {
  'fontFamily': 'Menlo, Consolas, Courier New, monospace', 'fontSize': '14px',
  'primaryColor': '#0d1117', 'primaryTextColor': '#e6edf3', 'primaryBorderColor': '#3fb950',
  'textColor': '#e6edf3', 'lineColor': '#58a6ff', 'secondaryColor': '#161b22', 'tertiaryColor': '#0d1117',
  'edgeLabelBackground': '#0b0f14', 'clusterBkg': '#0b0f14', 'clusterBorder': '#30363d', 'titleColor': '#d2a8ff',
  'actorBkg': '#0d1f12', 'actorBorder': '#3fb950', 'actorTextColor': '#7ee787', 'actorLineColor': '#30363d',
  'signalColor': '#58a6ff', 'signalTextColor': '#e6edf3', 'sequenceNumberColor': '#0b0f14'
}, 'flowchart': {'curve': 'basis', 'nodeSpacing': 34, 'rankSpacing': 42, 'wrappingWidth': 340}}}%%
flowchart TD
  classDef cmd fill:#0d1f12,stroke:#3fb950,stroke-width:2px,color:#7ee787
  classDef step fill:#0d1117,stroke:#58a6ff,stroke-width:1.5px,color:#c9e1ff
  classDef ask fill:#2a2000,stroke:#e3b341,stroke-width:2px,color:#f2cc60
  classDef host fill:#1a0f24,stroke:#bc8cff,stroke-width:2px,color:#d2a8ff
  classDef data fill:#082028,stroke:#39c5cf,stroke-width:1.5px,color:#a5f3fc
  classDef stop fill:#2a0f12,stroke:#ff7b72,stroke-width:2px,color:#ffa198
  session["Session: my-projects"]:::host --> w1["Workspace: website"]:::data
  session --> w2["Workspace: api"]:::data
  w1 --> t1["Tab 1"]:::step
  w1 --> t2["Tab 2"]:::step
  t1 --> p1["Pane: shell"]:::cmd
  t1 --> p2["Pane: agent"]:::cmd
```

| Word | Meaning |
|------|---------|
| Session | One background server. It keeps its panes running after you leave. `herdr` opens the session named `default`. |
| Workspace | One project, for example one repository. It has its own tabs, and it has one row in the sidebar. |
| Tab | One layout of panes in a workspace. |
| Pane | One real terminal. A pane runs a shell or a program. |
| Sidebar | The list of the workspaces and the agents. |
| Prefix key | The key that tells Herdr that the next key is for Herdr. |
| Direct key | One key press that does a Herdr action, with no prefix key. |
| Attach | Connect your terminal to a running session. |
| Detach | Disconnect your terminal. The session keeps running. |
| Stop | End a session and every program in it. |
| Zoom | Make one pane fill the tab for a short time. |
| Scrollback | The earlier output of a pane. |
| Copy mode | A mode in which the keys move through the scrollback and copy text. |
| Agent | A coding program in a pane, such as Claude Code, OpenCode, Pi, or Hermes. |
| Integration | Files in the folder of an agent program that report the state of the agent to Herdr. |
| Skill | A Markdown file that teaches an agent to control Herdr. |
| Plugin | An added program that Herdr runs, such as Auto Title. |

## How to read the keys

The prefix key is `alt+space`. A row such as `alt+space`, `c` means: press `alt+space`, release it, then press `c`. To see every active key, press `alt+space`, then `?`. To change the prefix, see [The prefix key](keyboard-shortcuts.md#the-prefix-key).

## Daily flow

1. Connect with `ssh my-server`.
2. Run `hopen my-projects`. All the projects appear in the sidebar.
3. Click a project in the sidebar, or press `Ctrl+Up` and `Ctrl+Down`.
4. Start an agent in the pane, for example `claude`.
5. Press `alt+space`, then `q` to leave. The agent keeps running.

## Command palette

The palette is the place to start. Press `Cmd+Shift+P` (Mac) or `Ctrl+Shift+P` (Linux) in Herdr, type a few letters, and press Enter. For example, type `split` to split the pane, `worktree` for a new worktree for an agent, `lazygit` to open lazygit in a new pane or tab, or `keys` to show the keys. Type `containers`, `docker`, `disk`, `memory`, or `largest` for the views of Docker and of the machine, and `btop`, `lazydocker`, or `ncdu` for those tools. Colors show the state: green is good, yellow is a warning, and red is a problem. Esc goes back from a result to the palette. To show one session in two windows, type `window`. An action that opens a file, a folder, or a program asks where: a new pane on any side, or a new tab, with the place of the last time first. To skip the question, press `Ctrl+V` (right), `Alt+V` (left), `Ctrl+S` (below), `Alt+S` (above), or `Ctrl+T` (new tab) instead of Enter. See [The command palette](hopen.md#the-command-palette).

## Direct keys

These keys work only inside Herdr. In a plain Ghostty window, the `Cmd` keys and the `Ctrl+Shift` keys in this table do nothing, so use the [replacement keys](keyboard-shortcuts.md#replacement-keys-for-ghostty) there, for example `Cmd+Option+T` for a new Ghostty tab and `Cmd+Option+W` to close it.

| Action | Mac | Linux or Windows |
|--------|-----|------------------|
| New tab | `Cmd+T` | `Ctrl+Shift+T` |
| Close tab | `Cmd+W` | `Ctrl+Shift+W` |
| Go to any workspace, tab, or agent. Move with `j` and `k`, search with `/` | `Cmd+K` | `Ctrl+Shift+K` |
| Previous or next tab | `Ctrl+Left`, `Ctrl+Right` | The same |
| Previous or next workspace | `Ctrl+Up`, `Ctrl+Down` | The same |
| Next or previous pane in the tab | `Alt+Up`, `Alt+Down` | The same |
| Open lazygit over the pane | `Cmd+Shift+G` | `Ctrl+Shift+G` |
| Show or hide the terminal below the editor (`hopen --terminal`) | `Cmd+J` | `Ctrl+Shift+J`, or `Alt+Space`, then `T` |
| Show, focus, or hide the project tree on the left, with the git status of each file (`hopen --tree`) | `Cmd+B` | `Ctrl+Shift+B`, or `Alt+Space`, then `E` |
| Open the command palette (`hopen --palette`): every action, in groups | `Cmd+Shift+P` | `Ctrl+Shift+P`, or `Alt+Space`, then `A` |
| Open a file, a folder, or a workspace, with the recent ones first (`hopen --open`) | `Cmd+O` | `Alt+Space`, then `Shift+O` |
| Quick open a file of the project, in the code viewer (`hopen --quick-open`). `Ctrl+E` opens your editor. | `Cmd+P` | `Alt+Space`, then `F` |
| Quick open a folder: view it in the viewer, or open a shell there (`hopen --quick-folder`) | `Cmd+Shift+O` | `Ctrl+Shift+O`, or `Alt+Space`, then `Shift+F` |
| Show every active key of Herdr | `Alt+Space`, then `?` | The same |

These actions have no direct key. Open the palette, and type the name:

| Task | Palette action, or command |
|------|----------------------------|
| View a file of code, with its git changes | "Files: View a file of code, with its git changes", or `hopen --view FILE` |
| View the files of a folder, with their git changes | "Files: View the files of this folder, with their git changes", or `hopen --view FOLDER` |
| Read a Markdown file, rendered | "Files: Read a Markdown file, rendered", or `hopen --read FILE.md` |
| Search the files that `.gitignore` names, in the folders that you choose | "Files: Choose folders, and search them with the ignored files" |
| Go to a symbol, show the outline, close or open all folds, show the blame | The "Files" actions of the viewer (the pane before the palette must show the viewer) |
| Edit a file in your editor | "Files: Edit a file in your editor", or `hopen --edit` |

## Inside the viewer, the reader, and the tree

Each program of `hopen` has its own keys, and `F1` shows them in a box. These keys are the most useful. The [keyboard shortcuts page](keyboard-shortcuts.md#where-a-key-works) lists every key, and the keys that mean two things.

| Task | Keys |
|------|------|
| Show the keys of the program. In a small pane the box has pages: `Space` next, `b` back. | `F1` (in the viewer also `g?`, in the others also `?`) |
| Move, page, top, end | `j` `k`, `Space` `b` (or `Ctrl+F` `Ctrl+B`), `g` `G` (the tree: `Space` `PageUp`) |
| Search, next, previous | `/`, `n`, `N` (the viewer searches backward with `?`) |
| Go to a line, a symbol, or a heading | `:` (viewer), `gs` (viewer and reader) |
| Next, previous change of git | `]`, `[` (the viewer) |
| Copy the path, `path:line`, the line | `yp`, `yl`, `yy` |
| Edit the file | `e` |
| Go back | `Backspace` or `Alt+Left` |
| Quit | `q` |

## Configuration

The Herdr configuration is in `~/.config/herdr/config.toml`. After a change, run this command. It does not close any pane:

```bash
herdr server reload-config
```

| Task | Command |
|------|---------|
| Show every default value | `herdr --default-config` |
| Remove every custom key | `herdr config reset-keys` |
| List the plugins | `herdr plugin list` |
| Start the Auto Title plugin | `herdr plugin action invoke restart --plugin herdr.auto-title` |
| Show the state of the integrations | `herdr integration status` |

To add lazydocker, btop, ncdu, or mermaid-cli, run `herdspace add NAME`, and to remove one, run `herdspace remove NAME` (see [optional tools](setup.md#optional-tools)). To update herdspace, run `herdspace update`. To remove herdspace, run `herdspace uninstall --check` and then `herdspace uninstall` (see [uninstall](setup.md#uninstall-herdspace)). To see the installed and the latest version, run `herdspace --version`. To update the tools, follow the [updating guide](updating.md). To see what a machine still needs, run its setup command again with `--check` after the role, for example `bash -s -- server --check`.

## Problems

| Problem | Action |
|---------|--------|
| `Cmd+T`, `Cmd+W`, or `Cmd+K` does nothing | Herdr is not open. Run `herdr`, or use the [replacement keys](keyboard-shortcuts.md#replacement-keys-for-ghostty) of Ghostty. To give the keys back to Ghostty, run `herdspace keys normal` on the client. If Herdr is open, run the client setup command again. See [setup](setup.md#macos-client). |
| `'xterm-ghostty': unknown terminal type` on a server | See [The terminal type on a server](ssh.md#the-terminal-type-on-a-server). |
| The `Ctrl` arrow keys change the macOS space | Log out and log in. Then look in System Settings, Keyboard, Keyboard Shortcuts, Mission Control. |
| `Ctrl+Shift+F` or `Cmd+E` does nothing in your editor | If text is selected in Ghostty, `Cmd+E` searches for it in Ghostty. Click once to clear the selection. |
| A new tab shows only a number | Start the Auto Title plugin. |
| An agent shows the wrong state | Run `herdr agent explain <pane>`. |
| `herdr` refuses to start | You are already in a Herdr pane. Herdr blocks a nested start. |
| `herdr status` shows `server_binary_stale: yes` | Save your work. Run `herdr server stop`, and then run `herdr`. |
| `z project` goes nowhere | Use `cd` with the full path one time. |

## References

- [Herdr documentation](https://herdr.dev/tui/docs/)
- [Herdr keyboard](https://herdr.dev/tui/docs/keyboard/)
- [Herdr session state](https://herdr.dev/tui/docs/session-state/)
- [Herdr CLI reference](https://herdr.dev/tui/docs/cli-reference/)
- [lazygit keybindings](https://github.com/jesseduffield/lazygit/blob/master/docs/keybindings/Keybindings_en.md)
