#!/usr/bin/env bash
# bootstrap/platforms/server-macos.sh. Run it with ./bootstrap.sh server, which picks it on macOS.
#
# Sets up Herdr and its tools on a macOS server. Run it as the account that will
# use Herdr. It does only the parts that are not done.
#
# Usage: ./bootstrap.sh server [options] [--keep-neovim] [--skip-login-service]
#
# With no option, the script asks about each file that you changed.
#   --check          Report what is done, missing, or different. Change nothing.
#   --keep-existing  Add what is missing, and change no existing file.
#   --replace-all    Use the repository version of every file, with backups.
#   -y, --yes        Answer every question with no prompt: install the
#                    missing prerequisites, replace each changed file after a
#                    backup, and keep the other defaults.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
export REPO_ROOT
KEEP_NEOVIM=0
export KEEP_NEOVIM
SKIP_LOGIN_SERVICE=0
FORMULAS="herdr lazygit git-delta eza zoxide fzf bat fd ripgrep node"

# shellcheck source=bootstrap/lib/common.sh
source "${REPO_ROOT}/bootstrap/lib/common.sh"
# shellcheck source=bootstrap/lib/prereqs.sh
source "${REPO_ROOT}/bootstrap/lib/prereqs.sh"
# shellcheck source=bootstrap/lib/shell.sh
source "${REPO_ROOT}/bootstrap/lib/shell.sh"
# shellcheck source=bootstrap/lib/server.sh
source "${REPO_ROOT}/bootstrap/lib/server.sh"
# shellcheck source=bootstrap/lib/service-macos.sh
source "${REPO_ROOT}/bootstrap/lib/service-macos.sh"
# shellcheck source=tools/versions.env
source "${REPO_ROOT}/tools/versions.env"

for arg in "$@"; do
  apply_mode_flag "$arg" && continue
  case "$arg" in
    --keep-neovim) KEEP_NEOVIM=1 ;;
    # The Neovim language tools are gone. A saved setup of an older release can still pass this option.
    --skip-nvim-tools) ;;
    --skip-login-service) SKIP_LOGIN_SERVICE=1 ;;
    -h | --help) print_usage "$0"; exit 0 ;;
    *) die "Unknown option: ${arg}" ;;
  esac
done

[ "$(uname -s)" = "Darwin" ] || die "This script is for macOS."

export PATH="${HOME}/.local/bin:${PATH}"
load_homebrew

# shellcheck disable=SC2086 # The list must split into words.
formulas_ready() { brew_formulas_ready $FORMULAS; }
# shellcheck disable=SC2086
install_formulas() { brew_install $FORMULAS; }

prereq_add "Homebrew" necessary homebrew_ready install_homebrew yes "Install Homebrew from https://brew.sh, and run the setup again."
prereq_add "Homebrew can write to its folder" necessary brew_writable - no "Run the setup from the account that owns Homebrew, or give this account write access to $(brew --prefix 2>/dev/null || echo /opt/homebrew)."
prereq_add "Python 3.11 or later for hopen" necessary python_ready install_python no "Run: brew install python"
run_prereqs

step "Checking this machine"
run_part "Homebrew packages" formulas_ready install_formulas
setup_shell server
setup_zprofile server
setup_server_files "${HOME}/Library/Application Support/lazygit"
setup_server_common
run_part "Herdr LaunchAgent" macos_service_ready install_macos_service
finish_run "$([ "${HS_ROLE:-}" = both ] && echo none || echo server)"
