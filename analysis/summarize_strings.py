"""Turns decrypted_strings.tsv into a readable listing and prints a summary.

Usage: python summarize_strings.py
Writes decrypted_strings.txt (one string per line, grouped by class) next to
the decompile folder.
"""
import os
from collections import Counter, defaultdict

from decrypt_tables import BASE

TSV = os.path.join(BASE, "decrypted_strings.tsv")
OUT = os.path.join(BASE, "decrypted_strings.txt")


def main():
    rows = []
    with open(TSV, encoding="utf-8") as fh:
        header = fh.readline().rstrip("\n").split("\t")
        for line in fh:
            parts = line.rstrip("\n").split("\t", len(header) - 1)
            if len(parts) < len(header):
                continue
            rows.append(parts)
    print("rows:", len(rows))
    per_class = defaultdict(list)
    for p in rows:
        per_class[p[0]].append(p)
    print("classes with decrypted strings:", len(per_class))
    kinds = Counter(p[7] for p in rows)
    print("kinds:", dict(kinds))
    low = sum(1 for p in rows if p[7] == "text" and float(p[5]) < -5.0)
    print("low confidence text rows (score < -5):", low)
    text_rows = [p for p in rows if p[7] == "text"]
    starts = Counter()
    for p in text_rows:
        t = p[8]
        if t.startswith("http"):
            starts["url"] += 1
        elif t.startswith("/"):
            starts["path"] += 1
        elif t.startswith("{") or t.startswith("["):
            starts["json"] += 1
        else:
            starts["other"] += 1
    print("text kinds:", dict(starts))
    with open(OUT, "w", encoding="utf-8", newline="\n") as fl:
        fl.write("Decrypted strings of the encrypted classes (Upbit 1.39.0)\n")
        fl.write("score = language model log probability per character (higher is better), margin = gap to the next best key\n")
        fl.write("kind = text (words, URLs, JSON) or numeric (comma separated numbers)\n\n")
        for cls, items in sorted(per_class.items()):
            fl.write("=== %s (%d strings)\n" % (cls, len(items)))
            for p in sorted(items, key=lambda i: int(i[2])):
                fl.write("[%d len %d key %s score %s margin %s %s] %s\n" % (
                    int(p[2]), int(p[3]), p[4], p[5], p[6], p[7], p[8] if len(p[8]) < 400 else p[8][:400] + " ..."))
            fl.write("\n")
    print("written", OUT)


if __name__ == "__main__":
    main()
