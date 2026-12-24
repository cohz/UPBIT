"""Collects the decrypted strings reported by the bulk Frida batches.

Usage: python collect_bulk.py
Reads frida/bulk_NN.jsonl (the current job order) and writes
callsites/all_strings.tsv and callsites/all_strings.json; prints the error
statistics.
"""
import collections
import glob
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "callsites")
CURRENT = re.compile(r"(bulk|extra)_\d\d\.jsonl$")


def sort_key(k):
    return (k[0], k[1], k[2], k[3] or "")


def main():
    rows, errors, infos = {}, collections.Counter(), []
    paths = [p for p in sorted(glob.glob(os.path.join(HERE, "frida", "*_*.jsonl"))) if CURRENT.search(p)]
    for path in paths:
        for line in open(path, encoding="utf-8", errors="replace"):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            t = d.get("type")
            if t == "str":
                lines = d["lines"] if isinstance(d["lines"], list) else [d["lines"]]
                key = (d["cls"], d["method"], tuple(lines), d["text"])
                rows[key] = rows.get(key, 0) + 1
            elif t == "err":
                errors[(d.get("step"), re.sub(r"-?\d+", "N", str(d.get("text", ""))[:70]))] += 1
            elif t == "info":
                infos.append(d.get("text", ""))
    done = sum(1 for path in paths if '"type": "done"' in open(path, encoding="utf-8", errors="replace").read())
    ordered = sorted(rows, key=sort_key)
    with open(os.path.join(OUT, "all_strings.tsv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("class\tmethod\tlines\ttext\n")
        for cls, method, lines, text in ordered:
            safe = "" if text is None else text.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")
            fh.write("%s\t%s\t%s\t%s\n" % (cls, method, ",".join(str(x) for x in lines), safe))
    json.dump([{"cls": k[0], "method": k[1], "lines": list(k[2]), "text": k[3]} for k in ordered],
              open(os.path.join(OUT, "all_strings.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print("batches done: %d of %d, strings: %d, classes: %d" % (done, len(paths), len(rows), len({k[0] for k in rows})))
    for k, v in errors.most_common(12):
        print("  err %5d %s" % (v, k))
    kinds = collections.Counter()
    for s in infos:
        kinds[re.sub(r"[: ].*", "", s)[:40]] += 1
    print("  info:", [(re.sub(r"\d+", "N", k), v) for k, v in kinds.most_common(6)])


if __name__ == "__main__":
    main()
