"""Measures how well the language model picks the true plaintext of each
string of KrUrls, using the URL table dumped from the running app as truth."""
import os, time, collections
import lm_decrypt as L
from decrypt_tables import tables_of

t0 = time.time()
corpus = open(L.CORPUS_FILE, encoding="ascii", errors="replace").read()
model = L.Model(L.encode(corpus))
del corpus
path = os.path.join(L.BASE, "sources", os.sep.join(["com", "dunamu", "exchange", "common", "korea", "network", "urls", "KrUrls.java"]))
table = tables_of(path)[0]
runs = L.decrypt_runs(table, 4)
dumped = set()
for line in open(os.path.join(L.BASE, "decrypted_urls.tsv"), encoding="utf-8"):
    parts = line.rstrip("\n").split("\t")
    if len(parts) >= 3 and parts[2] != "url":
        dumped.add(parts[2])
by_off = collections.defaultdict(list)
for off, length, key, plain in runs:
    by_off[off].append((length, key, plain))
chosen = {}
for off, v in by_off.items():
    longest = max(l for l, _, _ in v)
    final = [(l, k, p) for l, k, p in v if l >= longest]
    scored = sorted(((L.text_score(model, p), l, k, p) for l, k, p in final), reverse=True)
    chosen[off] = (scored[0], longest, len(final))
truth_offs = {off for off, v in by_off.items() if any(p in dumped for _, _, p in v)}
right = sum(1 for off in truth_offs if chosen[off][0][3] in dumped)
print("offsets %d, with a dumped URL %d, true text ranked first at %d" % (len(by_off), len(truth_offs), right))
for off in sorted(truth_offs):
    top = chosen[off][0]
    if top[3] not in dumped:
        v = sorted(by_off[off], key=lambda t: -t[0])
        print("  MISS off %d top(len %d) %.2f %r" % (off, top[1], top[0], top[3][:50]))
# spans in the table: does the chosen set tile the table?
ends = sorted((off, off + c[0][1]) for off, c in chosen.items() if c[0][0] > -7)
cover = sum(e - s for s, e in ends)
print("accepted (score > -7): %d strings covering %d of %d chars" % (len(ends), cover, len(table)))
prev_end, gaps = 0, []
for s, e in ends:
    if s != prev_end:
        gaps.append((prev_end, s))
    prev_end = e
print("gaps between accepted strings:", len(gaps), gaps[:12], "tail", prev_end)
