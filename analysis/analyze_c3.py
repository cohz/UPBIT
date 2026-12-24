"""Fits the keystream KS(k) (low 16 bits of c) from the captured probes and
tests how it depends on k, the key and the seed."""
import json, sys
M = (1 << 64) - 1
SEED = 3442968067176279293
KEY = 35578
rows = {}
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    o = json.loads(line)
    if o.get("type") == "csamples":
        for r in o["rows"]:
            tag, x, k, key, seed, res = r.split("\t")
            rows[(tag, int(x), int(k), int(seed), int(key))] = int(res) & M
x0 = 0xA79B ^ 0x2D02
v = {k: rows[("ksweep", x0, k, SEED, KEY)] for k in range(64) if ("ksweep", x0, k, SEED, KEY) in rows}
print("seed = %#x  key = %#x  x0 = %#x" % (SEED, KEY, x0))
print("c(x0,0) =", hex(v[0]), " x0^key^c =", hex(x0 ^ KEY ^ v[0]))
# low 16 bits: linear in x?  c(x ^ d, 0) ^ c(x, 0) == d ?
lin = all(rows[("x^bit", x0 ^ (1 << j), 0, SEED, KEY)] == (v[0] ^ (1 << j)) for j in range(16))
print("xor-linear in x at k=0:", lin)
# affine in k for k>=1 ?
diffs = {(v[k + 1] - v[k]) & M for k in range(1, 63)}
print("distinct v(k+1)-v(k) for k>=1:", [hex(d) for d in diffs])
D = diffs.pop()
print("D = %#x  signed %d" % (D, D - (1 << 64) if D >> 63 else D))
print("D * 2 = %#x,  seed*?  seed = %#x" % ((D * 2) & M, SEED))
print("D / 0x10000-ish: D >> 16 = %#x" % (D >> 16))
print("D mod 2^16 = %#x" % (D & 0xFFFF))
# keystream under the hypothesis low16(c(x,k)) == x ^ KS(k)
ks = {k: ((v[k] & 0xFFFF) ^ x0) for k in v}
print("KS(0) = %#x  = key ^ %#x ?" % (ks[0], ks[0] ^ KEY))
step = {(ks[k + 1] - ks[k]) & 0xFFFF for k in range(1, 63)}
print("KS steps for k>=1:", [hex(s) for s in step])
print("KS(1)-KS(0) = %#x" % ((ks[1] - ks[0]) & 0xFFFF))
for k in range(0, 8):
    print("  KS(%d) = %#06x  hi(%d) = %#x" % (k, ks[k], k, v[k] >> 16))
# does the same hold for the real call site? site rows: x_i = a(T_i), result r_i
site = [(kk[1], kk[2], rows[kk]) for kk in rows if kk[0] == "site"]
ok = True
for x, k, r in site:
    if (r & 0xFFFF) != ((x ^ ks[k]) & 0xFFFF) if k in ks else True:
        ok = False
print("site rows consistent with KS(k) from ksweep:", ok)
# hi part independent of x?
print("hi(k=1) for x0 and x1:", hex(v[1] >> 16), hex(site[1][2] >> 16) if len(site) > 1 else None)
# how does hi/keystream depend on the key? (k = 0 only)
for j in range(6):
    r = rows[("key^bit", x0, 0, SEED, KEY ^ (1 << j))]
    print("key^%d: xor base = %#x" % (j, r ^ v[0]))
