-- Markdown in the herdspace Neovim. The LazyVim Markdown extra renders a
-- Markdown file with render-markdown.nvim, but it turns off the heading icons
-- and the checkboxes. herdspace turns them on again, so that a heading shows
-- an icon in place of ###, and a task shows a box. <leader>um shows the raw
-- text, and the line with the cursor always shows the raw text.
--
-- snacks.image stays off. Images through Herdr made Neovim slow to open and to
-- scroll a Markdown file.
return {
  {
    "MeanderingProgrammer/render-markdown.nvim",
    opts = {
      heading = {
        sign = false,
        icons = { "󰲡 ", "󰲣 ", "󰲥 ", "󰲧 ", "󰲩 ", "󰲫 " },
      },
      checkbox = { enabled = true },
    },
  },
  {
    "folke/snacks.nvim",
    opts = {
      image = { enabled = false },
    },
  },
  -- markdownlint-cli2 comes from Mason. Until Mason installed it, the linter
  -- does not run, so that Neovim prints no ENOENT error for each file.
  {
    "mfussenegger/nvim-lint",
    optional = true,
    opts = {
      linters = {
        ["markdownlint-cli2"] = {
          condition = function()
            return vim.fn.executable("markdownlint-cli2") == 1
          end,
        },
      },
    },
  },
}
