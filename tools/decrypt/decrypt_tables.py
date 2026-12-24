"""Decrypts every encrypted string table of the decompiled app offline.

The tables are the char[] literals of the classes listed in encrypted_classes.txt.
Runtime probing of the app's decryptor showed that each string is XOR-encrypted
with a keystream that only depends on the string's own 16-bit key and on the
character's position inside the string:

    plain[k] = table[off + k] ^ 0x2D02 ^ key ^ ((k * 0x1FF) mod 2^16)

The start offset and the key of every string are unknown, so each table
position is tried as a string start with every key that yields a printable first
character; a run is kept when at least MINLEN characters decode to text.

Usage: python decrypt_tables.py [min_length]
Writes decrypted_strings.tsv next to the decompile folder.
"""
import os
import re
import sys
import time

BASE = r"C:\Users\user\Desktop\Upbit\decompile"
LIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "encrypted_classes.txt")
OUT = os.path.join(BASE, "decrypted_strings.tsv")
MASK = 0xFFFF
MASK_A = 0x2D02
STEP = 0x1FF
try:
    MINLEN = int(sys.argv[1]) if len(sys.argv) > 1 else 3
except ValueError:
    # Another script was started with a non-numeric argument and imported this module.
    MINLEN = 3
END = "ByteBuffer.wrap(\""


def printable(c):
    # Visible ASCII only: tab and newline let short garbage score well under
    # a language model trained on source code.
    return 0x20 <= c <= 0x7E


PRINT = [c for c in range(MASK + 1) if printable(c)]
PRINT_SET = set(PRINT)
# key candidates per difference of the first two characters: p ^ q = d
PAIRS = {}
for p in PRINT:
    for q in PRINT:
        PAIRS.setdefault(p ^ q, []).append(p)


def unescape(literal):
    """Decodes a Java string literal to ISO-8859-1 bytes (mappable characters)."""
    out = bytearray()
    i, n = 0, len(literal)
    while i < n:
        ch = literal[i]
        if ch != "\\":
            out.append(ord(ch) if ord(ch) <= 0xFF else 0x3F)
            i += 1
            continue
        i += 1
        c = literal[i]
        if c == "u":
            while literal[i] == "u":
                i += 1
            out.append(int(literal[i:i + 4], 16))
            i += 4
            continue
        simple = {"b": 8, "t": 9, "n": 10, "f": 12, "r": 13, '"': 34, "'": 39, "\\": 92}
        if c in simple:
            out.append(simple[c])
            i += 1
            continue
        if "0" <= c <= "7":
            j = i
            value = 0
            while j < n and j < i + 3 and "0" <= literal[j] <= "7" and value * 8 + int(literal[j], 8) <= 255:
                value = value * 8 + int(literal[j], 8)
                j += 1
            out.append(value)
            i = j
            continue
        out.append(ord(c) if ord(c) <= 0xFF else 0x3F)
        i += 1
    return bytes(out)


def tables_of(path, _text=None):
    """Returns the encrypted char tables of a decompiled class, in order."""
    text = _text if _text is not None else open(path, encoding="utf-8", errors="replace").read()
    tables = []
    for m in re.finditer(r"\.asCharBuffer\(\)\.get\(", text):
        start = text.rfind(END, 0, m.start())
        if start < 0:
            continue
        i = start + len(END)
        while i < len(text):
            if text[i] == "\\":
                i += 2
                continue
            if text[i] == '"':
                break
            i += 1
        raw = text[start + len(END):i]
        data = unescape(raw)
        if len(data) % 2:
            data = data[:-1]
        table = [(data[j] << 8) | data[j + 1] for j in range(0, len(data), 2)]
        tables.append(table)
    return tables


def decrypt_table(table, step=STEP):
    """Returns every maximal text run as (offset, length, key, text).

    The keystream step is the low 16 bits of (seed ^ 0xDA61B83FC6B02D02),
    so each class uses the step derived from its own seed."""
    n = len(table)
    runs = []
    for off in range(n):
        if off + 1 >= n:
            break
        first = table[off] ^ MASK_A
        # plain[0] ^ plain[1] == table[off] ^ table[off + 1] ^ step, so the
        # first character is found through the pairs of printable characters.
        for p in PAIRS.get(table[off] ^ table[off + 1] ^ step, ()):
            key = first ^ p
            k = 1
            while True:
                k1 = off + k
                if k1 >= n:
                    break
                ks = (k * step) & MASK
                if (table[k1] ^ MASK_A ^ key ^ ks) not in PRINT_SET:
                    break
                k += 1
            if k >= MINLEN:
                plain = "".join(chr(table[off + j] ^ MASK_A ^ key ^ ((j * step) & MASK)) for j in range(k))
                runs.append((off, k, key, plain))
    return runs


def main():
    rows = []
    started = time.time()
    for line in open(LIST, encoding="utf-8"):
        line = line.strip()
        if "sources" not in line:
            continue
        rel = line.split("sources", 1)[1].lstrip("\\/").replace("\\", os.sep).replace("/", os.sep)
        path = os.path.join(BASE, "sources", rel)
        try:
            tables = tables_of(path)
        except (OSError, ValueError) as e:
            print("skip", rel, e)
            continue
        if not tables:
            print("no table", rel)
            continue
        for index, table in enumerate(tables):
            runs = decrypt_table(table)
            covered = sum(r[1] for r in runs)
            for off, length, key, plain in runs:
                rows.append((rel, index, off, length, key, plain))
            print("%-78s table %d: %6d chars, %4d runs, %5.1f%% covered" % (
                rel[-78:], index, len(table), len(runs), 100.0 * covered / max(len(table), 1)))
    rows.sort(key=lambda r: (r[0], r[1], r[2]))
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("class\ttable\toffset\tlength\tkey\ttext\n")
        for rel, index, off, length, key, plain in rows:
            text = plain.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")
            fh.write("%s\t%d\t%d\t%d\t%d\t%s\n" % (rel, index, off, length, key, text))
    print("rows: %d, %.1f s -> %s" % (len(rows), time.time() - started, OUT))


if __name__ == "__main__":
    main()
