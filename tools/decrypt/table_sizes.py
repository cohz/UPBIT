"""Prints the size of the encrypted char table of every class listed in
encrypted_classes.txt (largest first)."""
import os
import re

base = r"C:\Users\user\Desktop\Upbit\decompile"
rows = []
for line in open("encrypted_classes.txt", encoding="utf-8"):
    line = line.strip()
    if "sources" not in line:
        continue
    rel = line.split("sources", 1)[1].lstrip("\/").replace("\\", os.sep).replace("/", os.sep)
    fp = os.path.join(base, "sources", rel)
    try:
        text = open(fp, encoding="utf-8", errors="replace").read()
    except OSError as e:
        rows.append((rel, -1, str(e)[:60]))
        continue
    m = re.search(r"new char\[(\d+)\]", text)
    rows.append((rel, int(m.group(1)) if m else -1, len(text)))
for rel, n, size in sorted(rows, key=lambda r: -r[1]):
    print(n, rel)
print("TOTAL chars:", sum(max(n, 0) for _, n, _ in rows))
