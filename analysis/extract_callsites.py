"""Extracts the arguments of every string-decryptor call site of a class from
its decompiled source, so that the app's own decryptor can be called with them.

Usage: python extract_callsites.py <relative class path>
Prints JSON: {"class": ..., "decryptor": "name(param types)", "calls": [{"args": [..], "bytes": [..]|null}]}
"""
import json
import os
import re
import sys

base = r"C:\Users\user\Desktop\Upbit\decompile\sources"
rel = sys.argv[1]
text = open(os.path.join(base, rel), encoding="utf-8", errors="replace").read()
lines = text.split("\n")

m = None
for m in re.finditer(r"(?:private |public )?static void (\w+)\(([^)]*)\) \{", text):
    if "Object[]" in m.group(2):
        break
if m is None:
    sys.exit("no decryptor")
name = m.group(1)
params = [p.strip() for p in m.group(2).split(",")]
types = [p.split()[0] for p in params[:-1]]
last = params[-1].split()[1]


def decode_literal(lit):
    out, i = [], 0
    while i < len(lit):
        c = lit[i]
        if c != "\\":
            out.append(ord(c) & 255 if ord(c) <= 255 else 63)
            i += 1
            continue
        i += 1
        e = lit[i]
        if e == "u":
            while i < len(lit) and lit[i] == "u":
                i += 1
            out.append(int(lit[i:i + 4], 16) & 255)
            i += 4
        elif e in "01234567":
            j, v = i, 0
            while j < len(lit) and j < i + 3 and lit[j] in "01234567" and v * 8 + int(lit[j], 8) <= 255:
                v = v * 8 + int(lit[j], 8)
                j += 1
            out.append(v)
            i = j
        else:
            out.append({"n": 10, "t": 9, "r": 13, "b": 8, "f": 12}.get(e, ord(e) & 255))
            i += 1
    return out


def split_args(s):
    parts, depth, cur, i, in_str = [], 0, "", 0, False
    while i < len(s):
        c = s[i]
        if in_str:
            cur += c
            if c == "\\":
                cur += s[i + 1]
                i += 2
                continue
            if c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            cur += c
        elif c in "([{":
            depth += 1
            cur += c
        elif c in ")]}":
            depth -= 1
            cur += c
        elif c == "," and depth == 0:
            parts.append(cur.strip())
            cur = ""
        else:
            cur += c
        i += 1
    if cur.strip():
        parts.append(cur.strip())
    return parts


def scalar(expr):
    """A plain integer constant, allowing casts and simple +/- on constants."""
    e = re.sub(r"\((?:int|short|byte|char|long)\)", "", expr).strip()
    e = re.sub(r"\b\w+L\b", lambda mm: mm.group(0)[:-1], e)
    if e in ("true", "false"):
        return 1 if e == "true" else 0
    if re.fullmatch(r"-?\d+", e):
        return int(e)
    mm = re.fullmatch(r"(-?\d+)\s*([+-])\s*(-?\d+)", e)
    if mm:
        return int(mm.group(1)) + int(mm.group(3)) if mm.group(2) == "+" else int(mm.group(1)) - int(mm.group(3))
    return None


calls = []
for n, line in enumerate(lines):
    mm = re.search(r"(?<![\w.])" + re.escape(name) + r"\((.*)\);\s*$", line.strip()) if re.search(r"\b" + re.escape(name) + r"\(", line) else None
    if not mm or "static void" in line:
        continue
    args = split_args(mm.group(1))
    if len(args) != len(params):
        continue
    call = {"line": n + 1, "args": [], "bytes": None, "raw": mm.group(1)[:120]}
    ok = True
    for idx, (t, a) in enumerate(zip(types, args)):
        if t == "int[]":
            val = None
            for back in range(n - 1, max(0, n - 60), -1):
                f = re.search(r"int\[\]\s+" + re.escape(a) + r"\s*=\s*new int\[\]\s*\{([^}]*)\}", lines[back])
                if f:
                    try:
                        val = [int(x.strip()) for x in f.group(1).split(",")]
                    except ValueError:
                        val = None
                    break
                if re.search(r"\b" + re.escape(name) + r"\(", lines[back]):
                    break
            if val is None:
                # built element by element: iArr[0] = 12;
                vals = {}
                for back in range(n - 1, max(0, n - 60), -1):
                    g = re.search(re.escape(a) + r"\[(\d+)\]\s*=\s*(-?\d+)\s*;", lines[back])
                    if g:
                        vals[int(g.group(1))] = int(g.group(2))
                if vals:
                    val = [vals[i] for i in range(len(vals))]
            if val is None:
                ok = False
                break
            call["args"].append(val)
        elif t == "byte[]":
            data = None
            for back in range(n - 1, max(0, n - 60), -1):
                f = re.search(r"byte\[\]\s+" + re.escape(a) + r"\s*=\s*new byte\[(\d+)\]", lines[back])
                if f:
                    size = int(f.group(1))
                    data = [0] * size
                    for k in range(back, n):
                        g = re.search(r"arraycopy\(\"((?:[^\"\\]|\\.)*)\",\s*0,\s*" + re.escape(a) + r"\s*,\s*0,\s*(\d+)\)", lines[k])
                        if g:
                            data = decode_literal(g.group(1))[:size]
                            if len(data) < size:
                                data = data + [0] * (size - len(data))
                        h = re.search(re.escape(a) + r"\[(\d+)\]\s*=\s*(-?\d+)\s*;", lines[k])
                        if h:
                            data[int(h.group(1))] = int(h.group(2)) & 255
                    break
            if data is None:
                ok = False
                break
            call["bytes"] = data
            call["args"].append(None)
        else:
            v = scalar(a)
            if v is None:
                ok = False
                break
            call["args"].append(v)
    if ok:
        calls.append(call)

print(json.dumps({"class": rel, "decryptor": "%s(%s)" % (name, ", ".join(types)), "calls": calls,
                  "unparsed": sum(1 for l in lines if re.search(r"\b" + re.escape(name) + r"\(", l) and "static void" not in l) - len(calls)}))
