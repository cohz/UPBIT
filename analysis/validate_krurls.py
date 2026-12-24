"""Checks the offline cipher against the URL table dumped from the running app."""
import os, time
from decrypt_tables import tables_of, decrypt_table
path = os.path.join(r"C:\Users\user\Desktop\Upbit\decompile\sources",
                    r"com\dunamu\exchange\common\korea\network\urls\KrUrls.java")
t0 = time.time()
table = tables_of(path)[0]
print("table chars:", len(table), "first:", hex(table[0]))
runs = decrypt_table(table)
print("runs:", len(runs), "covered chars: %d of %d (%.1f%%)" % (sum(r[1] for r in runs), len(table), 100*sum(r[1] for r in runs)/len(table)), "%.1fs" % (time.time()-t0))
texts = {}
for off, length, key, plain in runs:
    texts[plain] = (off, length, key)
dumped = set()
for line in open(r"C:\Users\user\Desktop\Upbit\decompile\decrypted_urls.tsv", encoding="utf-8"):
    parts = line.rstrip("\n").split("\t")
    if len(parts) >= 3 and parts[2] != "url":
        dumped.add(parts[2])
print("dumped URLs:", len(dumped), " found offline:", len(dumped & set(texts)), " missing:", len(dumped - set(texts)))
for miss in sorted(dumped - set(texts))[:10]:
    print("  missing:", miss)
for off, length, key, plain in runs[:8]:
    print(off, length, key, plain[:70])
gaps = []
pos = 0
for off, length, key, plain in runs:
    if off != pos:
        gaps.append((pos, off))
    pos = off + length
print("gaps:", len(gaps), gaps[:10], "tail:", pos, "of", len(table))
short = sorted(runs, key=lambda r: r[1])[:12]
print("shortest runs:", [(r[0], r[1], r[3]) for r in short])
