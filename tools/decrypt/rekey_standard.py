"""Re-picks the XOR variant of the strings in standard_strings.tsv with the
case-sensitive model plus identifier/URL preferences (same idea as
rekey_strings.py), and writes standard_strings_rekeyed.tsv."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lm_decrypt as L
from decrypt_tables import BASE

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "standard_strings.tsv")
OUT = os.path.join(HERE, "standard_strings_rekeyed.tsv")
IDENT = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_")
SOFT = set(" .-/:[]{}()$=?,&%+#@\"'<>|")


def heur(t):
    n = max(len(t), 1)
    return (sum(c in IDENT for c in t) + 0.5 * sum(c in SOFT for c in t)) / n - 0.5 * sum(c.isupper() for c in t) / n


def main():
    corpus = open(L.CORPUS_FILE, encoding="ascii", errors="replace").read()
    extra = ""
    p_all = os.path.join(BASE, "decrypted_strings_all.tsv")
    if os.path.exists(p_all):
        for line in open(p_all, encoding="utf-8").read().split("\n")[1:]:
            c = line.split("\t")
            if len(c) >= 9 and c[7] == "text":
                extra += c[8] + "\n"
    case = L.Model(L.encode_case(corpus + "\n" + extra * 3), size=L.CASE_SIZE)

    def cs(t):
        if len(t) < 4:
            return -3.0
        sc = case.scores(L.encode_case(t))
        return float(sc.sum()) / (len(t) - 1)

    rows = []
    for line in open(SRC, encoding="utf-8").read().split("\n")[1:]:
        p = line.split("\t", 5)
        if len(p) < 6:
            continue
        cls, off, ln, key, score, text = p
        best = None
        for d in range(256):
            v = "".join(chr(ord(c) ^ d) for c in text)
            if not all(0x20 <= ord(c) <= 0x7E for c in v):
                continue
            s = cs(v) + 1.5 * heur(v)
            if best is None or s > best[0]:
                best = (s, d, v)
        if best is None:
            continue
        rows.append((cls, off, ln, str(int(key) ^ best[1]), "%.2f" % best[0], best[2]))
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("class\toffset\tlength\tkey\tscore\ttext\n")
        for r in rows:
            fh.write("\t".join(r) + "\n")
    print("rows", len(rows))
    paths = [r for r in rows if r[5].startswith("/") or "/v1/" in r[5] or "/api/" in r[5]]
    print("path-like:", len(paths))
    for r in paths[:60]:
        print("  %-58s %r" % (r[0][-58:], r[5][:80]))
    print("=== samples")
    for r in rows[:40]:
        print("  %-58s %r" % (r[0][-58:], r[5][:80]))


if __name__ == "__main__":
    main()
