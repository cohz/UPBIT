"""Counts the framework calls used inside the classes with non-standard decryptors."""
import collections, os, re, sys
SRC = r"C:\Users\user\Desktop\Upbit\decompile\sources"
inv = [l.split("\t")[0] for l in open("newstyle_inventory.tsv", encoding="utf-8")][1:]
pat = re.compile(r"(?<![\w.$])([A-Z][A-Za-z0-9]{1,30})\.([a-z][A-Za-z0-9]{1,40})\(")
cnt = collections.Counter()
for rel in inv:
    p = os.path.join(SRC, rel if rel.endswith(".java") else rel + ".java")
    if not os.path.exists(p):
        continue
    text = open(p, encoding="utf-8", errors="replace").read()
    for m in pat.finditer(text):
        cnt[(m.group(1), m.group(2))] += 1
rows = sorted(cnt.items(), key=lambda kv: -kv[1])
with open("fw_calls.tsv", "w", encoding="utf-8", newline="\n") as fh:
    for (c, m), n in rows:
        fh.write("%s\t%s\t%d\n" % (c, m, n))
print(len(rows))
for (c, m), n in rows[:150]:
    print("%6d %s.%s" % (n, c, m))
