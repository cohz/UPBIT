"""Writes csample2.js: probes the hidden c(long, long, long, int) around the
first call site of KrUrls (key 35578, plaintext "api.upbit.com"). All 64-bit
inputs are precomputed here as decimal strings, because Int64 arithmetic was
not available in the agent's JavaScript runtime."""
import json

SEED = 3442968067176279293
KEY = 35578
CIPHER = [0xA79B, 0xA664, 0xA47E, 0xA22B, 0xA071, 0xAE73, 0xAC60, 0xAA68, 0xA874, 0xB621, 0xB46D, 0xB262, 0xB061]


def a(t):
    return t ^ 0x2D02


rows = []
for i, t in enumerate(CIPHER):
    rows.append(("site", a(t), i, SEED, KEY))
x0 = a(CIPHER[0])
for k in range(64):
    rows.append(("ksweep", x0, k, SEED, KEY))
for j in range(16):
    rows.append(("x^bit", x0 ^ (1 << j), 0, SEED, KEY))
for d in range(-2, 3):
    rows.append(("x+d", x0 + d, 0, SEED, KEY))
for j in range(16):
    rows.append(("k^bit", x0, 1 ^ (1 << j), SEED, KEY))
for d in range(-2, 3):
    rows.append(("key+d", x0, 0, SEED, KEY + d))
for j in range(16):
    rows.append(("key^bit", x0, 0, SEED, KEY ^ (1 << j)))
for key in (0, 1, 0xFFFF, 0x1234):
    rows.append(("key=", x0, 0, SEED, key))
for j in (0, 1, 7, 8, 15, 16, 31, 32, 47, 48, 63):
    rows.append(("seed^bit", x0, 0, SEED ^ (1 << j), KEY))
for d in (-1, 1):
    rows.append(("seed+d", x0, 0, SEED + d, KEY))
for seed in (0, 1, 0x2D02):
    rows.append(("seed=", x0, 0, seed, KEY))
for x in (0, 1, 2, 0xFFFF, 0x2D02):
    rows.append(("x=", x, 0, SEED, KEY))
# Two-input combinations show whether the inputs act separately.
for k in (0, 1, 2):
    for key in (KEY, KEY + 1, KEY ^ 1, 0):
        rows.append(("combo", x0, k, SEED, key))
for k in (0, 1, 2):
    rows.append(("combo-x1", x0 ^ 1, k, SEED, KEY))
    rows.append(("combo-x2", x0 ^ 2, k, SEED, KEY))
for i, t in enumerate(CIPHER):
    for k in (0, 1):
        rows.append(("site-k%d" % k, a(t), k, SEED, KEY))
inputs = [[tag, str(x), str(k), str(s), key] for tag, x, k, s, key in rows]

template = open("csample2.js.template", encoding="utf-8").read()
open("csample2.js", "w", encoding="utf-8", newline="\n").write(template.replace("__INPUTS__", json.dumps(inputs)))
print(len(inputs), "probes")
