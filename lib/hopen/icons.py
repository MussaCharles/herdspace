"""File and folder icons for the project tree, the folder view, and quick open.

An icon is a Nerd Font glyph, as in Neovim file trees (nvim-web-devicons) and
the file icon themes of VS Code. Ghostty draws these glyphs with no patched
font, because it ships the Nerd Font symbols.

The lookup is a dictionary lookup in tables that load with the module. No file
is read to choose an icon. A file gets its icon from its name first
(Dockerfile, package.json, README.md, .gitignore), then from its extension. A
folder gets the closed or the open folder, and a few folders have their own
icon (.git, .github, node_modules, src, tests, docs).

Each icon has a color family, for example "blue" or "yellow", and no color of
its own. mode.ICONS says which color of the palette each family is, so the
colors come from one place and follow the palette of the mode (and later, of
the theme).

The setting: HOPEN_ICONS=on|off|auto in the environment wins. Else the file
icons of the hopen configuration folder holds on, off, or auto, which
"hopen --icons" writes. auto (the default) shows the icons in a terminal that
draws them: Ghostty, and a Herdr pane (herdspace sets up Ghostty as the
terminal of Herdr, the same rule as the images of the reader). Over SSH from
a terminal that is not known, the icons stay off.

Nerd Fonts 3.5.1 names each glyph in the comment of its row.
"""
import os

CHOICES = ("on", "off", "auto")
FILE = "icons"  # In the hopen configuration folder.
FOLDER = ""  # nf-custom-folder
FOLDER_OPEN = ""  # nf-custom-folder_open
FILE_PLAIN = ""  # nf-fa-file
FOLDER_FAMILY = "folder"
FILE_FAMILY = "gray"
LIST = "\uebd2"  # nf-cod-layers
WORKSPACE = "\ue70c"  # nf-dev-visualstudio
# The color families. mode.ICONS maps each family to a color of the palette.
FAMILIES = ("blue", "cyan", "green", "yellow", "orange", "red", "purple", "pink", "gray", "folder")


def _expand(rows):
    """{key: (glyph, family)} from rows of (keys separated by spaces, glyph, family)."""
    found = {}
    for keys, glyph, family in rows:
        for key in keys.split():
            found[key] = (glyph, family)
    return found


