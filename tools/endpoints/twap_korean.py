"""Decrypts the TwapEventTracker table, whose strings mix ASCII and Korean.

Korean strings all use key 0; ASCII strings use other keys. Every offset is a
candidate start (key-0 run over ASCII+Hangul, and ASCII runs for every key
that yields printable text). A dynamic program picks the tiling of the whole
table that maximises the summed score: Hangul bigram probabilities from the
app's Korean resources for Korean characters, the case sensitive language
model for ASCII. Writes twap_korean.tsv.
"""
import collections
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lm_decrypt as L
from decrypt_tables import BASE, MASK, MASK_A, PAIRS, PRINT_SET, tables_of

REL = r"com\dunamu\exchange\feature\twap\common\TwapEventTracker.java"
STEP = 0x32c1
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "twap_korean.tsv")
BONUS = 7.0


def hangul_counts():
    base = os.path.join(BASE, "resources")
    uni, bi, words = collections.Counter(), collections.Counter(), collections.Counter()
    for root, _, names in os.walk(base):
        for n in names:
            if not n.endswith(".xml"):
                continue
            try:
                t = open(os.path.join(root, n), encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            if "\uac00" not in t:
                continue
            prev = None
            for ch in t:
                if "\uac00" <= ch <= "\ud7a3":
                    uni[ch] += 1
                    if prev is not None:
                        bi[(prev, ch)] += 1
                    prev = ch
                else:
                    prev = None
            for m in re.finditer("[가-힣]+", t):
                words[m.group(0)] += 1
    return uni, bi, words


def app_text():
    """Plain text already decrypted from the other tables, to tune the ASCII model."""
    parts = []
    p = os.path.join(BASE, "decrypted_strings_final.tsv")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8").read().split("\n")[1:]:
            cols = line.split("\t")
            if len(cols) >= 9 and cols[7] == "text":
                parts.append(cols[8])
    p = os.path.join(HERE, "callsites", "newstyle_strings.tsv")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8").read().split("\n")[1:]:
            cols = line.split("\t")
            if len(cols) >= 3:
                parts.append(cols[2])
    return "\n".join(parts)


def main():
    uni, bi, words = hangul_counts()
    total = sum(uni.values()) + 11172
    word_total = sum(words.values()) + 4562

    def hang_token_lp(tok):
        if tok in words:
            return math.log((words[tok] + 1) / word_total) / len(tok)
        vals = []
        for i, ch in enumerate(tok):
            if i and (tok[i - 1], ch) in bi:
                vals.append(math.log((bi[(tok[i - 1], ch)] + 0.3) / (uni[tok[i - 1]] + 0.3 * 11172)))
            else:
                vals.append(math.log((uni.get(ch, 0) + 0.5) / total))
        return sum(vals) / len(vals) - 0.8

    corpus = open(L.CORPUS_FILE, encoding="ascii", errors="replace").read()
    extra = app_text()
    gen = L.Model(L.encode(corpus + "\n" + extra * 6))
    case = L.Model(L.encode_case(corpus + "\n" + extra * 6), size=L.CASE_SIZE)
    del corpus

    def ascii_lp(chars):
        s = "".join(map(chr, chars))
        if len(s) >= 4:
            cs = case.scores(L.encode_case(s))
            csc = float(cs.sum()) / (len(s) - 1)
            sc = 0.5 * L.text_score(gen, s) + 0.5 * csc
            sc -= 0.9 * sum(1 for c in s if c.isupper() or c.isdigit()) / len(s)
            sc -= 1.2 * sum(1 for c in s if not (c.isalnum() or c in " _.-/:")) / len(s)
            return sc
        return sum(-2.5 if (c.isalnum() or c in "_ .-/:") else -5.0 for c in s) / max(len(s), 1)

    tab = tables_of(os.path.join(BASE, "sources", REL))[0]
    n = len(tab)

    def ok(c):
        return (0x20 <= c <= 0x7E) or (0xAC00 <= c <= 0xD7A3)

    def decode(off, length, key):
        return [tab[off + j] ^ MASK_A ^ key ^ ((j * STEP) & MASK) for j in range(length)]

    def run_len(off, key, pred, limit=200):
        k = 0
        while off + k < n and k < limit:
            c = tab[off + k] ^ MASK_A ^ key ^ ((k * STEP) & MASK)
            if not pred(c):
                break
            k += 1
        return k

    def score(chars):
        """Total score of a candidate, compared with BONUS per covered character."""
        total_lp = 0.0
        text = "".join(map(chr, chars))
        for m in re.finditer("[가-힣]+", text):
            tok = m.group(0)
            total_lp += hang_token_lp(tok) * len(tok)
        run = []
        for c in text + "\x00":
            if 0x20 <= ord(c) <= 0x7E:
                run.append(c)
            elif run:
                total_lp += ascii_lp([ord(x) for x in run]) * len(run)
                run = []
        odd = sum(1 for c in chars if not (chr(c).isalnum() or chr(c) in " _.-/:"))
        return total_lp - 1.5 * odd + BONUS * len(chars)

    ext = list(range(0x20, 0x7F)) + list(range(0xAC00, 0xD7A4))
    ext_set = set(ext)
    best_at = {}
    for pos in range(n):
        cands = []
        seen = set()
        if pos + 1 < n:
            delta = tab[pos] ^ tab[pos + 1] ^ STEP
            for p in ext:
                if (p ^ delta) not in ext_set:
                    continue
                key = (tab[pos] ^ MASK_A) ^ p
                if key in seen:
                    continue
                seen.add(key)
                kl = run_len(pos, key, lambda c: c in ext_set)
                if kl >= 2:
                    chars = decode(pos, kl, key)
                    cands.append((score(chars), kl, key, chars))
        if cands:
            cands.sort(key=lambda c: -c[0] / c[1])
            best_at[pos] = cands[:6]

    NEG = -1e18
    best = [NEG] * (n + 1)
    back = [None] * (n + 1)
    best[n] = 0.0
    for pos in range(n - 1, -1, -1):
        if best[pos + 1] > best[pos]:
            best[pos] = best[pos + 1]
            back[pos] = (1, None)
        for sc, ln, key, chars in best_at.get(pos, ()):
            if pos + ln <= n and best[pos + ln] + sc > best[pos]:
                best[pos] = best[pos + ln] + sc
                back[pos] = (ln, (key, chars))
    rows = []
    pos = 0
    while pos < n:
        ln, info = back[pos]
        if info is None:
            rows.append((pos, 0, None, ""))
        else:
            key, chars = info
            rows.append((pos, ln, key, "".join(map(chr, chars))))
        pos += ln

    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("offset\tlength\tkey\ttext\n")
        for off, ln, key, text in rows:
            fh.write("%d\t%d\t%s\t%s\n" % (off, ln, key, text.replace("\t", "\\t").replace("\n", "\\n")))
    gaps = sum(1 for r in rows if r[1] == 0)
    print("rows %d, gaps %d, covered %d of %d" % (len(rows), gaps, sum(r[1] for r in rows), n))
    for off, ln, key, text in rows:
        print("  %4d %3d %-6s %r" % (off, ln, key, text[:70]))


if __name__ == "__main__":
    main()
