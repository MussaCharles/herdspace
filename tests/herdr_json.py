#!/usr/bin/env python3
"""Read one field from the JSON that herdr prints, for tests/verify-server.sh.

Usage: herdr pane layout --pane X | python3 -I tests/herdr_json.py PATH [OPTIONS]

PATH names the field, with dots: result.layout.focused_pane_id
  []          takes each item of a list: result.workspaces[].label
  [KEY=VALUE] keeps the items whose KEY equals VALUE: result.tabs[label=edit].tab_id
  [KEY!=VALUE] keeps the items whose KEY differs from VALUE
  [KEY$=END]  keeps the items whose KEY ends with END
A filter can follow another filter. A missing or empty field of an item is an
empty text.

OPTIONS apply when PATH ends in a list:
  --join SEP   join the values with SEP (default: a comma)
  --lines      print one value on each line
  --first      print the first value, or an empty line when there is none
  --last       print the last value, or an empty line when there is none
  --count      print how many values there are
  --sort       sort the values before they print
  --default T  use T for an empty value

One change in the JSON of herdr needs one fix here, not one in each check.
"""
import json
import re
import sys

TOKEN = re.compile(r"\.?([A-Za-z_][A-Za-z0-9_]*)|\[([^\]]*)\]")


def tokens(path):
    """Split a path into ("key", name) and ("filter", text) steps."""
    steps, at = [], 0
    while at < len(path):
        match = TOKEN.match(path, at)
        if not match:
            sys.exit(f"herdr_json: cannot read the path at: {path[at:]}")
        steps.append(("key", match.group(1)) if match.group(1) else ("filter", match.group(2)))
        at = match.end()
    return steps


def keep(item, text):
    """Say whether an item passes a filter such as label=edit."""
    for op in ("!=", "$=", "="):
        if op in text:
            key, value = text.split(op, 1)
            have = str(item.get(key) or "") if isinstance(item, dict) else ""
            return {"!=": have != value, "$=": have.endswith(value), "=": have == value}[op]
    return True


def walk(data, path):
    """Follow the path. Return the value, and whether it is a list of values."""
    current, many = data, False
    for kind, text in tokens(path):
        if kind == "key":
            if many:
                current = [item.get(text) if isinstance(item, dict) else None for item in current]
            else:
                current = current[text]
        else:
            many = True
            if text:
                current = [item for item in current if keep(item, text)]
    return current, many


def main(argv):
    if not argv or argv[0].startswith("--"):
        sys.exit("Usage: herdr_json.py PATH [--join SEP] [--lines] [--first] [--last] [--count] [--sort] [--default TEXT]")
    path, options = argv[0], argv[1:]
    sep, default, flags, at = ",", "", set(), 0
    while at < len(options):
        if options[at] in ("--join", "--default"):
            if options[at] == "--join":
                sep = options[at + 1]
            else:
                default = options[at + 1]
            at += 2
        else:
            flags.add(options[at])
            at += 1
    current, many = walk(json.load(sys.stdin), path)
    if not many:
        print(current)
        return 0
    values = [str(value) if value not in (None, "") else default for value in current]
    if "--sort" in flags:
        values.sort()
    if "--count" in flags:
        print(len(values))
    elif "--first" in flags:
        print(values[0] if values else "")
    elif "--last" in flags:
        print(values[-1] if values else "")
    elif "--lines" in flags:
        for value in values:
            print(value)
    else:
        print(sep.join(values))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
