# The keys of the viewer, the tree, and the reader

The keys of the screens that read files. They only read: no key changes a file. `F1` or `g?` shows the keys of the viewer on the screen. In the tree, `?`, `F1`, and `g?` show its keys. In a window of 80 columns or more the box has two columns, and in a pane that is too small for every key it has pages: `Space` shows the next page, `b` the page before, and any other key closes the box. The moving keys `Ctrl+F` and `Ctrl+B` (a page) and `Ctrl+D` and `Ctrl+U` (half a page) work in the viewer, the folder view, the reader, and the tree.

## The code viewer (`hopen --view FILE`)

| Task | Keys |
|------|------|
| Move | `j` and `k` (a line), `space` and `b` (a page), `d` and `u` (half a page), `g` and `G` (top and end), `h`, `l`, and `0` (left, right, start of the line), the mouse wheel |
| Search the file | `/` forward, `?` back, `n` and `N` for the next and the previous match. An empty answer repeats the last search. The search goes round the end of the file. |
| Go to a line | `:` or `Ctrl+G`, then a number (`$` is the last line) |
| Go to a symbol (a function, a class, a heading, a key of a YAML, TOML, or JSON file) | `gs` opens a list that you filter while you type. `]]` and `[[` go to the next and the previous symbol of the top level. No language server runs. |
| Show the outline | `go` shows a pane of the symbols at the right. `Tab` moves into it, `Esc` goes back. |
| Fold the code | `za` toggles, `zc` closes, `zo` opens, `zM` closes all, `zR` opens all. A search or a jump opens the fold that hides its line. |
| Go to the next or the previous git change | `]` and `[` (one `]` at a time: two in a row go to a symbol) |
| Change how the git changes show | `D` goes through the full diff, the backgrounds only, and the strip only. `c` switches between the changes since the last commit and the changes that are not staged. |
| Show the blame of a line | `gb` shows the author, the age, and the subject of the commit of the chosen line, after its text. `gb` again hides it. `gB` shows the whole commit with its diff for the file. |
| Copy | `yy` the line, `yp` the absolute path, `yP` the path relative to the folder, `yl` the path and line (`path:line`), `yL` the same with the relative path. `v` starts a selection of lines, the movement keys change its end, and `y` copies it. |
| Copy with the mouse | Drag with the left button. The text goes to the clipboard when you let go (over SSH too, through the terminal). A double click selects a word, a triple click a line. Shift and drag is the selection of the terminal. |
| Open the editor at the line | `e` |
| Keep this file in its own pane | `p`. By default, the files that the tree opens share one viewer pane. |
| Go back to the folder list | `Backspace` |
| Load the file again | `r` (the viewer also reloads by itself when the file changes, and keeps your place) |
| Quit | `q` |
| Show a Markdown file rendered | `m` (and `m` again for the source) |
| Choose the syntax colors | The palette action "Layout: Choose the syntax colors of the viewer" (`herdspace` or `neovim`) |

The path at the top is clickable: a click on a folder of the path shows that folder.

## The folder view (`hopen --view FOLDER`)

`j` and `k` move. `Enter`, `l`, or the right arrow opens a file in the viewer, or goes into a folder. `h`, the left arrow, `Backspace`, or `-` goes up a folder. `/`, `n`, and `N` search the names. `i` shows the entries that `.gitignore` names. `e` edits, `r` loads again, and `q` quits.

## The project tree (`hopen --tree`)

The tree is a pane on the left, beside the agent, for the git repository of the pane. Each file shows its git state with a color and a letter, and a folder shows the changes inside it. `Cmd+B` (Mac), `Ctrl+Shift+B` (Linux), or the prefix and then `E` opens it, focuses it, or closes it.

| Task | Keys |
|------|------|
| Move | `j` and `k`, `space` and `PageUp` (or `Ctrl+B`) for a page, `g` and `G`. In the tree, `b` is not a page key: it shows the branch changes. |
| Open or close a folder | `l` or the right arrow opens, `h` or the left arrow closes |
| Show a file | `Enter`. The file shows in one reused viewer pane, as the preview tab of VS Code does, so the next `Enter` replaces it. |
| Show a file in its own pane | `p` |
| Choose where a file opens | `o` |
| Find a file by name | `/` |
| Show the git diff of the file | `d` |
| Compare with the default branch, in place of the last commit | `b` |
| Copy a path | `yp` the absolute path, `yP` the relative path |
| Load again | `r` |
| Close | `q` |

## The Markdown reader (`hopen --read FILE`)

| Task | Keys |
|------|------|
| Move | `j` and `k`, `space` and `b`, `d` and `u`, `g` and `G` |
| Search | `/`, `n`, and `N` |
| Go to the next or the previous heading | `]` and `[`. `gs` lists the headings, filtered while you type. |
| Show or focus the contents | `t`. `h` or `Tab` goes to the contents, and then `j` and `k` move. `<` and `>` change its width. |
| Change the text width | `w` |
| Make the images and diagrams bigger or smaller | `+` and `-` (50% to 400%) |
| Open a link | A click, or `o` and the letter on the link. A Markdown file opens in the reader, a file of code in the viewer, and a web link in the browser (over SSH, it goes to your clipboard). |
| Go back or forward after a link | `Alt+Left` or `Backspace`, and `Alt+Right` |
| Copy and select | The same as the viewer: `yy`, `yp`, `yl`, `v`, and a drag. `ys` copies the Markdown source. |
| Show the source | `m` |
| Edit, or quit | `e`, and `q` |
