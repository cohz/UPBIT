"""Ranks the candidate plaintexts of every encrypted string with a character
language model, so that the true text is told apart from the other keys that
also decode to printable characters.

Two models are used: a general one trained on the string literals of the
classes that are not encrypted (same kind of text: hosts, API paths, JSON, log
messages) and an app-specific one trained on the strings the general model
accepted with a wide margin. A string is kept when both agree.

Usage: python lm_decrypt.py [min_length]
Writes decrypted_strings.tsv next to the decompile folder.
"""
import os
import re
import sys
import time

import numpy as np

from decrypt_tables import BASE, LIST, MASK, MASK_A, STEP, PAIRS, PRINT_SET, tables_of

OUT = os.path.join(BASE, "decrypted_strings.tsv")
HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS_FILE = os.path.join(HERE, "lm_corpus.txt")
MINLEN = int(sys.argv[1]) if len(sys.argv) > 1 else 4
SYMBOLS = "/.-_:,\"';()[]{}$=?&%!*+@#<>~|" + "0123456789" + "abcdefghijklmnopqrstuvwxyz"
SPACE = len(SYMBOLS)
UPPER = SPACE + 1
OTHER = SPACE + 2
SEP = SPACE + 3
SIZE = SPACE + 4
BACKOFF = 3.0
CORPUS_LIMIT = 60_000_000

CODE = np.full(128, OTHER, dtype=np.uint8)
for i, ch in enumerate(SYMBOLS):
    CODE[ord(ch)] = i
for c in range(ord("A"), ord("Z") + 1):
    CODE[c] = UPPER
CODE[0x20] = SPACE
LITERAL = re.compile(r'"((?:[^"\\\n]|\\.)*)"')
SIMPLE = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f"}
HEX = re.compile(r"\\u+([0-9a-fA-F]{4})")


def decode_literal(raw):
    def sub(m):
        return chr(int(m.group(1), 16))
    text = HEX.sub(sub, raw)
    out, i = [], 0
    while i < len(text):
        ch = text[i]
        if ch != "\\" or i + 1 >= len(text):
            out.append(ch)
            i += 1
            continue
        out.append(SIMPLE.get(text[i + 1], text[i + 1]))
        i += 2
    return "".join(out)


def encrypted_paths():
    paths = set()
    for line in open(LIST, encoding="utf-8"):
        line = line.strip()
        if "sources" in line:
            rel = line.split("sources", 1)[1].lstrip("\\/").replace("/", os.sep)
            paths.add(os.path.normcase(os.path.join(BASE, "sources", rel)))
    return paths


def build_corpus():
    """Collects the string literals of the plain classes of the app."""
    skip = encrypted_paths()
    parts, files = [], 0
    for root in ("com/dunamu/exchange", "j", "com/reown"):
        for dirpath, _, names in os.walk(os.path.join(BASE, "sources", root)):
            for name in names:
                path = os.path.join(dirpath, name)
                if os.path.normcase(path) in skip or os.path.getsize(path) > 4_000_000:
                    continue
                try:
                    text = open(path, encoding="utf-8", errors="replace").read()
                except OSError:
                    continue
                files += 1
                for m in LITERAL.finditer(text):
                    lit = m.group(1)
                    if 3 <= len(lit) <= 3000:
                        parts.append(decode_literal(lit))
                if sum(len(p) for p in parts[-200:]) > CORPUS_LIMIT:
                    break
    return "\n".join(parts)[:CORPUS_LIMIT], files


def encode(text):
    arr = np.frombuffer(text.encode("ascii", "replace"), dtype=np.uint8)
    codes = CODE[np.minimum(arr, 127)].astype(np.int64)
    codes[arr >= 128] = OTHER
    return codes


class Model:
    """Character n-gram counts up to order 4 over SIZE symbols."""

    def __init__(self, codes, size=SIZE):
        self.size = size
        n = len(codes)
        self.c4 = np.zeros(self.size ** 4, dtype=np.int32)
        self.c3 = np.zeros(self.size ** 3, dtype=np.int32)
        self.c2 = np.zeros(self.size ** 2, dtype=np.int32)
        self.c1 = np.bincount(codes, minlength=self.size).astype(np.int64)
        step = 6_000_000
        for start in range(0, n - 3, step):
            seg = codes[start:start + step + 3]
            k2 = seg[:-1] * self.size + seg[1:]
            k3 = k2[:-1] * self.size + seg[2:]
            self.c2 += np.bincount(k2, minlength=self.size ** 2)
            self.c3 += np.bincount(k3, minlength=self.size ** 3)
            self.c4 += np.bincount(k3[:-1] * self.size + seg[3:], minlength=self.size ** 4)

    def scores(self, codes):
        """Log probability of each character given the preceding ones."""
        n = len(codes)
        if n < 2:
            return np.zeros(n)
        c = codes.astype(np.int64)
        p1 = (self.c1[c] + 1.0) / (self.c1.sum() + self.size)
        p2 = (self.c2[c[:-1] * self.size + c[1:]] + BACKOFF * p1[1:]) / (self.c1[c[:-1]] + BACKOFF)
        ctx2 = c[:-2] * self.size + c[1:-1]
        p3 = (self.c3[ctx2 * self.size + c[2:]] + BACKOFF * p2[1:]) / (self.c2[ctx2] + BACKOFF)
        ctx3 = ctx2[:-1] * self.size + c[2:-1]
        p4 = (self.c4[ctx3 * self.size + c[3:]] + BACKOFF * p3[1:]) / (self.c3[ctx3] + BACKOFF)
        out = np.zeros(n)
        out[1] = np.log(p2[0])
        out[2] = np.log(p3[0])
        out[3:] = np.log(p4)
        return out


