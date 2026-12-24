"""Lists every class that still carries an encrypted-string decryptor whose
last parameter is Object[] but which is not the standard decryptor
(a(int, int, char, Object[])), and says whether its call-site arguments could
be computed statically.

Usage: python newstyle_inventory.py
Writes newstyle_inventory.tsv in the analysis folder.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import newstyle_args as N

BASE = N.base
OUT = os.path.join(HERE, "newstyle_inventory.tsv")
DEC = re.compile(r"(?:private |public )?static (?:void|Object|String)\s+(\w+)\(([^)]*)\) \{")
STANDARD = {"int": 0, "int": 0}


def is_standard(params):
    return params == ["int", "int", "char"]


def main():
    rows = []
    for root, _, names in os.walk(BASE):
        for n in names:
            if not n.endswith(".java"):
                continue
            p = os.path.join(root, n)
            try:
                t = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            if "Object[]" not in t:
                continue
            decs = []
            for m in DEC.finditer(t):
                params = [q.strip() for q in m.group(2).split(",")]
                if "Object[]" not in m.group(2):
                    continue
                kinds = [q.split()[0] for q in params]
                if not kinds or kinds[-1] != "Object[]":
                    continue
                decs.append((m.group(1), kinds[:-1]))
            if not decs:
                continue
            nonstd = [d for d in decs if not is_standard(d[1])]
            if not nonstd:
                continue
            rel = p.replace(BASE + os.sep, "")
            info = N.parse_class(rel)
            calls = len(info["calls"]) if info else 0
            rows.append((rel, len(decs), len(nonstd), calls,
                         ";".join("%s(%s)" % (nm, ",".join(tp)) for nm, tp in nonstd)[:160]))
    rows.sort(key=lambda r: (r[0].count(os.sep) and r[0].rsplit(os.sep, 1)[0], r[0]))
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("class\tdecryptors\tnew_styledecryptors\tresolved_calls\tsignatures\n")
        for r in rows:
            fh.write("\t".join(str(x) for x in r) + "\n")
    pk = {}
    for r in rows:
        k = r[0].rsplit(os.sep, 1)[0] if os.sep in r[0] else "."
        pk[k] = pk.get(k, 0) + 1
    print("classes with new-style decryptors:", len(rows))
    print("with at least one resolved call:", sum(1 for r in rows if r[3] > 0))
    print("total resolved calls:", sum(r[3] for r in rows))
    for k, v in sorted(pk.items(), key=lambda kv: -kv[1])[:40]:
        print("%5d  %s" % (v, k))


if __name__ == "__main__":
    main()
