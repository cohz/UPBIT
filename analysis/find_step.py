"""Searches an encrypted table for text under the model
plain[k] = table[off + k] ^ K ^ ((k * g) mod 2^16) with unknown step g and
start K, at every offset. The first two characters fix g and K, the rest of
the string confirms them."""
import os, sys
import numpy as np
from decrypt_tables import BASE, tables_of

P = np.arange(0x20, 0x7F, dtype=np.int64)
PRINT = np.zeros(65536, dtype=bool)
PRINT[0x20:0x7F] = True


def search(table, want=12, keep=5):
    n = len(table)
    T = np.array(table, dtype=np.int64)
    hits = []
    for off in range(n - 2):
        d1 = T[off] ^ T[off + 1]
        for p in P:
            # k = 1: q = d1 ^ p ^ g must be printable, which fixes g for each q
            g = (d1 ^ p) ^ P
            k0 = T[off] ^ p            # constant K of the run
            valid = np.ones(len(P), dtype=bool)
            length = np.full(len(P), 1, dtype=np.int64)
            for k in range(1, want):
                if off + k >= n:
                    break
                step = (k * g) & 0xFFFF
                ok = PRINT[(T[off + k] ^ k0 ^ step) & 0xFFFF] & valid
                if not ok.any():
                    break
                length[ok] = k + 1
                valid = ok
            for idx in np.nonzero(length >= keep)[0]:
                gg, kk = int(g[idx]), int(k0)
                text = "".join(chr(table[off + j] ^ kk ^ ((j * gg) & 0xFFFF)) for j in range(int(length[idx])))
                hits.append((off, int(length[idx]), gg, text))
    return hits


if __name__ == "__main__":
    rel = sys.argv[1]
    tabs = tables_of(os.path.join(BASE, "sources", rel))
    print(rel, "tables", len(tabs), [len(t) for t in tabs])
    for i, t in enumerate(tabs[:1]):
        hits = search(t)
        hits.sort(key=lambda h: -h[1])
        print("table", i, "runs of >= 5 chars:", len(hits))
        for off, length, g, text in hits[:25]:
            print("  off %d len %d g=%#x %r" % (off, length, g, text))
