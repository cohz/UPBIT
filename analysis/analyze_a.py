"""Prints the sampled values of the hidden a(int) function in hex."""
import json, sys
rows = None
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    o = json.loads(line)
    if o.get("type") == "atable":
        rows = [r.split("\t") for r in o["rows"]]
vals = {int(t): int(v) for t, v in rows}
ts = sorted(vals)
print("count", len(ts), "min", ts[0], "max", ts[-1])
def show(t):
    v = vals.get(t)
    print("a(%#x) = %s %s" % (t, hex(v) if v is not None else None, v))
for t in list(range(0, 12)) + [0xFF, 0x100, 0x101, 0x1FF, 0x200, 0x201, 0x2FF, 0x300, 0x1000, 0x1001, 0x1234, 0x8000, 0x8001, 0xABCD, 0xFFFE, 0xFFFF]:
    if t in vals: show(t)
    else:
        near = min(ts, key=lambda x: abs(x - t))
        show(near)