CASE_SIZE = 60


def encode_case(text):
    """Codes for a model that keeps upper and lower case letters apart."""
    arr = np.frombuffer(text.encode("ascii", "replace"), dtype=np.uint8)
    codes = np.full(len(arr), CASE_SIZE - 1, dtype=np.int64)
    lower = (arr >= 97) & (arr <= 122)
    upper = (arr >= 65) & (arr <= 90)
    codes[lower] = arr[lower] - 97
    codes[upper] = arr[upper] - 65 + 26
    codes[(arr >= 48) & (arr <= 57)] = 52
    for code, ch in ((53, "_"), (54, "."), (55, "/"), (56, "-"), (57, ":"), (58, " ")):
        codes[arr == ord(ch)] = code
    codes[arr == 10] = 58
    codes[arr == 9] = 58
    return codes


def text_score(model, text):
    """Mean log probability per character of the text under the model."""
    if len(text) < 2:
        return -30.0
    s = model.scores(encode(text))
    return float(s.sum()) / (len(s) - 1)


def decrypt_runs(table, minlen=4, step=STEP):
    """Every maximal printable run together with every key that produces it."""
    n = len(table)
    runs = []
    for off in range(n - 1):
        first = table[off] ^ MASK_A
        for p in PAIRS.get(table[off] ^ table[off + 1] ^ step, ()):
            key = first ^ p
            k = 1
            while off + k < n and (table[off + k] ^ MASK_A ^ key ^ ((k * step) & MASK)) in PRINT_SET:
                k += 1
            if k >= minlen:
                plain = "".join(chr(table[off + j] ^ MASK_A ^ key ^ ((j * step) & MASK)) for j in range(k))
                runs.append((off, k, key, plain))
    return runs


KONST = 0xDA61B83FC6B02D02
SEED = re.compile(r"=\s*(-?\d{10,20})L;")


def seeds_of(text):
    """The long constants a class assigns while initialising (one per decryptor)."""
    return sorted({int(m) for m in SEED.findall(text)})


GETCALL = re.compile(r"\.get\((\w+), (\d+), (\d+)\)")
LONG_FIELD = re.compile(r"static\s+long\s+([A-Za-z0-9_$]+)\s*;")


def tables_of_text(text):
    return tables_of(None, _text=text)


def merged_tables(text):
    """Tables that are loaded into the same char array are joined in order."""
    tables = tables_of_text(text)
    groups = {}
    for m in GETCALL.finditer(text):
        groups.setdefault(m.group(1), []).append((int(m.group(2)), len(groups[m.group(1)])))
    if all(len(parts) == 1 for parts in groups.values()):
        return tables
    merged = []
    used = set()
    for parts in groups.values():
        if len(parts) > 1:
            merged.append([c for _, idx in sorted(parts) for c in tables[idx]])
            used.update(idx for _, idx in parts)
    return merged + [tables[i] for i in range(len(tables)) if i not in used]


def preferred_seeds(text):
    """Seeds assigned to a long field the class declares come before the rest."""
    preferred = []
    for name in set(LONG_FIELD.findall(text)):
        for m in re.finditer(re.escape(name) + r"\s*=\s*(-?\d{10,20})L;", text):
            preferred.append(int(m.group(1)))
    return preferred + [s for s in seeds_of(text) if s not in preferred]


NUMERIC = set("0123456789-,.+ ")


def numeric_score(text):
    """How much a string looks like a comma separated list of numbers (1 = perfect)."""
    if len(text) < 64:
        return -1.0
    frac = sum(c in NUMERIC for c in text) / len(text)
    tokens = text.split(",")
    ok = sum(1 for tok in tokens if tok.lstrip("-+").replace(".", "", 1).isdigit()) / len(tokens)
    return 0.5 * frac + 0.5 * ok


def pick_step(table, seeds):
    """Chooses the keystream step whose runs cover most of the table."""
    best = (STEP, -1)
    for seed in seeds:
        step = (seed ^ KONST) & MASK
        covered = 0
        for _, length, _, _ in decrypt_runs(table, 8, step):
            covered += length
        if covered > best[1]:
            best = (step, covered)
    return best


