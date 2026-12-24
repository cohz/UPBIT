"""Prints the Kotlin metadata names (d2 array) of the classes in a file.

Usage: python kmeta.py <source file> [--all]
Without --all only names that are not JVM type descriptors are shown.
"""
import codecs
import sys


def unescape(s):
    try:
        return codecs.decode(s, "unicode_escape")
    except Exception:
        return s


def main():
    path = sys.argv[1]
    every = "--all" in sys.argv
    text = open(path, encoding="utf-8", errors="replace").read()
    pos = 0
    while True:
        pos = text.find("@Metadata(", pos)
        if pos < 0:
            break
        d2 = text.find("d2 = {", pos, pos + 40000)
        if d2 < 0:
            pos += 10
            continue
        end = text.find("}", d2)
        body = text[d2 + 6:end]
        names = [unescape(x.strip().strip('"')) for x in body.split('", "')]
        shown = names if every else [x for x in names if not x.startswith("L") and not x.startswith("(")]
        print("L%d: %s" % (text.count("\n", 0, pos) + 1, ", ".join(shown)[:700]))
        pos = end


if __name__ == "__main__":
    main()