# The extension, with no dot and in lower case.
EXTENSIONS = _expand([
    ("py pyi pyw pyc", "\ue606", "yellow"),  # seti-python
    ("js mjs cjs", "\ue60c", "yellow"),  # seti-javascript
    ("jsx tsx", "\ue625", "cyan"),  # seti-react
    ("ts mts cts", "\ue628", "blue"),  # seti-typescript
    ("json jsonc json5", "\ue60b", "yellow"),  # seti-json
    ("html htm xhtml", "\ue60e", "orange"),  # seti-html
    ("css", "\ue614", "blue"),  # seti-css
    ("scss sass", "\ue603", "pink"),  # seti-sass
    ("less", "\uf121", "blue"),  # fa-code
    ("md markdown mdx rst", "\ue609", "cyan"),  # seti-markdown
    ("rs", "\ue68b", "orange"),  # seti-rust
    ("go", "\ue627", "cyan"),  # seti-go
    ("java jar", "\ue66d", "red"),  # seti-java
    ("kt kts", "\ue634", "purple"),  # seti-kotlin
    ("swift", "\ue699", "orange"),  # seti-swift
    ("c", "\ue649", "blue"),  # seti-c
    ("h hpp hh", "\ue61e", "purple"),  # custom-c
    ("cpp cc cxx c++", "\ue646", "blue"),  # seti-cpp
    ("cs", "\ue648", "purple"),  # seti-c_sharp
    ("rb erb rake gemspec", "\ue605", "red"),  # seti-ruby
    ("php", "\ue608", "purple"),  # seti-php
    ("lua", "\ue620", "blue"),  # seti-lua
    ("sh bash zsh fish ksh", "\ue691", "green"),  # seti-shell
    ("pl pm", "\ue67e", "blue"),  # seti-perl
    ("r", "\ue68a", "blue"),  # seti-r
    ("dart", "\ue64c", "cyan"),  # seti-dart
    ("sql", "\ue64d", "gray"),  # seti-db
    ("db sqlite sqlite3", "\ue706", "gray"),  # dev-database
    ("vue", "\ue6a0", "green"),  # seti-vue
    ("svelte", "\ue697", "orange"),  # seti-svelte
    ("ex exs", "\ue62d", "purple"),  # seti-elixir
    ("hs lhs", "\ue61f", "purple"),  # seti-haskell
    ("scala sbt", "\ue68e", "red"),  # seti-scala
    ("clj cljs cljc", "\ue642", "green"),  # seti-clojure
    ("zig", "\ue6a9", "orange"),  # seti-zig
    ("jl", "\ue624", "purple"),  # seti-julia
    ("ml mli", "\ue67a", "orange"),  # seti-ocaml
    ("nim", "\ue677", "yellow"),  # seti-nim
    ("tf tfvars hcl", "\ue69a", "purple"),  # seti-terraform
    ("graphql gql", "\ue662", "pink"),  # seti-graphql
    ("wasm wat", "\ue6a1", "purple"),  # seti-wasm
    ("tex bib sty", "\ue69b", "green"),  # seti-tex
    ("coffee", "\ue61b", "orange"),  # seti-coffee
    ("vim", "\ue62b", "green"),  # custom-vim
    ("gradle", "\ue660", "cyan"),  # seti-gradle
    ("yaml yml", "\ue6a8", "purple"),  # seti-yml
    ("toml", "\ue6b2", "orange"),  # custom-toml
    ("ini conf cfg properties", "\ue615", "gray"),  # seti-config
    ("xml xsd plist", "\ue619", "orange"),  # seti-xml
    ("env", "\ue690", "yellow"),  # seti-settings
    ("lock", "\ue672", "gray"),  # seti-lock
    ("txt text", "\ue64e", "gray"),  # seti-text
    ("log", "\uf0f6", "gray"),  # fa-file_text_o
    ("pdf", "\ue67d", "red"),  # seti-pdf
    ("csv tsv", "\ue64a", "green"),  # seti-csv
    ("xls xlsx ods", "\ue6a6", "green"),  # seti-xls
    ("png jpg jpeg gif bmp webp ico tif tiff avif heic", "\ue60d", "purple"),  # seti-image
    ("svg", "\ue698", "yellow"),  # seti-svg
    ("mp3 wav flac ogg m4a aac", "\ue638", "cyan"),  # seti-audio
    ("mp4 mov mkv avi webm", "\ue69f", "pink"),  # seti-video
    ("zip tar gz tgz xz bz2 7z rar zst", "\ue6aa", "orange"),  # seti-zip
    ("ttf otf woff woff2", "\ue659", "red"),  # seti-font
    ("o a so dylib dll exe bin class", "\uf471", "gray"),  # oct-file_binary
    ("diff patch", "\ue702", "orange"),  # dev-git
    ("dockerfile", "\ue650", "blue"),  # seti-docker
    ("makefile mk", "\ue673", "orange"),  # seti-makefile
    ("ipynb", "\uf02d", "orange"),  # fa-book
    ("code-workspace", WORKSPACE, "blue"),  # dev-visualstudio
    ("gitignore gitattributes gitmodules gitkeep", "\ue65d", "orange"),  # seti-git
])

