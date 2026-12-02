# Theme and colors

Scope: choose the light or dark mode, change the theme of Herdr and its accent color, from the command palette or with a command.

herdspace sets the Herdr theme `dracula`, with its own colors for the agent states. The accent color is the color of the headers and the highlights of Herdr. By default, it is the color of the theme.

## Choose the light or dark mode

herdspace has three modes. The default is `dark`.

| Mode | What it does |
|------|--------------|
| `dark` | Herdr uses the theme of the dark mode, `dracula` by default. |
| `light` | Herdr uses the theme of the light mode, `catppuccin-latte` by default. |
| `auto` | Herdr follows the light or dark mode of the computer that you type on. It changes the theme when the computer changes its mode. |

1. Open the command palette: `Cmd+Shift+P` on a Mac, `Ctrl+Shift+P` on Linux.
2. Choose "herdspace: Change the light or dark mode". The right side of the row shows the current mode.
3. Choose `auto`, `light`, or `dark`.

You can also run the command on the server:

```bash
herdspace mode auto
```

`herdspace mode` with no mode shows the current mode and the theme of each mode.

In the `auto` mode, Herdr learns the mode from the terminal of the client: Ghostty tells each program when the computer changes its mode. The menus and the results of `hopen` then keep the text and background colors of the pane, and use colors that you can read on a light and on a dark theme. In the `light` mode, they use darker colors, made for the light themes.

## Change the theme

Each mode has its own theme. A light theme, such as `one-light`, is the theme of the light mode, and a dark theme, such as `nord`, is the theme of the dark mode. The light themes of Herdr are `catppuccin-latte`, `tokyo-night-day`, `gruvbox-light`, `one-light`, `solarized-light`, `kanagawa-lotus`, and `rose-pine-dawn`.

1. Open the command palette.
2. Choose "herdspace: Change the Herdr theme". The right side of the row shows the current theme.
3. Choose a theme in the list. Each theme has a sample of its background and its accent. "Random" chooses a theme of the same kind that is not the current one.

The theme changes at once in each running session. You can also run the command:

```bash
herdspace theme nord
```

In the `light` mode, a dark theme changes the mode to `dark`, and in the `dark` mode, a light theme changes the mode to `light`, so that you see the new theme at once. In the `auto` mode, the mode stays. `herdspace theme` with no name shows the mode, the theme of each mode, and the list. `herdspace theme random` chooses a theme for you. `herdspace theme default` goes back to `dracula` and `catppuccin-latte`.

## Change the accent color

1. Open the command palette.
2. Choose "herdspace: Change the Herdr accent color". The right side of the row shows the current color.
3. Choose a color in the list. Each color has a sample. "Random" chooses a color that is not the current one, and "Default" uses the color of the theme again.

You can also run the command, with a name of the list or a `#rrggbb` value:

```bash
herdspace color pink
```

The colors of the list are red, orange, yellow, green, teal, cyan, blue, purple, and pink. `herdspace color` with no color shows the current color. `herdspace color random` chooses one for you, and `herdspace color default` uses the color of the theme.

## What stays after an update

Each choice is in a file of `~/.config/herdspace/`: `mode`, `theme` (the dark mode), `theme-light`, and `accent`. The setup writes the saved choices into `~/.config/herdr/config.toml`, so an update of herdspace keeps them and asks no question about the file. The [prefix key](keyboard-shortcuts.md#the-prefix-key) works the same way. `herdspace uninstall` removes the files.

The popups of `hopen`, such as the palette and quick open, keep the herdspace colors of the mode with each theme. The results of the palette, such as the disk use or the state of a container, use color for meaning: green is good, yellow is a warning, and red is a problem. See [Colors of the results](hopen.md#colors-of-the-results).
