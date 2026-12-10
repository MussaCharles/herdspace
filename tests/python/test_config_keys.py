"""The Herdr configuration of herdspace: no key has two actions. Herdr gives a
key of "keys.command" priority over its own default key (a test in a throwaway
Herdr 0.9.5 showed that prefix+e ran the tree, and not the scrollback editor),
so herdspace moves the scrollback to prefix+shift+e, and the docs say so."""
import os
import tomllib
import unittest

import helpers


class ConfigKeysTest(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(helpers.ROOT, "config", "herdr", "config.toml"), "rb") as f:
            self.config = tomllib.load(f)

    def test_no_key_has_two_actions(self):
        seen = {}
        keys = self.config["keys"]
        for name, value in keys.items():
            if name in ("prefix", "command"):
                continue
            for key in ([value] if isinstance(value, str) else value):
                seen.setdefault(key, []).append(name)
        for item in keys["command"]:
            for key in item["key"]:
                seen.setdefault(key, []).append(item["description"])
        for key, names in seen.items():
            self.assertEqual(len(names), 1, f"{key} has more than one action: {names}")

    def test_the_tree_has_e_and_the_scrollback_editor_has_shift_e(self):
        tree = [item for item in self.config["keys"]["command"] if item["description"] == "Show or hide the project tree"][0]
        self.assertIn("prefix+e", tree["key"])
        self.assertEqual(self.config["keys"]["edit_scrollback"], "prefix+shift+e")


if __name__ == "__main__":
    unittest.main()
