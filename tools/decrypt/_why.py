"""Shows why decryptor calls stayed unresolved in the given classes.
Usage: python _why.py <rel class path>..."""
import json, os, sys
import java_eval as E
import newstyle_args2 as N
idx = json.load(open("class_index.json", encoding="utf-8"))
for rel in sys.argv[1:]:
    full = open(os.path.join(N.BASE, rel), encoding="utf-8", errors="replace").read()
    lines = full.split("\n")
    tk = E.tokenize(full)
    n = len(tk)
    hooks = {}
    ms = []
    for j in range(1, n - 1):
        if tk[j][0] == "op" and tk[j][1] == "{" and tk[j-1][0] == "op" and tk[j-1][1] == ")":
            k = N.matching_open(tk, j - 1)
            if k <= 0: continue
            nt = tk[k-1]
            if nt[0] != "id" or nt[1] in N.CONTROL: continue
            if k >= 2 and tk[k-2][0] == "id" and tk[k-2][1] == "new": continue
            start = k - 2
            while start > 0:
                kd, x, _ = tk[start]
                if kd == "op" and x in (";", "{", "}"): break
                start -= 1
            header = [t for t in tk[start + 1:k - 1]]
            static = any(t[0] == "id" and t[1] == "static" for t in header)
            types = N.param_types(tk[k + 1:j - 1])
            end = N.close_index(tk, j)
            if static and types and types[-1] == "Object[]":
                hooks.setdefault(nt[1], types[:-1])
            ms.append((nt[1], j + 1, end))
    r = N.process(rel, index=idx)
    print("==", rel, "calls", len(r["calls"]), "failed", r["failed"], "errors", r["errors"])
    for nm, lo, hi in ms:
        body = tk[lo:hi]
        if not any(t[0] == "id" and t[1] in hooks and q + 1 < len(body) and body[q+1][0] == "op" and body[q+1][1] == "(" for q, t in enumerate(body)):
            continue
        p = N.run_tokens(body, {}, {}, N.ConstResolver(idx), hooks)
        for name, line, bad, why in p.failed:
            print("  L%d %s bad=%s: %s" % (line, name, bad, lines[line-1].strip()[:100]))
            for idx2, vn, dl, ty in why[:6]:
                print("       arg%d %s (L%d, %s): %s" % (idx2, vn, dl, ty, lines[dl-1].strip()[:110] if dl > 0 else ""))
