# hopen

Scope: open your projects in Herdr with `hopen`, and install, update, or remove it.

`hopen` reads a list of projects and opens each project as a Herdr workspace in one named session. A list is a `herdspace.toml` file. If you come from VS Code, `hopen` also reads a VS Code workspace file. See [Use a VS Code workspace file](#use-a-vs-code-workspace-file), and the [From VS Code](vscode.md) guide. The server setup installs `hopen`. The [templates guide](templates.md) explains how to split each project into named panes.

## Write a list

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
  file["~/my-projects/herdspace.toml"]:::data --> hopen["hopen my-projects"]:::cmd
  hopen --> session["Herdr session<br/>my-projects"]:::host
  session --> root["Workspace: my-projects<br/>the folder of the list"]:::data
  session --> w1["Workspace: website"]:::data
  session --> w2["Workspace: api"]:::data
```

A list is a file that you write yourself. It names the projects of one Herdr session, and `hopen` opens each project as a workspace. The setup does not create a list. Create the folder of the session, and in it the file `herdspace.toml`:

```bash
mkdir -p ~/my-projects
```

Then write `~/my-projects/herdspace.toml`:

```toml
[[project]]
name = "website"
path = "~/code/website"

[[project]]
name = "api"
path = "~/code/api"
```

Open it:

```bash
hopen my-projects
```

The name of the folder, `my-projects`, is the name of the session. The first workspace has the name of the session and opens the folder of the list. Run `hopen` again after you add a project. It adds only the new projects.

To choose a list from a menu, run `hopen` with no name. It uses [fzf](https://github.com/junegunn/fzf) if it is installed, and the server setup installs it. With no fzf, or in a terminal with no `TERM`, `hopen` shows a numbered menu. Type a number or a name.

To open every list at once, run this command:

```bash
hopen --all
```

`hopen --all` starts one session for each list, and it adds the missing workspaces. A terminal can attach to one session at a time, so add a name to attach to that session:

```bash
hopen --all my-projects
```

`hopen` finds a list at `~/<name>/herdspace.toml`. A `herdspace.toml` file is in [TOML](https://toml.io), the format of the Herdr configuration. It needs Python 3.11 or later. The server setup installs it on a Mac, and on Debian or Ubuntu when the system has a `python3.11` package. To install it yourself, see [Python for herdspace.toml](#python-for-herdspacetoml).

![Herdr with one workspace for each project](media/herdr-sessions.png)

## Open one folder

To open one folder with no list, as `code .` does in VS Code, run this command in the folder:

```bash
hopen .
```

`hopen` opens the folder as one workspace, in a session with the name of the folder. A path also works, for example `hopen ~/code/api`. A path must have a `/`, or `hopen` reads it as the name of a list. If the folder has a `herdspace.toml` file or a `<folder>.code-workspace` file, `hopen` opens that list. `hopen` asks before it uses the commands and values of that list, as for each list. If the list names a session that another list has, `hopen` stops. In a session name, each character that is not a letter, a number, `.`, `-`, or `_` becomes `-`.

## Open a file, a folder, or a workspace

`Cmd+O` on a Mac, or `Alt+Space`, then `Shift+O` on Linux, opens one picker for a file, a folder, and a workspace. It does what File > Open, Open Folder, Open Workspace from File, and Open Recent do in VS Code. The palette action is "Projects: Open a file, a folder, or a workspace". Outside Herdr, run `hopen --open`.

The picker starts in the folder of the pane. It lists the folders first, then the files, with their icons. The first row, `..`, goes up.

![The Open picker: the folders of a project folder, with their icons](media/open-picker.png)

| Key | What it does |
|-----|--------------|
| Type | Filter the list. A name that starts with your letters comes first, then a name that has them, then a name that has them in order. |
| `Enter` | On a folder: go into it. On a file: open it. On a `herdspace.toml` or a `.code-workspace` file: open the workspace. |
| `Tab` or `Ctrl+O` | Open the folder under the cursor as a workspace. With the cursor on a file, open the folder that you are in. |
| `Backspace` | Delete a letter of the filter. With an empty filter, go up one folder. |
| `~/`, `/`, `../`, or `name/` | A path that you type and end with `/` goes there at once. |
| `Ctrl+R` | Go back to the start, with the recent list. |
| `Ctrl+U` | Clear the filter. |
| `Esc` | Clear the filter, and then close the picker. |
| `Up`, `Down`, `Ctrl+N`, `Ctrl+P`, the wheel, a click | Move. A click on the row under the cursor opens it. |

What opens:

- A **file** opens as quick open opens it: in the [code viewer](files.md#view-a-file-of-code), and a Markdown file in the [reader](files.md#read-a-markdown-file).
- A **folder** opens as a Herdr workspace with the project tree on the left, as Open Folder of VS Code does. If a workspace has that folder, the picker focuses it, and no second copy opens.
- A **workspace file** (`herdspace.toml` or `.code-workspace`) opens its session with all its projects, as Open Workspace from File does. If the list names the session of the pane, the workspaces of its projects join this session, and the first one gets the focus. Herdr shows one session in a window, so a list of another session starts that session, and the picker shows the command to see it: `herdr --session NAME` in a new window. Outside Herdr, the picker runs `hopen` with the folder or the list.

The **Recent** group at the top of the first screen lists the last 8 folders and workspaces that you opened. The list keeps the last 20 in `~/.local/state/hopen/recent.tsv`, and leaves out a path that is gone. A file is not in the list.

The picker draws its first frame with the first 400 entries of the folder. A larger folder keeps reading in the background, and the status line says "Reading the folder" until it is done. The filter works on the entries in memory, so each key is fast also in a folder of 50,000 entries.

## Commands

| Command | Effect |
|---------|--------|
| `hopen my-projects` | Open the projects of one list, and attach to that session. |
| `hopen` | Choose a list from a menu. |
| `hopen .` | Open the current folder, with no list. See [Open one folder](#open-one-folder). |
| `hopen my-projects --file <path>` | Read the list from another file. |
| `hopen my-projects --no-attach` | Open the projects, but do not attach. |
| `hopen my-projects --template code` | Split each new project with a template. A project that has a workspace already does not change. To split it, run `hopen --apply code` in its tab in Herdr. |
| `hopen my-projects --trust` | Use the commands and values of the list with no question. See [Commands and values from a list](#commands-and-values-from-a-list). |
| `hopen --all` | Open every list. |
| `hopen --list` | Show every list and its state. |
| `hopen --templates` | Show every template. |
| `hopen --apply grid` | Split the current tab with a template. |
| `hopen --convert my-projects` | Write `~/my-projects/herdspace.toml` from the VS Code workspace file `my-projects`. It never replaces a file. |
| `hopen --completion zsh` | Print the shell completion script for zsh or bash. See [Shell completion](#shell-completion). |
| `hopen --task test` | Run the task `test` of the project of the current folder. With no name, choose a task from a menu. See [Tasks](#tasks). |
| `hopen --open [FOLDER]` | Choose a file, a folder, or a workspace to open, as File > Open, Open Folder, Open Workspace from File, and Open Recent of VS Code. In Herdr, `Cmd+O` (Mac) or the prefix, then `Shift+O` (Linux). See [Open a file, a folder, or a workspace](#open-a-file-a-folder-or-a-workspace). |
| `hopen --quick-folder` | Choose a folder of the project with fzf, and show it in the folder list of the viewer, go there in the current shell, or open a shell there in a new pane on any side or in a new tab. A menu asks which, with the choice of the last time first. In Herdr, `Cmd+Shift+O` (Mac), `Ctrl+Shift+O` (Linux), or the prefix, then `Shift+F`, opens it. Outside Herdr, it prints the folder, so `cd "$(hopen --quick-folder)"` goes there. See [Quick open a folder](#quick-open-a-folder). |
| `hopen --find` | Choose a file of the current folder with fzf, and open it in the viewer (the reader for Markdown). The shell command `ff` does the same. |
| `hopen --edit [FILE[:LINE]]` | Open a file in your editor (`$VISUAL`, then `$EDITOR`, then `nano` or `vi`), at the line. With no file, choose one first. See [Edit a file](files.md#edit-a-file). |
| `hopen --grep TEXT` | Search the files of the current folder for TEXT, choose a result, and open the file at that line. The shell command `fif TEXT` does the same. |
| `--with-ignored FOLDER` | With `--find`, `--quick-open`, or `--grep`: search only FOLDER, with the files that `.gitignore` names. Repeat it for more folders. See [Search the ignored files](files.md#search-the-ignored-files). |
| `hopen --read FILE` | Read a Markdown file, rendered, with its images and a table of contents. `--line N` starts at the heading of line N of the file, and `--search TEXT` marks each match of TEXT. See [Read a Markdown file](files.md#read-a-markdown-file). |
| `hopen --view FILE` | View a file of code with syntax colors, line numbers, and the git changes of the file. `FILE:N` or `--line N` opens it at line N, and `--search TEXT` marks each match of TEXT. `--preview` makes the viewer the one that the project tree reuses for its next file (the tree adds it itself). See [View a file of code](files.md#view-a-file-of-code). |
| `hopen --view FOLDER` | List the files and folders of a folder, with their git changes, and show a file in the viewer. See [View a folder](files.md#view-a-folder). |
| `hopen --terminal` | Show or hide a terminal below the editor, like `Cmd+J` in VS Code. The first time, it splits the current pane down in its folder. A hidden terminal waits in its own tab, with the label `terminal`, and its shell keeps running. The other panes keep their places. In Herdr, `Cmd+J` (Mac), `Ctrl+Shift+J` (Linux), or the prefix, then `T`, runs it. |
| `hopen --tree` | Show, focus, or hide a read-only project tree on the left of the current pane, with the git status of each file. In Herdr, `Cmd+B` (Mac), `Ctrl+Shift+B` (Linux), or the prefix, then `E`, runs it. See [The project tree](files.md#the-project-tree). |
| `hopen --tree-here [FOLDER]` | Show the project tree in the current terminal. `hopen --tree` starts it in the pane that it opens. |
| `hopen --icons [on\|off\|auto]` | Show, or set, the file and folder icons of the project tree, the folder view, and quick open. `auto` (the default) shows them in Ghostty and in a Herdr pane. The palette action "Layout: Show or hide the file icons" does the same. |
| `hopen --breadcrumbs [on\|off]` | Show, or set, the path at the top of the viewer, the folder view, and the reader (`src › app › user.py`). The default is `on`. The palette action "Layout: Show or hide the path at the top of the viewer, the folder view, and the reader" does the same. See [The path at the top](files.md#the-path-at-the-top). |
| `hopen --auto-reveal [on\|off]` | Show, or set, whether the project tree follows the file that the viewer shows (opens its folders, scrolls to it, and puts the cursor on it). The default is `on`. The palette action "Layout: Make the project tree follow the file of the viewer, or not" does the same. See [The project tree follows the viewer](files.md#the-project-tree-follows-the-viewer). |
| `hopen --scroll-past [N]` | Show, or set, how many lines the viewer and the folder view scroll past the end of the file (0 to 20). The default is `3`, and `0` turns it off. The palette action "Layout: Choose how many lines the viewer scrolls past the end of the file" does the same. |
| `hopen --diff [full\|colors\|strip]` | Show, or set, how the viewer shows the git changes: the backgrounds with the deleted lines (`full`, the default), the backgrounds only (`colors`), or the strip in the gutter only (`strip`). `D` in the viewer goes through the three modes. |
| `hopen --syntax-style [herdspace\|neovim\|lazygit]` | Show, or set, the syntax style of the viewer: the colors of the theme (`herdspace`, the default), the look of Neovim with LazyVim (`neovim`): its token kinds, the color scheme of the theme, and a painted background, or the look of lazygit (`lazygit`): a frame around each pane, a blue chosen row, and git codes. See [the lazygit style](files.md#the-lazygit-style) for the last. The palette action "Layout: Choose the syntax colors of the viewer" shows a sample of each. See [the Neovim style](files.md#the-neovim-style). |
| `hopen --background [auto\|on\|off]` | Show, or set, whether the screens paint their background: `auto` paints in the Neovim style only, `on` always, `off` never. |
| `hopen --theme [herdr\|NAME]` | Show, or set, the theme of the viewer, the folder list, the tree, the reader, and the menus. `herdr` (the default) follows the theme of Herdr. The palette action "Layout: Choose the colors of the viewer, the folder view, the tree, and the reader" lists the themes with a sample. See [the colors of the viewer](look.md#the-colors-of-the-viewer-the-tree-and-the-reader). |
| `hopen --ports` | Show each TCP port that your programs listen on, with the program and its project, like the Ports view of VS Code. |
| `hopen --palette` | Choose an action from a menu, like the command palette of VS Code. In Herdr, `Cmd+Shift+P` (Mac) or `Ctrl+Shift+P` (Linux) opens it. See [The command palette](#the-command-palette). |
| `hopen --version` | Show the installed release. |

## Workspace icons

![The Herdr sidebar: an icon before the name of each workspace that hopen opened](media/workspace-icons.png)

A workspace that `hopen` opens has an icon before its name in the Herdr sidebar, so that you see at once how it opened. A project of a `herdspace.toml` gets a layers icon, a project of a VS Code workspace file gets the icon of VS Code, and one folder (`hopen .` or the Open picker) gets a folder icon. `hopen --list`, the list menu, the palette, and the picker show the same icons before each list.

A project can set its own icon. Use one symbol (an emoji) or one Nerd Font glyph, or `none` for the name only:

```toml
[[project]]
name = "website"
path = "~/code/website"
icon = "🌐"
```

In a VS Code workspace file, the setting `"hopen.icon": { "website": "🌐" }` does the same. A value that is not one symbol or glyph gives a warning, and the project keeps the default icon. The icons follow the setting of [File icons](files.md#file-icons): with `hopen --icons off`, a workspace has its plain name.

The icon is part of the Herdr label, so `hopen` compares workspace names with the icon removed. A workspace that you rename in Herdr to a name with an icon in front is found by its name as well. Tabs and panes keep plain names.

## Settings

All settings are optional. This example opens `website` with the `code` template. It installs the packages one time, sets `PORT`, and adds a tab for the logs:

```toml
# ~/my-projects/herdspace.toml
template = "agent"            # the template for each project with no template

[[project]]
name = "website"
path = "~/code/website"       # or a path relative to this folder
template = "code"
on_open = "npm install"
env = { PORT = "3000" }
env_file = ".env"
tasks = { test = "npm test", dev = "npm run dev" }
tabs = [{ name = "logs", run = "tail -f log/dev.log" }]

[[project]]
name = "api"
path = "~/code/api"
```

| Key | Effect |
|-----|--------|
| `session` | The name of the session, in place of the folder name. |
| `template` | The template for each project that has no template of its own. The default is `plain`. |
| `parent_workspace` | `false` to open no workspace for the folder of the list. The default is `true`. |
| `parent_template`, `on_open`, `env` | At the top of the file: the template, the command, and the values of the parent workspace. |
| `[[project]]` | One project. It needs a `path`. |
| `name` | The name of the workspace. The default is the name of the folder. |
| `template` | In a project: the template of this project. |
| `on_open` | A command. It runs one time, when `hopen` creates the workspace, before the template programs start. |
| `env` | Environment values. Each workspace, tab, and pane that `hopen` creates for the project gets them. |
| `env_file` | A `.env` file with more environment values. A relative path starts at the folder of the project, or of the list at the top. A value in `env` wins over the same name in the file. |
| `tasks` | Named commands that you run when you want, with `hopen --task`. See [Tasks](#tasks). At the top, the tasks of the parent workspace. |
| `icon` | One icon for the workspace, before its name in Herdr. See [Workspace icons](#workspace-icons). At the top, the icon of the parent workspace. |
| `tabs` | More tabs. Each tab has a `name`, and an optional `template` and `run` command. |

A `.env` file has one `KEY=VALUE` on each line. `hopen` skips empty lines and lines that start with `#`. It accepts `export ` in front, and quotes around a value. An env file cannot set a name that can make a program run code, for example `PATH`, `LD_PRELOAD`, `NODE_OPTIONS`, or `PROMPT_COMMAND`. Put such a value in `env`. `on_open`, `env`, `env_file`, and `tabs` apply when `hopen` creates a workspace. A workspace that exists does not change. A setting with a wrong value gives a warning, and the other projects still open. `on_open` and `tabs` run commands, and `env` sets values. See [Commands and values from a list](#commands-and-values-from-a-list).

## Tasks

A task is a named command of a project, such as `test` or `dev`, like a task of `tasks.json` in VS Code. Add the tasks to a project:

```toml
[[project]]
name = "website"
path = "~/code/website"
tasks = { test = "npm test", dev = "npm run dev" }
```

In a folder of the project, run a task:

```bash
hopen --task test
```

`hopen` finds the project that holds the current folder. In Herdr, the task runs in a new pane below the current pane, and the pane has the name of the task. Outside Herdr, the task runs in the current terminal. The task gets the environment values of the project, and it runs in the folder where you started it. With no name, `hopen --task` shows a menu of the tasks. Tab completes the task names.

A task is a command from the list, so it needs the same approval as `on_open`. See [Commands and values from a list](#commands-and-values-from-a-list).

## The command palette

The palette is the place to start an action. In Herdr, press `Cmd+Shift+P` on a Mac or `Ctrl+Shift+P` on Linux. `Alt+Space`, then `A` also works. Outside Herdr, run `hopen --palette`.

![The command palette: every action in groups, with its key at the right](media/palette.png)

Each action has a group and a name, as in VS Code, and the key or command for it at the right, with the direct key first, for example `Cmd+T, Alt+Space C`. On Linux, a `Cmd` key is `Ctrl+Shift`, except for quick open, which is `Alt+Space`, then `F`. Type to filter the list, and press Enter to run an action. Esc closes the palette. When an action shows a result in the popup, Enter closes the popup, and Esc goes back to the palette. A slow view shows a spinner until its result is ready. With no fzf, the palette shows a numbered menu with a heading for each group.

The palette, quick open, and the search look like the popups of Herdr: the colors of the herdspace theme, and a rounded frame with a label. A theme of `herdspace theme` changes Herdr only. Each group of the palette has its own color, for example green for Projects and orange for Files. Quick open shows the folder of a file dim and the file name bright. To turn off the colors, set `NO_COLOR=1`. The colors of the menus are in `lib/hopen/mode.py`, one set for each mode of [`herdspace mode`](look.md#choose-the-light-or-dark-mode).

### Colors of the results

The results of the palette use color for meaning, so that you see the state at once:

| Color | Meaning | Examples |
| --- | --- | --- |
| Purple, bold | The title of a view | Disks, Containers |
| Dim, bold | The header of a table | `NAMES`, `PID` |
| Cyan | A name | A container, a mount point, a program, a network |
| Green | Good | A running or healthy container, a disk under 80%, no failed service |
| Yellow | A warning | A disk from 80%, a restarting container, space that a cleanup can free |
| Red | Bad | A disk from 90%, an unhealthy container, an exit with an error, a failed service |
| Dim | Secondary text | A folder, a time, an image with no name |

In a list of processes, only a high CPU or memory use has a color. The colors are in `lib/hopen/paint.py`. A result has no color with `NO_COLOR=1`, or when its output goes to a file or a pipe. Full-screen tools, such as btop, lazydocker, and ncdu, keep their own colors.

### Quick open

Press `Cmd+P` in Herdr, as in VS Code. On Linux, press `Alt+Space`, then `F`, because `Ctrl+P` stays with the shell and the editors. A popup lists the files of the git project of the focused pane, or of its folder, with a preview.

![Quick open: the typed letters find src/index.js, and the preview shows the file](media/quick-open.png)

Type to filter, and press Enter. The file opens for reading:

1. If the focused pane is a shell at its prompt, the file opens in that pane, in the [code viewer](files.md#view-a-file-of-code). Press `e` to edit the file at the line, in your [editor](files.md#edit-a-file), or `q` to get the shell back.
2. If the focused pane runs Neovim or Vim, the file opens there, so that a person who edits keeps editing.
3. In all other cases, the code viewer opens the file in a split on the right, with the focus on it. When you quit the viewer, the split closes, and the focus returns to the old pane.

The viewer opens at once and shows the git changes of the file, so it is the fast way to read what an agent changed.

`Ctrl+V` opens the file in a new pane on the right, `Alt+V` on the left, `Ctrl+S` below, `Alt+S` above, and `Ctrl+T` in a new tab. The pane closes with the viewer or the editor.

Press `Ctrl+E` in place of Enter to open the file in your editor, not in the viewer. Your editor is `HOPEN_EDITOR`, then `$VISUAL`, then `$EDITOR`, then `nano` or `vi`. See [Edit a file](files.md#edit-a-file). A file that is not text, such as an image, opens in the editor too. `HOPEN_CODE=editor` makes each file of code open in the editor, as before. It still works for now, and it will go in a later release.

A Markdown file (`.md` or `.markdown`) opens in the [Markdown reader](files.md#read-a-markdown-file). It opens in the focused shell at its prompt, or else in a split on the right. Press `Ctrl+E` in place of Enter to open a Markdown file in the editor. The search of the palette and `ff` and `fif` do the same, and a search result starts the reader at the heading of its line, with each match marked. The palette has the same action: "Files: Quick open". Outside Herdr, `hopen --quick-open` opens the file in the viewer or the reader in the same terminal.

`hopen --edit [FILE[:LINE]]` opens a file in your editor at once. With no file, it lists the files of the folder first, as `hopen --find` does. The palette has the action "Files: Edit a file in your editor".

### Quick open a folder

`Cmd+Shift+O` on a Mac, `Ctrl+Shift+O` on Linux, or the prefix, then `Shift+F`, lists the folders of the project, like quick open lists its files. The list skips the folders that `.gitignore` names, and the preview shows the files of a folder. VS Code has no such list: its quick open shows only files.

After Enter, a menu asks what to do with the folder:

- View it in the [folder list of the viewer](files.md#view-a-folder): in the current pane, in a new pane on the right, on the left, below, or above, or in a new tab. This is the first row the first time.
- Go there in the current pane. hopen sends `cd` to the shell of the pane.
- Open a shell there, in a new pane on the right, on the left, below, or above, or in a new tab.

The rows for the current pane show only when the pane is a shell at its prompt. The choice of the last time comes first, so Enter keeps it. `Ctrl+V`, `Alt+V`, `Ctrl+S`, `Alt+S`, and `Ctrl+T` in the list open a shell on the right, on the left, below, above, or in a new tab, with no menu. The palette has the same action: "Files: Quick open a folder: view it, or open a shell there".

### Choose where a program opens

In Herdr, an action that starts a program can open it beside the current pane. For example, keep an agent on the left, and open lazygit or the editor on the right. Press one of these keys instead of Enter:

| Key | The program opens |
|-----|-------------------|
| Enter | In the usual place of the action |
| `Ctrl+V` | In a split on the right of the current pane |
| `Ctrl+S` | In a split below the current pane |
| `Ctrl+T` | In a new tab |

The keys work for these actions: edit a file, read a Markdown file, lazygit, find a file, search in the files, run a task, start an agent, and open a worktree. A worktree opens as a shell in its folder. For another action, the keys work as Enter. In the numbered menu, type the place after the name or the number, for example `edit right`, `3 down`, or `git tab`.

The palette shows only the actions that fit the place. For example, the Git actions show only in a git folder, and the Layout actions only in Herdr.

| Group | Actions |
|-------|---------|
| Recently used | The last 5 actions that you ran. |
| Projects | Open a list. Open this folder in Herdr. Open this folder as its own workspace. Open this session in a new window. Open every list. Show every list. Write a `herdspace.toml` from a VS Code list. |
| Tasks | Run a task of the project of the current folder. |
| Files | Quick open, in Herdr. Go to a folder of the project, or open a shell there, in Herdr. Find a file (`ff`), outside Herdr. Search in the files (`fif`): in Herdr, the result opens like quick open, at its line. Edit a file in your editor. Read a Markdown file, rendered. Choose folders, and search them with the ignored files. |
| Git | lazygit over the pane, or in a new pane or tab. A new worktree for an agent, on a new branch. Open, show, or remove a worktree. |
| Agents | Go to an agent: the blocked and done agents come first. Explain the state of an agent. Start an agent program in a new pane. Show the Herdr integrations, add one for an agent, or remove one. |
| Layout | Split the tab with a template. Split right or down. Zoom the pane. Show every template. Change the text size. |
| Workspace and tabs | A new tab or workspace. Rename the workspace, the tab, or the pane. Close the tab. |
| Sessions | Show the sessions. Stop a session. |
| Network | Show the ports that your programs listen on. |
| herdspace | Show the version. Update herdspace. Change the Ghostty keys, on a client. Choose the editor, on a server. |
| Herdr | Check for a new Herdr version. Reload the Herdr configuration. Show the state of the server. |
| Help | Show the keys. Show the links to the cheat sheet and the docs. |

An action that closes or stops something asks first, and the default answer is no. The palette keeps the names of the last actions in `~/.cache/herdspace/palette-recent`. It keeps no paths, and no text that you typed.

### Two monitors

One Herdr session can show in two windows, for example an agent on one monitor and lazygit on the other. Choose "Projects: Open this session in a new window" in the palette. It prints the command to run in the second window. Each window keeps its own workspace and tab. Both windows show the same panes in the same folder, so no copy of the project exists.

Herdr has open issues about two windows on one session. Until they are fixed, keep the two windows on different tabs while an agent runs:

- A second window can stall on the tab of a running Claude Code: [herdr#5749](https://github.com/herdrdev/herdr/issues/5749).
- After a reconnect, a window can come back on the workspace of the other window: [herdr#5508](https://github.com/herdrdev/herdr/issues/5508).

#### One popup for the whole session

Herdr keeps one popup for a whole session. The popup shows in every window of the session, and it takes the keys of every window. While a popup is open in one window, the popup keys of the other windows cannot open a second popup: the palette (`Cmd+Shift+P`), quick open (`Cmd+P`), and lazygit (`Cmd+Shift+G`) show "Action rejected: popup already open". Close the popup first, in either window (Esc, `q`, or `Ctrl+C`, depending on the program in it), and then press the key again.

herdspace cannot ask "close the other popup and open here" for you. The popup keys use `type = "popup"`, and Herdr refuses them before it starts a command. A key with `type = "shell"` could ask, but Herdr 0.9.5 does not run it while a popup is open: the keys of every window go to the popup, or are dropped, and no key of the configuration runs. Herdr has no call that tells whether a popup is open, and its only popup call, `popup.close`, takes no popup name. The preview release of 2026-12-05 documents no change. The fix is a popup for each window in Herdr itself.

To keep two windows apart, give each window its own session. See [One session for each window](sessions.md#one-session-for-each-window).

A workspace takes its name from the folder of its first pane, so an agent that you start in another folder shows that first name in the sidebar ([herdr#5628](https://github.com/herdrdev/herdr/issues/5628)). To see each agent under its own folder, choose "Projects: Open this folder as its own workspace".

### Docker

When `docker` is installed, the palette has a Docker group. Type `docker` to see its actions. The views only read. The two cleanups ask before they remove anything, and they never remove a container or a volume. The palette has no `docker system prune`, because it also removes the stopped containers, and a stopped container can hold data.

| Action | Command |
|--------|---------|
| Show the services of this folder. Only in a folder with a Compose file. | `docker compose ps` |
| Show the containers | `docker ps --all` |
| Follow the logs of a container. Choose it from a list. The logs show in the popup, and `Ctrl+C` stops them. In a folder with a Compose file, the list has only its containers. | `docker logs --follow` |
| Show the networks and their containers | `docker network ls` |
| Show the disk use of Docker | `docker system df` |
| Show the images | `docker image ls` |
| Show the volumes | `docker volume ls` |
| Clean the build cache. It shows the disk use, asks, and shows the space that it freed. | `docker builder prune` |
| Clean all of the build cache that no build uses now. It frees more space, and the next builds take longer, because Docker builds their layers again. It asks first. | `docker builder prune --all` |
| Remove the untagged images: the images with no name that no container uses. It asks first. | `docker image prune` |
| Open lazydocker. Only when `lazydocker` is installed. See [optional tools](setup.md#optional-tools). | `lazydocker` |

![The Docker group: the containers, with the state in color](media/docker-containers.png)

The output is a table in the popup. Enter closes it, and Esc goes back to the palette.

The logs, lazydocker, btop, ncdu, and the live GPU view are live programs. After you choose one, a short menu asks where it opens: in the popup, in a new pane on the right, on the left, below, or above the current pane, or in a new tab. The place that you chose last time for that program comes first, so Enter keeps it. The first time, the popup comes first. Esc goes back to the palette. In the popup, the program changes only the window where you opened the palette. When it ends, for example with `q` or `Ctrl+C`, Enter closes the popup, and Esc goes back to the palette. To skip the menu, press `Ctrl+V` (right), `Alt+V` (left), `Ctrl+S` (below), `Alt+S` (above), or `Ctrl+T` (new tab) in place of Enter in the palette.

The other actions that open something ask the same question, with no popup row unless they can run in the popup: "Files: Edit a file in your editor", "Files: Read a Markdown file, rendered" (with the popup), "Git: Open lazygit in a new pane or tab", "Agents: Start an agent", and the herdspace actions `update` and `keys`. The first time, a new pane on the right comes first (below for `update` and `keys`). After that, the place of the last time comes first, so a person who works in panes chooses once and then presses Enter. A new pane or tab can move the other windows of the same session too, because Herdr has one focus for all windows of a session. If Docker does not answer, the action says how to start it.

### System

The System group shows the state of the machine. Type `system`, `disk`, `memory`, or `largest` to see its actions. Each action uses the command of the system, Linux or macOS, and only reads.

| Action | Linux | macOS |
|--------|-------|-------|
| Show the disk space. Only local disks, with no memory or system volumes. | `df -h` | `df -h -l` |
| Show the memory use, and the top processes by memory | `/proc/meminfo` | `vm_stat`, `memory_pressure` |
| Show the CPU load and the top processes by CPU | `ps` | `ps` |
| Show the logged-in users | `who` | `who` |
| Show the uptime and the last start | `/proc/uptime` | `sysctl kern.boottime` |
| Show the GPU use. Only when `nvidia-smi` is installed. | `nvidia-smi` | - |
| Watch the GPU live: `nvidia-smi` each second. Only when `nvidia-smi` is installed. `q`, `Esc`, or `Ctrl+C` closes it. | `watch -n 1 nvidia-smi`, or `nvidia-smi -l 1` with no `watch` | - |
| Show the largest folders of the current folder, from big to small, on the same disk | `du -d 1` | `du -d 1` |
| Show the 20 largest files under the current folder | a walk of the folder | a walk of the folder |
| Show the IP addresses | `ip -brief address` | `ifconfig` |
| Show the recent logins | `last` | `last` |
| Show the system and kernel version | `/etc/os-release`, `uname` | `sw_vers`, `uname` |
| Show the failed services. Only with systemd. | `systemctl --failed` | - |
| Show the recent errors of the system log, since the last start. Only with systemd. | `journalctl -p err -b` | - |
| Explore the disk use with ncdu, read-only: here, your home folder, or the whole disk. Only when `ncdu` is installed. See [optional tools](setup.md#optional-tools). | `ncdu -x -r` | `ncdu -x -r`, with the Data volume for the whole disk |
| Free space here with ncdu. In ncdu, `d` deletes the chosen file or folder after a question. | `ncdu -x` | `ncdu -x` |
| Open btop, a live view of the machine. Only when `btop` is installed. See [optional tools](setup.md#optional-tools). | `btop` | `btop` |

![The System group: the memory use and the top processes](media/system-memory.png)

The memory view is one summary on both systems: the total, the used memory, the cached files, the used swap, and the free part.

## Use a VS Code workspace file

If you use VS Code, you can keep one list for VS Code and Herdr. `hopen` reads a VS Code workspace file at `~/<name>.code-workspace` or at `~/<name>/<name>.code-workspace`. Each folder of the file becomes a workspace. The settings go in the `settings` block, and VS Code ignores them:

```json
{
  "folders": [
    { "name": "website", "path": "./code/website" },
    { "name": "api", "path": "./code/api" }
  ],
  "settings": {
    "hopen.template": "agent",
    "hopen.templates": { "website": "code" },
    "hopen.onOpen": { "website": "npm install" },
    "hopen.env": { "website": { "PORT": "3000" } },
    "hopen.tasks": { "website": { "test": "npm test" } },
    "hopen.tabs": { "website": [ { "name": "logs", "run": "tail -f log/dev.log" } ] }
  }
}
```

| VS Code setting | `herdspace.toml` key |
|-----------------|----------------------|
| `hopen.session` | `session` |
| `hopen.template` | `template`, at the top |
| `hopen.templates` | `template`, in a project |
| `hopen.parentWorkspace` | `parent_workspace` |
| `hopen.onOpen` | `on_open` |
| `hopen.env` | `env` |
| `hopen.envFile` | `env_file` |
| `hopen.tasks` | `tasks` |
| `hopen.tabs` | `tabs` |
| `hopen.icon` | `icon` |

A setting for one folder uses the name of the folder. A setting for the parent workspace uses the name of the session. A VS Code workspace file also works with a Python 3 that is older than 3.11.

A workspace file in another place, or with a name that is not the name of its folder, opens with its path:

```bash
hopen project-name.code-workspace
```

`hopen .` also uses the workspace file of the current folder, if the folder has only one. With more than one, give the file name.

To change to a `herdspace.toml` list, run this command. `hopen` then uses the new file, and it prints a warning about the old one until you remove it:

```bash
hopen --convert my-projects
```

## Commands and values from a list

A list file can come from another person, for example in a repository that you clone. For that reason, `hopen` asks before it uses the commands and environment values of a list:

1. The first time, `hopen` shows each command and value, and asks "Use them?". The default answer is no. For an env file, it shows the file and its values, but it hides a value whose name looks like a secret, for example `API_TOKEN` or `DB_PASSWORD`.
2. If you answer yes, `hopen` saves a checksum of the list file in `~/.local/state/hopen/trusted.tsv`. A later run uses the commands and values with no question.
3. After each change to the list file or to the values of its env files, `hopen` asks again.

With no answer, `hopen` still opens the workspaces, but it runs no command and sets no value from the list. With no terminal, for example in a script, add `--trust` to approve the list.

## Session names

The name of the session comes from the file name, or the folder name for `herdspace.toml`. `hopen.session` and `session` can set another name. A list that only claims a name never takes over a list whose own file or folder has that name. `hopen` skips the claiming list, and it prints a warning. If two lists claim one name and no list has it as its own, `hopen` skips both, and it names them.

## Shell completion

Press Tab after `hopen` to complete a list name, an option, or a template name after `--template` and `--apply`. The server setup turns it on for zsh. After an install of only `hopen`, add one of these lines to your shell startup file.

For zsh, in `~/.zshrc`, after `compinit` or Oh My Zsh:

```bash
source <(hopen --completion zsh)
```

For bash, in `~/.bashrc`:

```bash
source <(hopen --completion bash)
```

## Python for herdspace.toml

`hopen` reads a `herdspace.toml` list with Python 3.11 or later. It uses `python3` if that is new enough, or else the newest of `python3.14`, `python3.13`, `python3.12`, and `python3.11` that it finds. A VS Code workspace file works with an older Python 3.

| System | Command |
|--------|---------|
| macOS | `brew install python` |
| Debian or Ubuntu, with `sudo` | `sudo apt-get install python3.11` |
| Any Linux, for your account only, with no `sudo` | See the steps below. |

On a shared server, you can install Python for your account only with [uv](https://docs.astral.sh/uv/). It writes only to your home folder, and it does not change the `python3` of the system or of other accounts:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv python install 3.12
```

uv puts `python3.12` in `~/.local/bin`, which the herdspace shell adds to the `PATH`, and `hopen` finds it. Open a new shell, and run `hopen --list` to make sure that `hopen` reads your list.

A `hopen` of release 0.6.1 or earlier uses only `python3`. For such a release, also make `python3` and `python` in `~/.local/bin` point to the new Python, for your account only. `--default` is an experimental option of uv, see [Python versions](https://docs.astral.sh/uv/concepts/python-versions/) in the uv docs:

```bash
uv python install 3.12 --default
```

## Install only hopen

On a machine that has Herdr already, you can install `hopen` and its templates without the rest of the setup. You need curl and Python 3.11 or later. A VS Code workspace file also works with an older Python 3:

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/install.sh | bash
```

`install.sh` copies `hopen` to `~/.local/bin` and the templates to `~/.config/hopen/templates`, after a checksum check.

## Update hopen

Run the install command again. It installs the newest release. `install.sh` keeps a template that you changed, and it writes the new version next to it as `<name>.layout.new`.

## Remove hopen

Run the install command with `--uninstall`. It keeps your templates:

```bash
curl -fsSL https://github.com/MussaCharles/herdspace/releases/latest/download/install.sh | bash -s -- --uninstall
```
