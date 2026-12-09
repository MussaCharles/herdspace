"""The Help group of the command palette."""
from .. import prefix
from . import then_wait

# The keys that a person uses most. {p} is the prefix of Herdr.
KEYS = '''  Herdr (Mac / Linux)
    New tab, close tab           Cmd+T, Cmd+W      / Ctrl+Shift+T, Ctrl+Shift+W
    Go to anything               Cmd+K             / Ctrl+Shift+K
    Command palette              Cmd+Shift+P       / Ctrl+Shift+P
    lazygit over the pane        Cmd+Shift+G       / Ctrl+Shift+G
    Previous or next tab         Ctrl+Left, Ctrl+Right
    Previous or next workspace   Ctrl+Up, Ctrl+Down
    Next or previous pane        Alt+Up, Alt+Down
    Split right, split down      {p} V, {p} -
    Zoom the pane                {p} Z
    Quick open a file            Cmd+P             / {p} F
    Open a file, folder, or workspace  Cmd+O       / {p} Shift+O
    Quick open a folder          Cmd+Shift+O       / Ctrl+Shift+O, or {p} Shift+F
    Show or hide the terminal    Cmd+J             / Ctrl+Shift+J, or {p} T
    Show or hide the project tree  Cmd+B           / Ctrl+Shift+B, or {p} E
    Close the pane               {p} X
    Leave, keep everything       {p} Q
  In the viewer, the reader, the tree, and the pickers
    Show the keys of the program  F1 (the viewer also g?, the others also ?)
  Shell
    Find a file, search text     ff, fif TEXT
    View a file of code          hopen --view FILE
    View a folder                hopen --view FOLDER
    Jump to a folder             z NAME, zi
  Ghostty
    Text bigger, smaller, reset  Cmd+=, Cmd+-, Cmd+0 / Ctrl+=, Ctrl+-, Ctrl+0
  Ghostty (outside Herdr)
    New tab, clear the screen    Cmd+Option+T, Cmd+Option+K / Ctrl+Alt+Shift+T'''

DOCS = ("  The cheat sheet:  https://github.com/MussaCharles/herdspace/blob/main/docs/cheat-sheet.md\n"
        "  The docs:         https://github.com/MussaCharles/herdspace/blob/main/docs/README.md")


def items(ctx):
    ctx.add("keys-help", "Help", "Show the keys")
    ctx.add("docs", "Help", "Show the links to the cheat sheet and the docs", "herdspace help")


ACTIONS = {
    "keys-help": lambda ctx, action: then_wait(lambda: print(KEYS.format(p=prefix.now(ctx.home)))),
    "docs": lambda ctx, action: then_wait(lambda: print(DOCS)),
}