# The whole name, in lower case.
NAMES = _expand([
    ("dockerfile", "\ue650", "blue"),  # seti-docker
    ("docker-compose.yml docker-compose.yaml compose.yml compose.yaml .dockerignore", "\ue650", "blue"),  # seti-docker
    ("makefile gnumakefile justfile", "\ue673", "orange"),  # seti-makefile
    ("package.json", "\ue616", "red"),  # seti-npm
    ("package-lock.json yarn.lock pnpm-lock.yaml bun.lock bun.lockb", "\ue672", "gray"),  # seti-lock
    ("tsconfig.json jsconfig.json", "\ue69d", "blue"),  # seti-tsconfig
    ("cargo.toml cargo.lock", "\ue68b", "orange"),  # seti-rust
    ("go.mod go.sum", "\ue627", "cyan"),  # seti-go
    ("gemfile gemfile.lock rakefile", "\ue605", "red"),  # seti-ruby
    ("pyproject.toml requirements.txt setup.py setup.cfg pipfile", "\ue606", "yellow"),  # seti-python
    ("readme readme.md readme.rst readme.txt", "\uf02d", "cyan"),  # fa-book
    ("license license.md license.txt licence copying notice", "\ue60a", "yellow"),  # seti-license
    ("changelog changelog.md", "\uf0f6", "cyan"),  # fa-file_text_o
    (".gitignore .gitattributes .gitmodules .gitkeep .mailmap", "\ue65d", "orange"),  # seti-git
    (".editorconfig", "\ue652", "gray"),  # seti-editorconfig
    (".env .envrc .env.example .env.local", "\ue690", "yellow"),  # seti-settings
    (".eslintrc .eslintrc.json .eslintrc.js .eslintignore eslint.config.js eslint.config.mjs", "\ue655", "purple"),  # seti-eslint
    (".prettierrc .prettierignore prettier.config.js", "\uf121", "cyan"),  # fa-code
    (".babelrc babel.config.js", "\ue639", "yellow"),  # seti-babel
    ("webpack.config.js", "\ue6a3", "blue"),  # seti-webpack
    (".bashrc .bash_profile .bash_logout .profile .zshrc .zshenv .zprofile .zlogin", "\ue691", "green"),  # seti-shell
    (".vimrc .gvimrc", "\ue62b", "green"),  # custom-vim
    ("init.vim", "\ue62b", "green"),  # custom-vim
    ("init.lua", "\ue620", "blue"),  # seti-lua
    ("procfile", "\ue607", "purple"),  # seti-heroku
    ("jenkinsfile", "\ue66e", "red"),  # seti-jenkins
    ("bazel build workspace", "\ue63a", "green"),  # seti-bazel
    ("herdspace.toml", LIST, "purple"),  # cod-layers: a list of projects
    ("agents.md claude.md gemini.md", "\ue609", "pink"),  # seti-markdown
    ("todo todo.md", "\ue69c", "yellow"),  # seti-todo
    ("favicon.ico", "\ue623", "yellow"),  # seti-favicon
])

# The name of a folder, in lower case.
FOLDERS = _expand([
    (".git", "\ue5fb", "orange"),  # custom-folder_git
    (".github", "\ue5fd", "gray"),  # custom-folder_github
    (".gitlab", "\ue65c", "orange"),  # seti-gitlab
    (".vscode", "\ue70c", "blue"),  # dev-visualstudio
    ("node_modules", "\ue5fa", "green"),  # custom-folder_npm
    ("src source", "\uf121", "cyan"),  # fa-code
    ("lib", "\uf02d", "cyan"),  # fa-book
    ("tests test spec specs __tests__", "\uf0c3", "green"),  # fa-flask
    ("docs doc documentation", "\uf02d", "yellow"),  # fa-book
    ("bin scripts tools", "\uf489", "green"),  # oct-terminal
    ("config .config configs", "\ue5fc", "gray"),  # custom-folder_config
    ("build dist target out", "\uf1b3", "orange"),  # fa-cubes
    ("assets images img media", "\ue60d", "purple"),  # seti-image
    (".venv venv .env", "\ue606", "yellow"),  # seti-python
    ("vendor third_party", "\uf487", "gray"),  # oct-package
])

_cache = {}
CACHE_MAX = 8192


def file_icon(name):
    """(glyph, family) of the file NAME: its name first, then each ending
    after a dot, longest first, so that "a.test.ts" tries "test.ts" and "ts"."""
    found = _cache.get(name)
    if found is not None:
        return found
    low = name.lower()
    found = NAMES.get(low)
    if found is None and low.startswith(".env"):
        found = NAMES[".env"]
    if found is None:
        dot = low.find(".", 1)  # A leading dot is part of the name, not an extension.
        while found is None and dot > 0:
            found = EXTENSIONS.get(low[dot + 1:])
            dot = low.find(".", dot + 1)
    if found is None:
        found = (FILE_PLAIN, FILE_FAMILY)
    if len(_cache) >= CACHE_MAX:
        _cache.clear()
    _cache[name] = found
    return found


def folder_icon(name, opened=False):
    """(glyph, family) of the folder NAME. A special folder has one glyph for
    both states."""
    found = FOLDERS.get(name.lower())
    if found is not None:
        return found
    return (FOLDER_OPEN if opened else FOLDER, FOLDER_FAMILY)


def icon(name, is_dir, opened=False):
    return folder_icon(name, opened) if is_dir else file_icon(name)


