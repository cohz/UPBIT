import json, time, os, sys
import newstyle_args2 as N
idx = json.load(open("class_index.json", encoding="utf-8"))
S = os.sep
rels = [S.join(["j", c + ".java"]) for c in sys.argv[1:]] or [S.join(["j", c + ".java"]) for c in ("Nyp", "BQNX", "XeY1", "u2y0", "zvXO", "a40L")] + [
        S.join(["com", "dunamu", "exchange", "network", "rest", "get", "GetOrdersActive.java"]),
        S.join(["androidx", "appcompat", "widget", "SearchView.java"])]
for rel in rels:
    t1 = time.time()
    r = N.process(rel, index=idx)
    if r is None:
        print(rel, "-> no decryptor"); continue
    print("==", rel, [(d["name"], d["types"]) for d in r["decryptors"]], "calls", len(r["calls"]), "failed", r["failed"], "errors", r["errors"], "%.2fs" % (time.time() - t1))
    for c in r["calls"][:14]:
        print("   ", c["line"], c["name"], [a if not isinstance(a, list) else ("[%d] %s" % (len(a), [hex(x) if x > 127 else x for x in a[:8]])) for a in c["args"]])
