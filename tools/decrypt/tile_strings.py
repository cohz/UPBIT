"""Removes overlapping strings: the decrypted strings of a table tile it, so
when two candidates overlap the better scoring one is kept. Writes
decrypted_strings_clean.tsv next to the decompile folder."""
import os
from collections import defaultdict
from decrypt_tables import BASE

TSV = os.path.join(BASE, "decrypted_strings.tsv")
OUT = os.path.join(BASE, "decrypted_strings_clean.tsv")
BASELINE = -7.0


def main():
    rows = []
    with open(TSV, encoding="utf-8") as fh:
        header = fh.readline().rstrip("\n").split("\t")
        for line in fh:
            p = line.rstrip("\n").split("\t", len(header) - 1)
            if len(p) < len(header):
                continue
            rows.append(p)
    by_table = defaultdict(list)
    for p in rows:
        by_table[(p[0], p[1])].append(p)
    kept = []
    stats = []
    for key, items in by_table.items():
        # numeric lists first: they are long and judged by their digits
        order = sorted(items, key=lambda p: (p[7] != "numeric", -int(p[3])))
        table_kept = []
        for p in order:
            off, length = int(p[2]), int(p[3])
            conflict = False
            for q in table_kept:
                start, end = int(q[2]), int(q[2]) + int(q[3])
                if start < off + length and off < end:
                    # A run sometimes picks up one chance character at its end,
                    # which is really the first character of the next string.
                    if q[7] == p[7] and start < off and end - off <= 4 and off - start >= 4:
                        q[3] = str(off - start)
                        q[8] = q[8][:off - start]
                        continue
                    conflict = True
                    break
            if not conflict:
                table_kept.append(p)
        kept.extend(table_kept)
        taken = [(int(q[2]), int(q[2]) + int(q[3])) for q in table_kept]
        covered = sum(e - s for s, e in taken)
        stats.append((key, covered))
    with open(OUT, "w", encoding="utf-8", newline="\n") as fl:
        fl.write("\t".join(header) + "\n")
        for p in sorted(kept, key=lambda p: (p[0], int(p[1]), int(p[2]))):
            fl.write("\t".join(p) + "\n")
    sizes = {}
    for line in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "decryption_coverage.txt"), encoding="utf-8"):
        parts = line.split()
        sizes[parts[-1]] = int(parts[3])
    total = sum(sizes[k[0] + "#" + k[1]] for k, _ in stats)
    cov = sum(c for _, c in stats)
    print("rows kept %d of %d; chars covered %d of %d (%.1f%%)" % (len(kept), len(rows), cov, total, 100.0 * cov / total))
    low = sorted(((100.0 * c / sizes[k[0] + "#" + k[1]], k) for k, c in stats))
    for pct, k in low[:20]:
        print("  %5.1f%%  %d of %d  %s#%s" % (pct, dict(stats)[k], sizes[k[0] + "#" + k[1]], k[0], k[1]))


if __name__ == "__main__":
    main()
