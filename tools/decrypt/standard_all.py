"""Decrypts every class that uses the standard string decryptor
(a(int, int, char, Object[])) and its own char[] table + long seed.

Earlier work only looked at classes whose table is loaded through
ByteBuffer.asCharBuffer(); most request classes keep the table as a
new char[]{...} literal instead. All of them use the same cipher:

    plain[k] = table[off + k] ^ 0x2D02 ^ key ^ ((k * g) mod 2^16)
    g = low16(seed ^ 0xDA61B83FC6B02D02)

Usage: python standard_all.py [min_score]
Writes standard_strings.tsv in the analysis folder.
"""
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lm_decrypt as L
from decrypt_tables import BASE, MASK, MASK_A, STEP, PAIRS, PRINT_SET, tables_of

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "standard_strings.tsv")
KONST = 0xDA61B83FC6B02D02
DEC_SIG = re.compile(r"static void \w+\(int \w+, int \w+, char \w+, Object\[\] \w+\)")
SEED = re.compile(r"=\s*(-?\d{10,20})L;")
CHAR_TABLE = re.compile(r"new char\[\]\s*\{")


def char_literal_items(text, start):
    """Parses the items of a new char[]{...} literal starting after the '{'."""
    items, i, n = [], start, len(text)
    while i < n:
        while i < n and text[i] in " \t\r\n,":
            i += 1
        if i >= n or text[i] == "}":
            break
        if text[i] != "'":
            return None
        i += 1
        val = None
        if text[i] == "\\":
            i += 1
            c = text[i]
            if c == "u":
                while text[i] == "u":
                    i += 1
                val = int(text[i:i + 4], 16)
                i += 4
            elif c in "01234567":
                j, v = i, 0
                while j < n and j < i + 3 and text[j] in "01234567" and v * 8 + int(text[j], 8) <= 255:
                    v = v * 8 + int(text[j], 8)
                    j += 1
                val = v
                i = j
            else:
                val = {"n": 10, "t": 9, "r": 13, "b": 8, "f": 12, "'": 39, '"': 34, "\\": 92}.get(c, ord(c))
                i += 1
        else:
            val = ord(text[i])
            i += 1
        if i >= n or text[i] != "'":
            return None
        i += 1
        items.append(val)
    return items


def tables_of_file(text):
    tables = []
    for m in CHAR_TABLE.finditer(text):
        items = char_literal_items(text, m.end())
        if items:
            tables.append(items)
    try:
        for t in tables_of(None, _text=text):
            tables.append(t)
    except Exception:
        pass
    return tables


def score_text(model, text):
    if len(text) < 4:
        return -3.0
    return L.text_score(model, text)


def pick_step(table, seeds):
    best = (STEP, -1)
    for seed in seeds:
        step = (seed ^ KONST) & MASK
        covered = 0
        for off, length, _, _ in L.decrypt_runs(table, 8, step):
            covered += length
        if covered > best[1]:
            best = (step, covered)
    return best


def tile(model, runs):
    """Picks non-overlapping strings, longest first, trimming one-char tails."""
    order = sorted(runs, key=lambda r: -r[1])
    kept = []
    for off, length, key, plain, score in order:
        conflict = False
        for q in kept:
            s, e = q[0], q[0] + q[1]
            if s < off + length and off < e:
                if s < off and e - off <= 4 and off - s >= 4:
                    q[1] = off - s
                    q[3] = q[3][:off - s]
                    continue
                conflict = True
                break
        if not conflict:
            kept.append([off, length, key, plain, score])
    return sorted(kept, key=lambda r: r[0])


def main():
    started = time.time()
    corpus = open(L.CORPUS_FILE, encoding="ascii", errors="replace").read()
    extra = L.app_text() if hasattr(L, "app_text") else ""
    model = L.Model(L.encode(corpus + "\n" + extra * 3))
    del corpus
    files = []
    for root, _, names in os.walk(os.path.join(BASE, "sources")):
        for n in names:
            if not n.endswith(".java"):
                continue
            p = os.path.join(root, n)
            try:
                t = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            if DEC_SIG.search(t):
                files.append((p.replace(os.path.join(BASE, "sources") + os.sep, ""), t))
    print("classes with the standard decryptor: %d, %.1f s" % (len(files), time.time() - started))

    rows = []
    weak = 0
    for rel, text in files:
        tables = tables_of_file(text)
        seeds = sorted({int(m) for m in SEED.findall(text)})
        if not tables or not seeds:
            continue
        best = None
        for table in tables:
            if len(table) < 8:
                continue
            step, covered = pick_step(table, seeds)
            if best is None or covered > best[0]:
                best = (covered, table, step)
        if best is None or best[0] == 0:
            weak += 1
            continue
        _, table, step = best
        runs = L.decrypt_runs(table, 4, step)
        scored = []
        for off, length, key, plain in runs:
            scored.append((off, length, key, plain, score_text(model, plain)))
        kept = tile(model, scored)
        for off, length, key, plain, score in kept:
            if score < -7.5:
                continue
            rows.append((rel, off, length, key, score, plain))
    rows.sort(key=lambda r: (r[0], r[1]))
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("class\toffset\tlength\tkey\tscore\ttext\n")
        for rel, off, length, key, score, plain in rows:
            fh.write("%s\t%d\t%d\t%d\t%.2f\t%s\n" % (rel, off, length, key, score, plain.replace("\t", "\\t").replace("\n", "\\n")))
    print("strings: %d from %d classes (weak %d), %.1f s -> %s" % (
        len(rows), len({r[0] for r in rows}), weak, time.time() - started, OUT))


if __name__ == "__main__":
    main()
