"""Shows the captured c() probes with hex values and checks the simplest
algebraic structures against them."""
import json, sys
M = (1 << 64) - 1
rows = []
err = ""
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    o = json.loads(line)
    if o.get("type") == "csamples":
        for r in o["rows"]:
            tag, x, k, key, seed, res = r.split("\t")
            rows.append((tag, int(x), int(k), int(seed), int(key), int(res)))
    elif o.get("type") == "info" and "sample" in o.get("text", ""):
        err = o["text"]
print(len(rows), "rows;", err[:160])
print("--- site rows (expected plaintext 'api.upbit.com')")
for tag, x, k, seed, key, res in rows:
    if tag == "site":
        print(k, hex(x), hex(res & 0xFFFF), chr(res & 0xFFFF) if 32 <= (res & 0xFFFF) < 127 else ".", hex(res & M))
