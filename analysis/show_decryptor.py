"""Prints the essential lines of the string decryptor of a decompiled class:
which hidden members it resolves, how it loops and how it builds the string.

Usage: python show_decryptor.py <relative class path>"""
import os
import re
import sys

base = r"C:\Users\user\Desktop\Upbit\decompile\sources"
rel = sys.argv[1]
text = open(os.path.join(base, rel), encoding="utf-8", errors="replace").read()
start = text.find("static void ")
# first decryptor: the static void method whose parameters end with Object[]
m = None
for m in re.finditer(r"(?:private |public )?static void (\w+)\(([^)]*)\) \{", text):
    if "Object[]" in m.group(2):
        break
if m is None:
    sys.exit("no decryptor found")
depth, i = 0, m.end()
while i < len(text):
    c = text[i]
    if c == "{":
        depth += 1
    elif c == "}":
        depth -= 1
        if depth == 0:
            break
    i += 1
body = text[m.end():i]
print("== %s: %s(%s)" % (rel, m.group(1), m.group(2)))
for line in body.split("\n"):
    s = line.strip()
    if re.search(r"S9sc\(-?\d+\)|String str\w* = \"|clsArr\w*\[\d+\] = |Class\[\] clsArr|new Object\[|\.invoke\(|jArr\[|cArr\d*\[\w+\] = |char\[\] cArr|new String\(|arraycopy|long j\w+ = |^\w+ = \w+;$|while \(|for \(|\.length|getBytes|charAt|\^ [a-zA-Z]|S9sc = |SGlT|BQNA = ", s):
        print("   " + s[:150])
