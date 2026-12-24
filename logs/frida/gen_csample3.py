"""Writes csample3.js: probes c(long, long, long, int) for the seeds of several
encrypted classes (KrUrls, j.eaN7, ChartTracker, j.a44v), to see how the
keystream depends on the seed."""
import json

SEEDS = [("krurls", 3442968067176279293), ("ean7", 3705833587208924037),
         ("chart", -8968659114996611683), ("a44v", 1031605253868035105)]
KEY = 35578
X0 = 0xA79B ^ 0x2D02


def signed(v):
    v &= (1 << 64) - 1
    return v - (1 << 64) if v >> 63 else v


rows = []
for name, seed in SEEDS:
    for k in range(64):
        rows.append([name, str(X0), str(k), str(seed), KEY])
# variations for one other seed
seed = SEEDS[1][1]
for tag, x in (("x^1", X0 ^ 1), ("x^2", X0 ^ 2), ("x^100", X0 ^ 256), ("x=0", 0), ("x=1", 1)):
    for k in (0, 1, 2):
        rows.append([tag, str(x), str(k), str(seed), KEY])
for tag, key in (("key+1", KEY + 1), ("key^1", KEY ^ 1), ("key^2", KEY ^ 2), ("key^100", KEY ^ 256), ("key=0", 0), ("key=1", 1)):
    for k in (0, 1, 2):
        rows.append([tag, str(X0), str(k), str(seed), key])
template = open("csample2.js.template", encoding="utf-8").read()
open("csample3.js", "w", encoding="utf-8", newline="\n").write(template.replace("__INPUTS__", json.dumps(rows)))
print(len(rows), "probes")