def rank(model, runs):
    """Picks the text of each string start.

    A real string is the longest run at its offset, so shorter runs starting at
    the same offset are dropped first. Among the keys of equal length the text
    is either a list of numbers (judged by its digits) or text (judged by the
    language model). Returns (offset, length, key, text, score, margin, kind)."""
    by_off = {}
    for off, length, key, plain in runs:
        by_off.setdefault(off, []).append((length, key, plain))
    results = []
    for off, variants in by_off.items():
        longest = max(length for length, _, _ in variants)
        final = [(length, key, plain) for length, key, plain in variants if length >= longest]
        scored = sorted(((text_score(model, plain), length, key, plain) for length, key, plain in final), reverse=True)
        best = scored[0]
        second = scored[1][0] if len(scored) > 1 else -30.0
        numeric = [(numeric_score(plain), length, key, plain) for length, key, plain in final if length >= 64]
        if numeric and max(numeric)[0] >= 0.95:
            nbest = max(numeric)
            results.append((off, nbest[1], nbest[2], nbest[3], best[0], 0.0, "numeric"))
        else:
            results.append((off, best[1], best[2], best[3], best[0], best[0] - second, "text"))
    return results


ACCEPT = -7.0


def main():
    started = time.time()
    if os.path.exists(CORPUS_FILE) and os.path.getsize(CORPUS_FILE) > 1_000_000:
        corpus = open(CORPUS_FILE, encoding="ascii", errors="replace").read()
    else:
        corpus, files = build_corpus()
        open(CORPUS_FILE, "w", encoding="ascii", errors="replace").write(corpus)
        print("corpus: %d chars from %d files, %.1f s" % (len(corpus), files, time.time() - started))
    model = Model(encode(corpus))
    del corpus
    print("model trained, %.1f s" % (time.time() - started))

    tables = []
    every_seed = set()
    for line in open(LIST, encoding="utf-8"):
        line = line.strip()
        if "sources" not in line:
            continue
        rel = line.split("sources", 1)[1].lstrip("\\/").replace("\\", os.sep).replace("/", os.sep)
        path = os.path.join(BASE, "sources", rel)
        try:
            text = open(path, encoding="utf-8", errors="replace").read()
            tabs = merged_tables(text)
        except (OSError, ValueError) as e:
            print("skip", rel, e)
            continue
        seeds = preferred_seeds(text)
        every_seed.update(seeds)
        for index, table in enumerate(tabs):
            tables.append((rel, index, table, seeds))
    print("tables: %d, %d chars, %d distinct seeds, %.1f s" % (
        len(tables), sum(len(t[2]) for t in tables), len(every_seed), time.time() - started))

    # The keystream step comes from the seed of the class that owns the table.
    steps = {}
    for rel, index, table, seeds in tables:
        step, covered = pick_step(table, seeds)
        if covered * 4 < len(table):
            step, covered = pick_step(table, sorted(every_seed))
        steps[(rel, index)] = step
        if covered * 4 < len(table):
            print("weak coverage for %s#%d: %d of %d chars" % (rel, index, covered, len(table)))

    # Strings the model accepts with a wide margin teach it the app's vocabulary.
    first = {}
    accepted = []
    for rel, index, table, seeds in tables:
        results = rank(model, decrypt_runs(table, MINLEN, steps[(rel, index)]))
        first[(rel, index)] = results
        accepted.extend(r[3] for r in results if r[6] == "text" and r[4] >= -4.0 and r[5] >= 4.0)
    print("first pass: %d strings accepted with a wide margin, %.1f s" % (len(accepted), time.time() - started))
    specific = Model(encode("\n".join(accepted))) if len(accepted) > 500 else model

    rows = []
    stats = []
    for rel, index, table, seeds in tables:
        covered = 0
        for off, length, key, plain, score, margin, kind in first[(rel, index)]:
            final = score
            if kind == "text":
                # The general and the app-specific model have to agree.
                final = 0.5 * (score + text_score(specific, plain))
                if final < ACCEPT:
                    continue
            covered += length
            rows.append((rel, index, off, length, key, final, margin, kind, plain))
        stats.append((rel, index, len(table), covered, steps[(rel, index)]))
    rows.sort(key=lambda r: (r[0], r[1], r[2]))
    with open(OUT, "w", encoding="utf-8", newline="\n") as fl:
        fl.write("class\ttable\toffset\tlength\tkey\tscore\tmargin\tkind\ttext\n")
        for rel, index, off, length, key, score, margin, kind, plain in rows:
            text = plain.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")
            fl.write("%s\t%d\t%d\t%d\t%d\t%.2f\t%.2f\t%s\t%s\n" % (rel, index, off, length, key, score, margin, kind, text))
    summary = os.path.join(HERE, "decryption_coverage.txt")
    with open(summary, "w", encoding="utf-8") as fl:
        for rel, index, size, covered, step in stats:
            fl.write("%6.1f%%  %6d of %6d  step %#06x  %s#%d\n" % (100.0 * covered / max(size, 1), covered, size, step, rel, index))
    numeric = sum(1 for r in rows if r[7] == "numeric")
    print("strings written: %d text and %d numeric lists, covering %d of %d chars, total %.1f s -> %s" % (
        len(rows) - numeric, numeric, sum(s[3] for s in stats), sum(s[2] for s in stats), time.time() - started, OUT))


if __name__ == "__main__":
    main()
