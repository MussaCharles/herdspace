# Working with Markdown

[Guides](README.md) · [Documentation index](../README.md) · [Words](../cheat-sheet.md#words)

Scope: read a Markdown file rendered, with its images and its contents, search it, follow links, and switch to the source.

The reader shows a Markdown file as formatted text, with its images, in the terminal. It never changes the file, and it shows new text when the file changes, for example while an agent writes it.

## Open a Markdown file

Quick open, the project tree, the search, and the Open picker open a Markdown file in the reader by themselves. In the shell, run `hopen --read FILE`. The palette action is "Files: Read a Markdown file, rendered". It asks where the reader opens.

![The reader: the README of herdspace with its contents on the left and its images in a grid](../media/reader.png)

## Move in the file

| Job | Keys |
|-----|------|
| Scroll | `j` and `k`, `Space` and `b`, `d` and `u`, or the wheel |
| Go to the top, or the end | `g`, `G` |
| Go to the next, or the previous heading | `]`, `[` |
| Go to a heading from a list | `gs` |
| Search | `/`, then `n` and `N`. `Esc` clears it. |

## Use the contents

On a wide terminal, a table of contents shows on the left. `t` shows or hides it. `h` or `Tab` moves the focus to it, and then `j` and `k` move through the headings while the text follows. `l`, `Enter`, or `Esc` go back to the text. `<` and `>` change its width.

![The reader: the contents on the left, and a search with each result marked](../media/reader-search.png)

## Images, diagrams, and links

Images show in Ghostty and in other terminals that support the Kitty graphics protocol. `+` and `-` change their size. A Mermaid diagram shows as a picture when mermaid-cli is installed (`herdspace add mermaid-cli`), and as source otherwise. To open a link, click it, or press `o` and the letter on the link. `Alt+Left` or `Backspace` goes back.

## Switch to the source

Press `m` to see the same file as code in the [viewer](viewer.md), at the same place, with the git changes. `m` or `q` there comes back to the reader. The palette action "Files: View the source of a Markdown file, with its git changes (m switches in the reader)" opens the source directly. To change the file, press `e` (see [Working with your editor](editor.md)).

## Go further

- [Read a Markdown file](../files.md#read-a-markdown-file): every key, the image rules, and the cache.
- [The Markdown reader keys](../keyboard-shortcuts.md#the-markdown-reader)
- [Optional tools](../setup.md#optional-tools): mermaid-cli.
