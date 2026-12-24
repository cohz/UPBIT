"""Searches the decompiled sources for a regex (the shell grep wrappers choke on this tree).

Usage: python src_grep.py <regex> [max lines per file] [path prefix]
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
BASE = r"C:\Users\user\Desktop\Upbit\decompile\sources"
pat = re.compile(sys.argv[1])
per_file = int(sys.argv[2]) if len(sys.argv) > 2 else 8
prefix = sys.argv[3] if len(sys.argv) > 3 else ""
total = 0
for root, _, files in os.walk(BASE):
    rel_root = os.path.relpath(root, BASE)
    if prefix and not (rel_root + os.sep).startswith(prefix):
        continue
    for fn in sorted(files):
        if not fn.endswith(".java"):
            continue
        path = os.path.join(root, fn)
        try:
            lines = open(path, encoding="utf-8", errors="replace").read().split("\n")
        except OSError:
            continue
        hits = [(i + 1, l.strip()[:180]) for i, l in enumerate(lines) if pat.search(l)]
        if hits:
            print("== %s" % os.path.join(rel_root, fn)[:-5].replace(os.sep, "."))
            for i, l in hits[:per_file]:
                print("   %5d %s" % (i, l))
            total += len(hits)
print("files matched, lines: %d" % total)
