"""Shows source lines or regex hits of one decompiled file (the shell grep wrappers mishandle '$').

Usage: python src_show.py <path under sources, with / or .> [<start> <end>] [<regex>]
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
BASE = r"C:\Users\user\Desktop\Upbit\decompile\sources"
target = sys.argv[1].replace(".", os.sep) if "/" not in sys.argv[1] and "\\" not in sys.argv[1] else sys.argv[1].replace("/", os.sep)
path = os.path.join(BASE, target)
if not os.path.exists(path):
    path = os.path.join(BASE, target + ".java")
lines = open(path, encoding="utf-8", errors="replace").read().split("\n")
if len(sys.argv) >= 4:
    a, b = int(sys.argv[2]), int(sys.argv[3])
    for i in range(a - 1, min(b, len(lines))):
        print("%5d %s" % (i + 1, lines[i][:220]))
else:
    pat = re.compile(sys.argv[2] if len(sys.argv) > 2 else ".")
    for i, l in enumerate(lines):
        if pat.search(l):
            print("%5d %s" % (i + 1, l.strip()[:220]))
