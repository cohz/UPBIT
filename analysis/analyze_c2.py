"""Studies how c() depends on each of its inputs."""
import json, sys
M = (1 << 64) - 1
rows = {}
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    o = json.loads(line)
    if o.get("type") == "csamples":
        for r in o["rows"]:
            tag, x, k, key, seed, res = r.split("\t")
            rows[(tag, int(x), int(k), int(seed), int(key))] = int(res) & M
def get(tag, x, k, seed, key):
    return rows.get((tag, x, k, seed, key))
seed = 3442968067176279293; key = 35578; x0 = 0xA79B ^ 0x2D02
base = get("site", x0, 0, seed, key)
print("c(x0,0) =", hex(base))
print("--- ksweep (high 48 bits, low 16 bits)")
prev = None
for k in range(64):
    v = get("ksweep", x0, k, seed, key)
    if v is None: continue
    hi, lo = v >> 16, v & 0xFFFF
    d = "" if prev is None else "hi diff %+d  xor %x" % (hi - prev[0], hi ^ prev[1])
    print(k, hex(hi), hex(lo), d)
    prev = (hi, hi)
print("--- x^bit at k=0 (xor difference vs base)")
for j in range(16):
    v = get("x^bit", x0 ^ (1 << j), 0, seed, key)
    if v is None: continue
    print(j, hex(v), "xor base:", hex(v ^ base), " low16 xor:", hex((v ^ base) & 0xFFFF), "sub:", v - base)
print("--- k^bit at x0, key")
for j in range(16):
    v = get("k^bit", x0, 1 ^ (1 << j), seed, key)
    b1 = get("ksweep", x0, 1, seed, key)
    if v is None: continue
    print(j, hex(v), "xor c(k=1):", hex(v ^ b1))
print("--- key")
for d in range(-2, 3):
    v = get("key+d", x0, 0, seed, key + d)
    if v is None: continue
    print("key%+d" % d, hex(v), "xor base:", hex(v ^ base))
for j in range(16):
    v = get("key^bit", x0, 0, seed, key ^ (1 << j))
    if v is None: continue
    print("key^%d" % j, hex(v), "xor base:", hex(v ^ base))
print("--- seed")
for j in (0, 1, 7, 8, 15, 16, 31, 32, 47, 48, 63):
    v = get("seed^bit", x0, 0, seed ^ (1 << j), key)
    if v is None: continue
    print("seed^%d" % j, hex(v), "xor base:", hex(v ^ base))
for d in (-1, 1):
    v = get("seed+d", x0, 0, seed + d, key)
    if v is None: continue
    print("seed%+d" % d, hex(v), "xor base:", hex(v ^ base))
