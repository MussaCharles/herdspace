"""The two settings of the look of the code viewer, as the setting of the
theme (mode.py):

- the syntax style: "herdspace" (the colors of the theme, the default),
  "neovim" (the look of LazyVim with a color scheme of Neovim, neovim.py), or
  "lazygit" (the herdspace colors with the frame and the lists of lazygit);
- the background: "auto" (painted in the Neovim style, the background of the
  terminal in the herdspace style), "on" (always painted), or "off" (never).

HOPEN_SYNTAX_STYLE and HOPEN_BACKGROUND in the environment win. Else the
files syntax-style and background of the hopen configuration folder hold the
choice, which "hopen --syntax-style" and "hopen --background" write. This
module imports only os, so that the viewer can read the settings at start.
"""
import os

STYLES = ("herdspace", "neovim", "lazygit")
LABELS = {"herdspace": "the colors of the theme, the background of the terminal",
          "neovim": "the look of LazyVim: its token kinds, its color scheme, and its background",
          "lazygit": "the look of lazygit: rounded borders with titles, a green focus, a blue chosen row, and git codes"}
BACKGROUNDS = ("auto", "on", "off")
BACKGROUND_LABELS = {"auto": "painted in the neovim style, the background of the terminal in the herdspace style",
                     "on": "always painted with the background of the theme",
                     "off": "never painted: the background of the terminal"}
FILES = {"style": "syntax-style", "background": "background"}
ENVIRONMENT = {"style": "HOPEN_SYNTAX_STYLE", "background": "HOPEN_BACKGROUND"}
CHOICES = {"style": STYLES, "background": BACKGROUNDS}
DEFAULTS = {"style": "herdspace", "background": "auto"}


def config_file(home, name):
    """The file NAME of the hopen configuration folder (as mode.config_file)."""
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
    return os.path.join(base, "hopen", name)


def setting(home, which, env=None):
    """The choice that counts for WHICH (style or background): the variable
    of the environment, or the saved choice, or the default."""
    env = os.environ if env is None else env
    value = env.get(ENVIRONMENT[which], "").strip().lower()
    if value in CHOICES[which]:
        return value
    try:
        with open(config_file(home, FILES[which]), encoding="utf-8", errors="replace") as handle:
            value = handle.read().strip().lower()
    except OSError:
        return DEFAULTS[which]
    return value if value in CHOICES[which] else DEFAULTS[which]


def save(home, which, value):
    """Save the choice VALUE for WHICH."""
    path = config_file(home, FILES[which])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(value + "\n")


def painted(style, background):
    """True when the screens paint their background."""
    return background == "on" or (background == "auto" and style == "neovim")


def show(home, which, value=""):
    """hopen --syntax-style [NAME] and hopen --background [NAME]: show the
    setting, or save a new one. Returns the text to print and the exit code."""
    flag = "--syntax-style" if which == "style" else "--background"
    if value:
        value = value.lower()
        if value not in CHOICES[which]:
            return f"Usage: hopen {flag} [{'|'.join(CHOICES[which])}]", 2
        save(home, which, value)
    now = setting(home, which)
    labels = LABELS if which == "style" else BACKGROUND_LABELS
    title = "Syntax style of the viewer" if which == "style" else "Background of the viewer"
    text = f"  {title}: {now} ({labels[now]})."
    if os.environ.get(ENVIRONMENT[which], "").strip().lower() in CHOICES[which]:
        text += f"\n  {ENVIRONMENT[which]} is set in the environment, and it wins over the saved choice."
    if not value:
        text += "\n  The choices: " + " ".join(CHOICES[which]) + "."
    return text, 0
