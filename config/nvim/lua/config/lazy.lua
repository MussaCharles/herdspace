-- Neovim as a viewer for code that agents write. It uses LazyVim.
local lazypath = vim.fn.stdpath("data") .. "/lazy/lazy.nvim"
-- A stopped download can leave the folder with no files in it. Look for a
-- file of lazy.nvim, not only for the folder, and download it again.
if not (vim.uv or vim.loop).fs_stat(lazypath .. "/lua/lazy/init.lua") then
  vim.fn.delete(lazypath, "rf")
  local out = vim.fn.system({ "git", "clone", "--filter=blob:none", "--branch=stable", "https://github.com/folke/lazy.nvim.git", lazypath })
  if vim.v.shell_error ~= 0 then
    -- With no screen (nvim --headless, as the setup runs it), no key can come:
    -- print the error and quit, so the setup does not wait forever.
    if #vim.api.nvim_list_uis() == 0 then
      io.stderr:write("Could not download lazy.nvim:\n" .. out .. "\n")
      os.exit(1)
    end
    vim.api.nvim_echo({
      { "Could not download lazy.nvim:\n", "ErrorMsg" },
      { out, "WarningMsg" },
      { "\nPress any key to quit." },
    }, true, {})
    vim.fn.getchar()
    os.exit(1)
  end
end
vim.opt.rtp:prepend(lazypath)

require("lazy").setup({
  spec = {
    { "LazyVim/LazyVim", import = "lazyvim.plugins" },
    { import = "lazyvim.plugins.extras.editor.neo-tree" },
    { import = "lazyvim.plugins.extras.lang.typescript" },
    { import = "lazyvim.plugins.extras.lang.python" },
    { import = "lazyvim.plugins.extras.lang.json" },
    { import = "lazyvim.plugins.extras.lang.toml" },
    { import = "lazyvim.plugins.extras.lang.markdown" },
    { import = "plugins" },
  },
  defaults = { lazy = false, version = false },
  install = { colorscheme = { "onedark", "habamax" } },
  -- No background contact with GitHub. Run :Lazy update to update the plugins.
  checker = { enabled = false },
  change_detection = { notify = false },
  -- Built-in plugins that this setup does not use, for a faster start.
  performance = {
    rtp = { disabled_plugins = { "gzip", "tarPlugin", "tohtml", "tutor", "zipPlugin" } },
  },
})
