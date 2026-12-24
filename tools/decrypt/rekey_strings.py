"""Picks the final variant of every decrypted string.

Several keys decode the same run to printable text; they differ only by a
constant XOR. Two models are combined to choose among them: a language model
that keeps upper and lower case letters apart (trained on the string literals
of the plain classes) and a preference for identifier-like text. A variant
only replaces the language model's first choice when it clearly reads as an
identifier or a number, so URLs and paths are left alone.

Usage: python rekey_strings.py   (run after tile_strings.py)
Writes decrypted_strings_final.tsv next to the decompile folder.
"""
import os

import lm_decrypt as L
from decrypt_tables import BASE

TSV = os.path.join(BASE, "decrypted_strings_clean.tsv")
OUT = os.path.join(BASE, "decrypted_strings_final.tsv")
IDENT = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_")
SOFT = set(" .-/:$ {},[]\"'=")
MAYBE = IDENT | SOFT


def unescape(text):
    out, i = [], 0
    while i < len(text):
        c = text[i]
        if c == "\\" and i + 1 < len(text):
            out.append({"n": "\n", "t": "\t", "r": "\r", "\\": "\\"}.get(text[i + 1], text[i + 1]))
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def escape(text):
    return text.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")


def identifier_share(text):
    n = max(len(text), 1)
    return sum(c in IDENT for c in text) / n, sum(c in MAYBE for c in text) / n


def main():
    corpus = open(L.CORPUS_FILE, encoding="ascii", errors="replace").read()
    case = L.Model(L.encode_case(corpus), size=L.CASE_SIZE)
    del corpus

    def score(text):
        s = case.scores(L.encode_case(text))
        return float(s.sum()) / max(len(s) - 1, 1)

    rows, changed = [], 0
    with open(TSV, encoding="utf-8") as fh:
        header = fh.readline().rstrip("\n").split("\t")
        for line in fh:
            p = line.rstrip("\n").split("\t", len(header) - 1)
            if len(p) < len(header):
                continue
            if p[7] == "text" and 3 <= int(p[3]):
                text = unescape(p[8])
                if not (text.startswith("http") or "://" in text or "${" in text):
                    ident, maybe = identifier_share(text)
                    current = score(text)
                    best = None
                    for d in range(1, 256):
                        v = "".join(chr(ord(c) ^ d) for c in text)
                        if not all(0x20 <= ord(c) <= 0x7E or c in "\t\n\r" for c in v):
                            continue
                        v_ident, v_maybe = identifier_share(v)
                        if v_ident < 0.85 and v_maybe < 0.97:
                            continue
                        if v.lower() == text.lower():
                            continue  # only the case differs, nothing tells them apart
                        s = score(v)
                        if s > current + 1.0 and (best is None or s > best[0]):
                            best = (s, d, v)
                    # Text that already reads as words is kept; letter salad is replaced.
                    if best is not None and (current < -5.0 or (ident < 0.6 and maybe < 0.8)):
                        p[4] = str(int(p[4]) ^ best[1])
                        p[8] = escape(best[2])
                        changed += 1
            rows.append(p)
    with open(OUT, "w", encoding="utf-8", newline="\n") as fl:
        fl.write("\t".join(header) + "\n")
        for p in rows:
            fl.write("\t".join(p) + "\n")
    print("rows %d, re-keyed %d -> %s" % (len(rows), changed, OUT))


if __name__ == "__main__":
    main()
