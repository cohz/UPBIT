"""Second pass over every class that uses the standard string decryptor.

For each class the char[] table and the long seed are extracted, every seed
gives a keystream step, and for every offset the printable run that scores best
under the combined language model (general + case sensitive, with penalties for
upper case, digits and rare punctuation) is kept. Overlapping runs are trimmed
so that the table is tiled. Writes standard_strings2.tsv.
"""
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lm_decrypt as L
from decrypt_tables import BASE, MASK, MASK_A, STEP

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "standard_strings2.tsv")
KONST = 0xDA61B83FC6B02D02
DEC_SIG = re.compile(r"static void \w+\(int \w+, int \w+, char \w+, Object\[\] \w+\)")
SEED = re.compile(r"=\s*(-?\d{10,20})L;")
CHAR_TABLE = re.compile(r"new char\[\]\s*\{")
MAX_TABLE = 4000


def char_literal_items(text, start):
    items, i, n = [], start, len(text)
    while i < n:
        while i < n and text[i] in " \t\r\n,":
            i += 1
        if i >= n or text[i] == "}":
            break
        if text[i] != "'":
            return None
        i += 1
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
    from decrypt_tables import tables_of
    try:
        tables.extend(tables_of(None, _text=text))
    except Exception:
        pass
    return tables


def main():
    started = time.time()
    corpus = open(L.CORPUS_FILE, encoding="ascii", errors="replace").read()
    extra = ""
    p_all = os.path.join(BASE, "decrypted_strings_all.tsv")
    if os.path.exists(p_all):
        for line in open(p_all, encoding="utf-8").read().split("\n")[1:]:
            c = line.split("\t")
            if len(c) >= 9 and c[7] == "text":
                extra += c[8] + "\n"
    gen = L.Model(L.encode(corpus + "\n" + extra * 3))
    case = L.Model(L.encode_case(corpus + "\n" + extra * 3), size=L.CASE_SIZE)
    del corpus

    def cs(t):
        if len(t) < 4:
            return -3.0
        sc = case.scores(L.encode_case(t))
        return float(sc.sum()) / (len(t) - 1)

    def gs(t):
        if len(t) < 4:
            return -3.0
        return L.text_score(gen, t)

    def comb(t):
        n = len(t)
        if n == 0:
            return -99.0
        pen = sum(1 for c in t if c.isupper() or c.isdigit()) / n
        odd = sum(1 for c in t if not (c.isalnum() or c in " _.-/:[]{}")) / n
        return 0.5 * gs(t) + 0.5 * cs(t) - 0.9 * pen - 1.2 * odd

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
    print("classes:", len(files), "%.1f s" % (time.time() - started))

    rows = []
    weak = 0
    for rel, text in files:
        tables = [t for t in tables_of_file(text) if 8 <= len(t) <= MAX_TABLE]
        seeds = sorted({int(m) for m in SEED.findall(text)})
        if not tables or not seeds:
            weak += 1
            continue
        best = None
        for table in tables:
            for seed in seeds:
                step = (seed ^ KONST) & MASK
                runs = L.decrypt_runs(table, 2, step)
                by_off = {}
                for off, ln, key, plain in runs:
                    sc = comb(plain) + 0.03 * ln
                    if off not in by_off or sc > by_off[off][0]:
                        by_off[off] = (sc, ln, key, plain)
                total = sum(v[0] for v in by_off.values())
                if best is None or total > best[0]:
                    best = (total, by_off)
        if best is None:
            weak += 1
            continue
        chosen = sorted(((off,) + v for off, v in best[1].items()))
        kept = []
        for off, sc, ln, key, plain in chosen:
            if kept and off < kept[-1][0] + kept[-1][1]:
                continue
            kept.append([off, ln, key, plain, sc])
        got = 0
        for off, ln, key, plain, sc in kept:
            if sc < -5.5:
                continue
            rows.append((rel, off, ln, key, sc, plain))
            got += 1
        if got == 0:
            weak += 1
    rows.sort(key=lambda r: (r[0], r[1]))
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("class\toffset\tlength\tkey\tscore\ttext\n")
        for rel, off, ln, key, sc, plain in rows:
            fh.write("%s\t%d\t%d\t%d\t%.2f\t%s\n" % (rel, off, ln, key, sc, plain.replace("\t", "\\t").replace("\n", "\\n")))
    print("strings %d from %d classes (weak %d), %.1f s" % (len(rows), len({r[0] for r in rows}), weak, time.time() - started))


if __name__ == "__main__":
    main()
