"""Builds a table of every REST request class (DAl subclasses): service id,
authentication flag, response class, the service name passed by callers and
the Kotlin function names of the callers.

Usage: python req_map.py
Writes req_map.tsv in the analysis folder.
"""
import os
import re
import json

BASE = r"C:\Users\user\Desktop\Upbit\decompile\sources"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "req_map.tsv")
OUT_JSON = os.path.join(HERE, "req_map.json")

SUB = re.compile(r"(?:class|enum)\s+(\w+)(?:<[^{]*?>)?\s+extends\s+DAl<")
SERVER = re.compile(r"int server\(\)\s*\{[^}]*?return\s+([^;]+);", re.S)
AUTH = re.compile(r"boolean needAuthentication\(\)\s*\{[^}]*?return\s+([^;]+);", re.S)
RESP = re.compile(r"Class<(\w+)> responseClass\(\)")
FUNC = re.compile(r"function: (\w+)")


def main():
    classes = {}
    for root, _, names in os.walk(BASE):
        if os.sep + "j" + os.sep != root[len(BASE):len(BASE) + 3] + os.sep:
            pass
        for n in names:
            if not n.endswith(".java"):
                continue
            p = os.path.join(root, n)
            try:
                t = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            if "extends DAl<" not in t:
                continue
            m = SUB.search(t)
            if not m:
                continue
            name = m.group(1)
            if name in classes:
                continue
            s, a, r = SERVER.search(t), AUTH.search(t), RESP.search(t)
            classes[name] = {
                "class": name,
                "path": p.replace(BASE + os.sep, ""),
                "server": s.group(1).strip() if s else "",
                "auth": a.group(1).strip() if a else "",
                "response": r.group(1) if r else "",
                "sites": [],
            }
    print("request classes:", len(classes))

    # instantiation sites
    for root, _, names in os.walk(BASE):
        for n in names:
            if not n.endswith(".java"):
                continue
            p = os.path.join(root, n)
            try:
                t = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            found = [(m.start(), m.group(1), m.group(2)) for m in re.finditer(
                r"new\s+(\w+)\s*\(([^;]*)\)\s*;", t) if m.group(1) in classes]
            if not found:
                continue
            funcs = FUNC.findall(t)
            lines = t.count("\n", 0, found[0][0])
            for pos, name, args in found:
                line = t.count("\n", 0, pos) + 1
                classes[name]["sites"].append({
                    "file": p.replace(BASE + os.sep, ""),
                    "line": line,
                    "args": args.strip()[:200],
                    "funcs": funcs[:12],
                })
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("class\tserver\tauth\tresponse\tservice_hint\tfunctions\tconstructor_args\n")
        for name in sorted(classes, key=lambda c: (c[0].lower(), c)):
            c = classes[name]
            hints, funcs, args = [], [], []
            for s in c["sites"]:
                a = s["args"]
                m = re.search(r'"([A-Za-z_]+)"', a)
                if m:
                    hints.append(m.group(1))
                elif re.search(r"\b(KoreaType|CommonType)\.(\w+)", a):
                    hints.append(re.search(r"\b(KoreaType|CommonType)\.(\w+)", a).group(0))
                funcs.extend(f for f in s["funcs"] if f not in funcs)
                if a not in args:
                    args.append(a)
            fh.write("\t".join([c["class"], c["server"], c["auth"], c["response"],
                                ",".join(sorted(set(hints))), ",".join(funcs[:8]),
                                " || ".join(args)[:300]]) + "\n")
    json.dump(list(classes.values()), open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False)
    with_hint = sum(1 for c in classes.values() if any(re.search(r'"[A-Za-z_]+"', s["args"]) for s in c["sites"]))
    no_site = sum(1 for c in classes.values() if not c["sites"])
    print("with literal service hint: %d, without instantiation site: %d -> %s" % (with_hint, no_site, OUT))


if __name__ == "__main__":
    main()
