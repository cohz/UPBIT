"""Finds the classes that have new-style decryptors but were left out of the bulk
job list, evaluates their decryptor calls and writes extra job batches.

Usage: python gen_extra.py <batch name> [...more names]
"""
import json
import os
import re
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import newstyle_args2 as N  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FRIDA = os.path.join(HERE, "frida")
SIG = re.compile(r"static\s+[\w.<>\[\]$]+\s+([\w$]+)\s*\(([^)]*)\)\s*\{")
NAMES = sys.argv[1:] or ["extra_00"]


def main():
    index = N.build_index()
    N.INDEX = index
    done = set()
    for nm in os.listdir(FRIDA):
        if re.match(r"bulk_\d\d\.jobs\.json$", nm):
            for job in json.load(open(os.path.join(FRIDA, nm), encoding="utf-8")):
                done.add((job["cls"], job["method"]))
    todo = []
    for nm, path in index.items():
        rel = os.path.relpath(path, N.BASE)
        key = rel.replace("\\", ".")[:-5]
        if key in done:
            continue
        try:
            src = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        if "Object[]" not in src:
            continue
        hits = []
        for m in SIG.finditer(src):
            params = [p.strip().split()[0] for p in m.group(2).split(",") if p.strip()]
            if params and params[-1] == "Object[]":
                hits.append(m.group(1))
        hits = [h for h in hits if (key, h) not in done]
        hits = [h for h in hits if (key, h) not in done]
        # library code: the last Object[] parameter is a varargs buffer, not a decryptor output
        if key.startswith("j.") or key.startswith("com.dunamu."):
            if hits:
                todo.append((rel, path))
    print("classes not in the bulk index with a new-style decryptor: %d" % len(todo))
    jobs, cls_failed = [], 0
    t0 = time.time()
    for rel, path in todo:
        try:
            r = N.process(rel, index=index)
        except Exception as e:  # noqa: BLE001
            r = {"class": rel, "error": repr(e)[:200]}
        if not r or not r.get("calls"):
            cls_failed += 1
            continue
        cls = rel.replace("\\", ".")[:-5]
        by = {}
        for c in r["calls"]:
            if (cls, c["name"]) not in done:
                by.setdefault(c["name"], []).append(c)
        for name, calls in by.items():
            types = next((d["types"] for d in r["decryptors"] if d["name"] == name), None)
            if types is None:
                continue
            jobs.append({"cls": cls, "method": name, "types": types,
                         "calls": [[c["line"]] + list(c["args"]) for c in calls if all(v is not None for v in c["args"])]})
    print("jobs %d, classes without calls %d, %.0f s" % (len(jobs), cls_failed, time.time() - t0))
    per = (len(jobs) + len(NAMES) - 1) // len(NAMES)
    # a call whose arguments the static evaluator does not know (framework calls without a table entry)
    jobs.append({"cls": "j.x5We", "method": "a", "types": ["int", "byte", "int", "int", "short"],
                 "calls": [[845, -113, 0, 737205131, -204337681, -51]]})
    for i, name in enumerate(NAMES):
        part = jobs[i * per:(i + 1) * per]
        json.dump(part, open(os.path.join(FRIDA, name + ".jobs.json"), "w", encoding="utf-8"), ensure_ascii=False)
        print("  %s: %d jobs" % (name, len(part)))


if __name__ == "__main__":
    main()