# The icon of a Herdr workspace, by how hopen opened it: a project of a
# herdspace.toml list, a project of a VS Code workspace file, or one folder.
WORKSPACES = {"list": (LIST, "purple"), "workspace": (WORKSPACE, "blue"), "folder": (FOLDER, FOLDER_FAMILY)}


def workspace_kind(path):
    """How a workspace opened, from the list file PATH: "list" for a
    herdspace.toml, "workspace" for a VS Code workspace file, and "folder" for
    no list file (hopen <folder>)."""
    name = os.path.basename(path or "")
    if name == "herdspace.toml":
        return "list"
    return "workspace" if name.endswith(".code-workspace") else "folder"


def workspace_icon(kind):
    """(glyph, family) of a workspace of KIND: list, workspace, or folder."""
    return WORKSPACES.get(kind, WORKSPACES["folder"])


def is_icon(text):
    """True when TEXT is one icon: a symbol (an emoji) or a private-use glyph
    (a Nerd Font), up to four characters with the variation
    selectors. A letter or a digit is no icon. A joiner is not allowed, because
    a list line cannot carry a format character."""
    import unicodedata
    if not 1 <= len(text) <= 4 or unicodedata.category(text[0]) not in ("Co", "So"):
        return False
    return all(unicodedata.category(c) in ("Co", "So", "Mn", "Sk") for c in text)


def own_icon(value):
    """The icon that a project sets in its list. Returns the glyph, "" for
    "none" (no icon), or None when VALUE is not an icon (see is_icon)."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    if value.lower() == "none":
        return ""
    return value if is_icon(value) else None


def strip_label(label):
    """The name of a workspace with no icon in front. hopen puts an icon and a
    space before the name, and every lookup by name compares the name only.
    Only an icon (see is_icon) counts, so that a name such as "a b" or "1 x"
    stays as it is."""
    head, space, rest = label.partition(" ")
    return rest if space and rest and is_icon(head) else label


def label_with_icon(home, kind, name, own=None):
    """The name of a workspace, with its icon and a space in front when the
    icons show. OWN is the icon that the project sets: None for the icon of
    KIND, "" for no icon."""
    if not enabled(home):
        return name
    glyph = workspace_icon(kind)[0] if own is None else own
    return f"{glyph} {name}" if glyph else name


def config_file(home):
    """The file that holds the setting."""
    from . import mode
    return mode.config_file(home, FILE)


def saved(home):
    """The saved choice: on, off, or auto."""
    try:
        with open(config_file(home), encoding="utf-8", errors="replace") as handle:
            value = handle.read().strip().lower()
    except OSError:
        return "auto"
    return value if value in CHOICES else "auto"


def setting(home, env=None):
    """The choice that counts: HOPEN_ICONS, or the saved choice."""
    env = os.environ if env is None else env
    value = env.get("HOPEN_ICONS", "").strip().lower()
    return value if value in CHOICES else saved(home)


def terminal_draws(env):
    """True in a terminal that draws the glyphs: Ghostty, or a Herdr pane."""
    return bool(env.get("HERDR_ENV") == "1" or env.get("GHOSTTY_RESOURCES_DIR")
                or env.get("TERM", "") == "xterm-ghostty" or env.get("TERM_PROGRAM") == "ghostty")


def enabled(home, env=None):
    """True when the icons show: on, or auto in a terminal that draws them."""
    env = os.environ if env is None else env
    value = setting(home, env)
    return value == "on" or (value == "auto" and terminal_draws(env))


def save(home, value):
    """Save the choice VALUE (on, off, or auto)."""
    path = config_file(home)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(value + "\n")


def codes(look):
    """{family: color code} of the mode LOOK, for the rows."""
    from . import mode, ui
    return {family: ui.sgr(color) for family, color in mode.icon_colors(look).items()}


def show(home, value=""):
    """hopen --icons [on|off|auto]: show the setting, or save a new one.
    Returns the text to print and the exit code."""
    if value:
        value = value.lower()
        if value not in CHOICES:
            return "Usage: hopen --icons [on|off|auto]", 2
        save(home, value)
    now = setting(home)
    state = "on" if enabled(home) else "off"
    text = f"  Icons: {now} (they show now: {state})."
    if os.environ.get("HOPEN_ICONS", "").strip().lower() in CHOICES:
        text += "\n  HOPEN_ICONS is set in the environment, and it wins over the saved choice."
    return text, 0
