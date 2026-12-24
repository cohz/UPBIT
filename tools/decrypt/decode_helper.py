"""Reproduces the string decoding of the app's reflection-obfuscation helper
(class `xKmt_1`) so that class and method names it resolves can be read
without running the app.

Usage: python decode_helper.py <path to decompiled xKmt_1.java>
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
    m = re.search(r'str3 = "((?:[^"\\]|\\.)*)";\s*\n\s*str4 = "ISO-8859-1"', src)
    if not m:
        raise SystemExit("table literal not found")
    chars = unescape_java(m.group(1))
    bad = [c for c in chars if c > 0xFF]
    if bad:
        print("warning: %d chars above 0xFF" % len(bad), file=sys.stderr)
    data = bytes(c & 0xFF for c in chars[:1031])
    if len(data) < 1031:
        raise SystemExit("table too short: %d" % len(data))
    return data


def decode_string(table, i, b, b2):
    """`xKmt_1.$$c(int, byte, byte)` on the branch that keeps array bounds valid."""
    length = 36 - b2
    index = 1028 - i
    value = b + 33
    out = bytearray()
    for _ in range(length):
        out.append(value & 0xFF)
        value += table[index]
        index += 1
    return out.decode("utf-8", errors="replace")


if __name__ == "__main__":
    table = load_table(sys.argv[1])

    def signed(b):
        return b - 256 if b > 127 else b

    boot = decode_string(table, 427, signed(table[994]), signed(table[281]))
    method = decode_string(table, signed(table[96]), signed(table[110]), -signed(table[419]))
    print("bootstrap class:", boot)
    print("resolver method:", method)
