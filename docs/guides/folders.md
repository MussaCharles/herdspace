# Working with folders and the project tree

[Guides](README.md) · [Documentation index](../README.md) · [Words](../cheat-sheet.md#words)

Scope: open the tree of the current folder, move in it, open files from it, see what changed, and look at one folder as a list.

Goal: get a tree of the folder on the left, and open its files on the right, as in VS Code. The tree only reads. It never changes a file.

## Open the whole tree of the current folder

1. Go to the pane that works in your project folder.
2. Press `Cmd+B` on a Mac, or `Ctrl+Shift+B` on Linux. `Alt+Space`, then `E` also works (the scrollback in `$EDITOR` is on `Alt+Space`, then `Shift+E`). The palette action is "Layout: Show, focus, or hide the project tree on the left".
3. The tree opens in a new pane on the left, and it has the focus. It opens the folders down to the folder of your pane.

The tree starts at the top of the git repository that holds your folder. If the folder is in no repository, the tree starts at the folder itself. Each file shows its git state as a color and a letter at the right: `A` added, `M` changed, `?` not known to git, `D` deleted, `U` conflict, and `!` ignored.

![The project tree with a file icon before each file and folder, and the git marks at the right](../media/tree-icons.png)

## Move in the tree

| Job | Keys |
|-----|------|
| Move down and up | `j` and `k`, or the arrow keys, or the mouse wheel |
| Open a folder, or close it | `l` or the right arrow, `h` or the left arrow, or one click on the folder |
| Jump to the top or the end | `g`, `G` |
| Find a file by name | `/` (quick open: the tree pane gets wider while you search) |
| Copy the path of a row | `yp` (full path) or `yP` (from the top of the tree) |
| Show the keys (in a small pane, `Space` shows the next page of the box) | `?`, `F1`, or `g?` |

## Open a file from the tree

1. Move to a file, and press `Enter`, or click the row once.
2. The file opens in the [code viewer](viewer.md) in a pane next to the tree. A Markdown file opens in the [reader](markdown.md).
3. Press `Enter` on another file. It shows in the same pane, like the preview tab of VS Code, so panes do not pile up.
4. To keep a file in its own pane, press `p` on it in the tree, or press `p` in the viewer. The next `Enter` then opens a new viewer.
5. To choose where a file opens, press `o`. A menu offers a new pane on any side or a new tab.
6. To find a file by name, press `/`. The tree pane gets wider for the search. `Esc` closes it, and the tree has its old width back.

## Let the tree follow the viewer

1. Open a file in the viewer, from the tree, from quick open, or from a search.
2. The tree opens the folders down to that file, scrolls to it, and puts its cursor on the file. The focus stays in the viewer.
3. Move the focus to another viewer pane of the tab. The tree follows the file of that pane.
4. To stop this, run `hopen --auto-reveal off`, or choose "Layout: Make the project tree follow the file of the viewer, or not" in the palette.

## See what changed

- Press `b` to show only the files that your branch changed, with their line counts, against the default branch. Press `b` again to go back to the whole tree.
- Press `d` on a file to show its git diff in a pane next to the tree. Press `Enter` in that pane to close it.
- Press `r` to read the tree again. It also updates by itself when a file or git changes.

## Close the tree

Press `q` in the tree. The tree key is a switch. With no tree, it opens one. With a tree that has no focus, it moves the focus there. With the focus in the tree, it closes it.

## View one folder as a list

For a flat list of one folder, with its git marks, press `Cmd+Shift+O` on a Mac or `Ctrl+Shift+O` on Linux. Choose a folder, and then choose "view it". The list shows files and folders, and `Enter`, or one click, opens a file in the viewer or goes into a folder. `q` or `Backspace` in the viewer comes back to the list. In the shell, `hopen --view FOLDER` does the same.

## Go further

- [The project tree](../files.md#the-project-tree): every detail, the key table, and the speed rules.
- [The project tree follows the viewer](../files.md#the-project-tree-follows-the-viewer): the setting and how it works.
- [View a folder](../files.md#view-a-folder): the keys of the folder list.
- [Quick open a folder](../hopen.md#quick-open-a-folder): the menu after you choose a folder.
- [File icons](../files.md#file-icons): turn the icons on or off.
- [From VS Code](../vscode.md): the herdspace key for each VS Code action.
