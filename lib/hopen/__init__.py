"""hopen in Python: one module for each part, with only the standard library.

bin/hopen runs this package with "python3 -I -X pycache_prefix=CACHE
lib/hopen/__main__.py", and the bash modules of lib/hopen/ with
"python3 -I -B". -I keeps out the environment and the current folder. Both
write no __pycache__ folder next to the files: bin/hopen keeps the compiled
modules in ~/.cache/herdspace/pycache.
docs/code-layout.md explains the layout.
"""
