# Screenshots and videos

The scripts of `tests/` record the images and videos of `docs/media` with real Ghostty and real key presses, in containers. Run each one in the background with a log, and watch the log, so that a stop shows. Look at each file before you copy it to `docs/media`.

## The scripts

| Script | What it records |
|--------|-----------------|
| `tests/capture-media.sh` | The README grid, the videos, the palette (`palette_shot QUERY NAME KEYS` takes one result), the Docker group, and the templates. The files go to `tests/.work/media`. |
| `tests/shot-reader.sh` | `hopen --read`. `WIDE=1` opens a window 300 cells wide for `reader-wide.png`. |
| `tests/shot-viewer.sh` | `hopen --view` on a sample repository: syntax colors, the git changes and their three modes, the mouse selection, search, symbols, the outline, folds, blame, the syntax styles, and the folder view. Its header names each file. |
| `tests/shot-icons.sh`, `tests/shot-themes.sh` | The file icons, and the themes in the dark and the light mode. A light theme needs the Ghostty colors of the theme (`GHOSTTY_EXTRA`), because Herdr does not paint the background of a pane. |
| `tests/shot-workspaces.sh`, `tests/shot-open.sh` | The workspace icons, and the Open picker. |
| `tests/run-client-linux.sh` | The screenshots of lazygit and the real key presses of the client. |

From a git worktree, a script runs from a clone in a temporary folder, and the shots stay in that clone: the script prints its path. A screenshot with no Ghostty window fails at once, and a window can fail to open for one script and not for the next: read the log, and run it again.

## Rules for the media

- The Docker group uses a throwaway `docker:dind` container, so the screenshots show only sample containers (web, api, db, cache, and two jobs), never the containers of your machine. The server container has the host name `my-server`, so no random id shows in the title.
- The README shows a 3x3 grid of screenshots in an HTML table: keep 9 images, one for each main feature, with a short caption. The grid shows features, not templates. The screenshots of the templates are only in `docs/templates.md`, and the README links to that page. The other screenshots stay in the guides.
- A GIF plays 3 times faster than the recording (`SPEED` changes it). The workspace video of the README plays at 1.5 times.
- A pull request that changes something a person sees has screenshots in its description. Host them on the branch `pr-media` (an orphan branch, not in the history of main), in a folder for the feature, and link them by their raw URL.
- Take screenshots only in the containers, with sample files. Look at each one before you attach it: no real home path, host name, user name, session name, or private repository.
