"""Prints the call sites of the string decryptor of a class with the lines
that build their arguments.

Usage: python show_callsites.py <relative class path> [max]"""
import os
import re
import sys

base = r"C:\Users\user\Desktop\Upbit\decompile\sources"
rel = sys.argv[1]
limit = int(sys.argv[2]) if len(sys.argv) > 2 else 6
text = open(os.path.join(base, rel), encoding="utf-8", errors="replace").read()
cls = rel.split("\\")[-1][:-5]
m = None
for m in re.finditer(r"(?:private |public )?static void (\w+)\(([^)]*)\) \{", text):
    if "Object[]" in m.group(2):
        break
name = m.group(1)
print("== %s  decryptor %s(%s)" % (rel, name, m.group(2)))
lines = text.split("\n")
calls = [i for i, l in enumerate(lines) if re.search(r"\b" + re.escape(name) + r"\(", l) and "static void" not in l]
print("call sites:", len(calls))
for n in calls[:limit]:
    print("--- line %d" % (n + 1))
    for l in lines[max(0, n - 14):n + 1]:
        s = l.strip()
        if s and not s.startswith("//") and "catch" not in s and "throw" not in s:
            print("   " + s[:140])
