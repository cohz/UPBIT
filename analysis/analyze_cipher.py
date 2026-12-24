"""Extracts the encrypted character table of a string-encrypted class from its
decompiled Java source and compares it with an expected plaintext to expose the
cipher's structure.

Usage: python analyze_cipher.py <KrUrls.java> [expected_first_plaintext]
"""
import re
import sys

ESCAPES = {"n": 10, "r": 13, "t": 9, "b": 8, "f": 12, '"': 34, "'": 39, "\\": 92}


def unescape_java(literal):
    out = []
    i = 0
    while i < len(literal):
        ch = literal[i]
        if ch != "\\":
            out.append(ord(ch))
            i += 1
            continue
        i += 1
        e = literal[i]
        if e == "u":
            while literal[i] == "u":
                i += 1
            out.append(int(literal[i:i + 4], 16))
            i += 4
        elif e in ESCAPES:
            out.append(ESCAPES[e])
            i += 1
        elif e in "01234567":
            m = re.match(r"[0-7]{1,3}", literal[i:])
            out.append(int(m.group(0), 8))
            i += len(m.group(0))
        else:
            raise ValueError("unknown escape \\" + e)
    return out


def load_table(path):
    src = open(path, encoding="utf-8").read()
    m = re.search(r'ByteBuffer\.wrap\("((?:[^"\\]|\\.)*)"\.getBytes', src)
    if not m:
        raise SystemExit("table literal not found")
    chars = unescape_java(m.group(1))
    data = bytes(c & 0xFF for c in chars)
    # asCharBuffer() reads big-endian 16-bit values
    return [(data[i] << 8) | data[i + 1] for i in range(0, len(data) - 1, 2)]


if __name__ == "__main__":
    table = load_table(sys.argv[1])
    print("table chars:", len(table))
    plain = sys.argv[2] if len(sys.argv) > 2 else "api.upbit.com"
    for name, fn in (("xor", lambda c, p: c ^ p), ("sub", lambda c, p: (c - p) & 0xFFFF),
                     ("add", lambda c, p: (c + p) & 0xFFFF)):
        diffs = [fn(table[k], ord(plain[k])) for k in range(len(plain))]
        steps = [(diffs[k + 1] - diffs[k]) & 0xFFFFFFFF for k in range(len(diffs) - 1)]
        print(name, "diffs:", " ".join("%04x" % d for d in diffs))
        print(name, "steps:", " ".join("%08x" % d for d in steps))
