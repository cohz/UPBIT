"""Finds the keystream step of tables whose class has no seed constant, by
trying every one of the 65536 steps. The step is the one under which the
table decodes into the longest text runs; the strings are then ranked with the
language model and appended to decrypted_strings.tsv.

Usage: python brute_step.py   (run after lm_decrypt.py)
"""
import json
import os
import re
import time

import numpy as np

import lm_decrypt as L
from decrypt_tables import BASE, MASK, MASK_A, LIST

HERE = os.path.dirname(os.path.abspath(__file__))
P = np.arange(0x20, 0x7F, dtype=np.int64)
PP = np.array([(p, q) for p in P for q in P], dtype=np.int64)
PRINT = np.zeros(65536, dtype=bool)
PRINT[0x20:0x7F] = True


def best_steps(table, want=12, keep=3):
    """Returns the steps with the longest runs, best first."""
    T = np.array(table, dtype=np.int64)
    n = len(table)
    lengths = {}
    for off in range(n - 2):
        p, q = PP[:, 0], PP[:, 1]
        g = (T[off] ^ T[off + 1] ^ p ^ q) & MASK
        key = T[off] ^ MASK_A ^ p
        valid = np.ones(len(p), dtype=bool)
        length = np.full(len(p), 2, dtype=np.int64)
        for k in range(2, want):
            if off + k >= n:
                break
            ok = PRINT[(T[off + k] ^ key ^ ((k * g) & MASK)) & MASK] & valid
            if not ok.any():
                break
            length[ok] = k + 1
            valid = ok
        for idx in np.nonzero(length >= 8)[0]:
            gi = int(g[idx])
            if lengths.get(gi, 0) < int(length[idx]):
                lengths[gi] = int(length[idx])
    return sorted(lengths.items(), key=lambda kv: -kv[1])[:keep]


def main():
    started = time.time()
    covered = {}
    with open(os.path.join(HERE, "decryption_coverage.txt"), encoding="utf-8") as fl:
        for line in fl:
            parts = line.split()
            # "%6.1f%%  %6d of %6d  step %#06x  name"
            covered[parts[-1]] = (float(parts[0].rstrip("%")), int(parts[1]), int(parts[3]))
    corpus = open(L.CORPUS_FILE, encoding="ascii", errors="replace").read()
    model = L.Model(L.encode(corpus))
    del corpus
    rows = []
    for line in open(LIST, encoding="utf-8"):
        line = line.strip()
        if "sources" not in line:
            continue
        rel = line.split("sources", 1)[1].lstrip("\\/").replace("\\", os.sep).replace("/", os.sep)
        path = os.path.join(BASE, "sources", rel)
        text = open(path, encoding="utf-8", errors="replace").read()
        tables = L.merged_tables(text)
        for index, table in enumerate(tables):
            tag = "%s#%d" % (rel, index)
            if tag not in covered or covered[tag][0] >= 50.0:
                continue
            candidates = best_steps(table)
            print("%s (%d chars): candidate steps %s" % (tag, len(table), [(hex(g), l) for g, l in candidates]))
            best = None
            for g, _ in candidates:
                results = L.rank(model, L.decrypt_runs(table, 4, g))
                good = [r for r in results if r[6] == "text" and r[4] >= -6.0]
                total = sum(r[1] for r in good)
                if best is None or total > best[0]:
                    best = (total, g, results)
            if best is None:
                continue
            total, g, results = best
            print("   step %#06x covers %d chars (%.0f%%), %.1f s" % (g, total, 100.0 * total / len(table), time.time() - started))
            for off, length, key, plain, score, margin, kind in results:
                if kind == "text" and score < -7.0:
                    continue
                rows.append((rel, index, off, length, key, score, margin, kind, plain, g))
    out = os.path.join(BASE, "decrypted_strings_bruteforce.tsv")
    with open(out, "w", encoding="utf-8", newline="\n") as fl:
        fl.write("class\ttable\toffset\tlength\tkey\tscore\tmargin\tkind\tstep\ttext\n")
        for rel, index, off, length, key, score, margin, kind, plain, g in sorted(rows, key=lambda r: (r[0], r[1], r[2])):
            text = plain.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")
            fl.write("%s\t%d\t%d\t%d\t%d\t%.2f\t%.2f\t%s\t%d\t%s\n" % (rel, index, off, length, key, score, margin, kind, g, text))
    print("rows: %d, %.1f s -> %s" % (len(rows), time.time() - started, out))


if __name__ == "__main__":
    main()
