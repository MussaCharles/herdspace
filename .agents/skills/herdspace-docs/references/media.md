# Screenshots and videos

The scripts of `tests/` record the images and videos of `docs/media` with real Ghostty and real key presses, in containers. Run each one in the background with a log, and watch the log, so that a stop shows. Look at each file before you copy it to `docs/media`.

## The scripts

| Script | What it records |
|--------|-----------------|
| `tests/capture-media.sh` | The README grid, the videos, the palette (`palette_shot QUERY NAME KEYS` takes one result), the Docker group, and the templates. The files go to `tests/.work/media`. |
| `tests/shot-reader.sh` | `hopen --read`. `WIDE=1` opens a window 300 cells wide for `reader-wide.png`. |
| `tests/shot-tree.sh` | The project tree on a sample project: the search, one click, and the reveal of a deep file. `SHOTS=search`, `click`, or `reveal` takes one part. |
| `tests/shot-viewer.sh` | `hopen --view` on a sample repository: syntax colors, the git changes and their three modes, the mouse selection, search, symbols, the outline, folds, blame, the three syntax styles, and the folder view. Its header names each file. |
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
- Keep each image small: reduce the colors before you copy it. `magick in.png -colors 128 -define png:compression-level=9 out.png` takes a viewer screenshot from about 300 KB to about 75 KB, and the text stays sharp. Look at the result.
- An image that no doc uses is deleted, but a file that a test uses stays. `docs/media/neovim.png`, `docker-disk.png`, and `ports.png` are fixtures of `tests/reader-images.md`.

## Lessons from a slow `tests/shot-viewer.sh`

- A full run of `tests/shot-viewer.sh` takes about 6 minutes on a Mac with Docker (1.5 minutes of setup, then about 55 shots and 120 keys, each with a fixed wait of 2 to 4 seconds). It is not stuck. Run it in the background with a log, and watch the log. `SHOTS=symbols`, `SHOTS=blame`, `SHOTS=style`, or `SHOTS=folder` take 2 minutes or less.
- The real fault was a lost Ghostty window, not a slow machine. On 2026-12-10, about one run in three lost its window right after Herdr drew its first frame, in `shot-viewer.sh`, `shot-reader.sh`, and `capture-media.sh` alike. The Herdr client log on the server (`~/.config/herdr/herdr-client.log`) said `failed to present client frame: I/O error` 40 ms after the handshake, the `ssh` of the window was a zombie, and `pgrep ghostty` found nothing. Ghostty exits with no line in its own log, and the same script passed when it ran again. The cause of the exit is not known. Before the fix, each later `shot` failed alone and each key still waited its fixed time, so a lost window cost the whole run (6 minutes) before the first `FAIL` showed. Now `shot` stops the script at once with `RESULT exit=1`, and prints the end of the Ghostty log. Run the script again.
- To find a fault like this, do not retry. Keep the containers alive (the script removes them at its end, so stop the script early or add a `sleep` to a copy), then read `docker exec` output: `pgrep ghostty` on the client, and the Herdr logs on the server. A copy of the script that is cut at the first shot is a quick way to find which step fails.
- `tests/capture-media.sh` takes about 9 minutes. Its `focus_ws` finds no workspace on 2026-12-10 (`IndexError` in its Python line), so each `template-*` screenshot is the same picture of the first workspace. Do not copy the `template-*` files until that is fixed. The GIFs, `palette.png`, `quick-open.png`, and `search.png` of the same run are good.
