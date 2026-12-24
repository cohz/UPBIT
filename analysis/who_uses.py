"""Lists the classes that use a given simple class name and shows the lines of interest.

Usage: python who_uses.py <SimpleName> [regex]
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
BASE = r"C:\Users\user\Desktop\Upbit\decompile\sources"
name = sys.argv[1]
pat = re.compile(sys.argv[2]) if len(sys.argv) > 2 else None
word = re.compile(r"\b%s\b" % re.escape(name))
for root, _, files in os.walk(BASE):
    for fn in files:
        if not fn.endswith(".java") or fn[:-5] == name:
            continue
        path = os.path.join(root, fn)
        try:
            lines = open(path, encoding="utf-8", errors="replace").read().split("\n")
        except OSError:
            continue
        if not any(word.search(l) for l in lines):
            continue
        rel = os.path.relpath(path, BASE)[:-5].replace(os.sep, ".")
        if pat is None:
            print(rel)
            continue
        hits = [(i + 1, l.strip()[:170]) for i, l in enumerate(lines) if pat.search(l)]
        if hits:
            print("== %s (%d lines)" % (rel, len(lines)))
            for i, l in hits[:25]:
                print("   %5d %s" % (i, l))
