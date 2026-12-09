# Working with workspaces and the Open action

[Guides](README.md) · [Documentation index](../README.md) · [Words](../cheat-sheet.md#words)

Scope: open a folder, a `herdspace.toml` list, or a VS Code `.code-workspace` file as Herdr workspaces, use the Open picker, and read the workspace icons.

A workspace in Herdr is one project. A session holds many workspaces. A list is a file that names the projects of a session: `herdspace.toml` first, or a VS Code workspace file.

## Open one folder

Run `hopen .` in the folder, like `code .` in VS Code. The folder opens as one workspace in a session with the name of the folder. A path with a `/` also works, for example `hopen ~/code/api`.

## Open a list of projects

1. Make a folder with the name of the session, for example `~/my-projects`, and a file `herdspace.toml` in it:

   ```toml
   [[project]]
   name = "website"
   path = "~/code/website"

   [[project]]
   name = "api"
   path = "~/code/api"
   ```

2. Run `hopen my-projects`. Each project becomes a workspace, and `hopen` attaches to the session.
3. Run `hopen` again at any time. It starts a stopped session and adds only the new projects. It closes nothing.

If you use VS Code, `hopen` also reads `~/my-projects.code-workspace`, and `hopen --convert my-projects` writes a `herdspace.toml` from it.

![Open the command palette, quick open a file in the viewer, and go to another project](../media/workspace.gif)

## Use the Open action

Press `Cmd+O` on a Mac, or `Alt+Space`, then `Shift+O` on Linux. The palette action is "Projects: Open a file, a folder, or a workspace". It works like File > Open, Open Folder, and Open Recent of VS Code.

![The Open picker: the folders of a project folder, with their icons](../media/open-picker.png)

- `Enter` on a folder goes into it. `Enter` on a file opens it in the viewer or the reader. `Enter` on a `herdspace.toml` or a `.code-workspace` file opens its workspaces.
- `Tab` or `Ctrl+O` opens the folder under the cursor as a workspace, with the project tree on the left.
- Type to filter. Type a path that ends with `/` to go there. `Ctrl+R` shows the recent list.

## Read the workspace icons

Each workspace has an icon before its name in the Herdr sidebar: layers for a project of a `herdspace.toml`, the VS Code icon for a project of a workspace file, and a folder for one folder. A project can set its own with `icon = "🌐"`. `hopen --icons off` turns the icons off.

![The Herdr sidebar: an icon before the name of each workspace that hopen opened](../media/workspace-icons.png)

## Start each project with a template

Add `template = "code"` to a list, or run `hopen my-projects --template code`. See [Working with panes, tabs, and layouts](panes.md#use-a-template).

## Go further

- [Write a list](../hopen.md#write-a-list) and [Settings](../hopen.md#settings): `on_open`, `env`, `tasks`, `tabs`, and more.
- [Open a file, a folder, or a workspace](../hopen.md#open-a-file-a-folder-or-a-workspace): the key table of the picker.
- [Workspace icons](../hopen.md#workspace-icons)
- [Use a VS Code workspace file](../hopen.md#use-a-vs-code-workspace-file)
- [Commands and values from a list](../hopen.md#commands-and-values-from-a-list): why `hopen` asks before it runs a command of a list.
