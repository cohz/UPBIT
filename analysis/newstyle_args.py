"""Computes the arguments of the string-decryptor call sites of classes that
use the new decryptor layout: arguments are read from static byte[] tables or
built as literal arrays just before the call, in ordinary or register form.

Usage: python newstyle_args.py <out.json> <relative class path> [...]
Writes JSON: [{"class": ..., "decryptors": [{"name", "types"}], "calls": [{"method", "line", "args"}]}]
"""
import json
import os
import re
import sys

base = r"C:\Users\user\Desktop\Upbit\decompile\sources"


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


def to_sbyte(v):
    v &= 255
    return v - 256 if v >= 128 else v


def to_sshort(v):
    v &= 65535
    return v - 65536 if v >= 32768 else v


def to_byte(v):
    return to_sbyte(v)


def to_short(v):
    return to_sshort(v)


def to_char(v):
    return v & 65535


def to_int(v):
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v >= 0x80000000 else v


CAST = re.compile(r"\((byte|short|char|int)\)")
FUNCS = {"to_byte": to_byte, "to_short": to_short, "to_char": to_char, "to_int": to_int}


def eval_plain(expr, env):
    e = expr.strip()
    e = e.replace("&&", " and ").replace("||", " or ")
    e = re.sub(r"\btrue\b", "1", e)
    e = re.sub(r"\bfalse\b", "0", e)
    e = re.sub(r"(?<![<>!=])=(?!=)", "==", e)
    try:
        v = eval(e, {"__builtins__": {}}, dict(env))
        if isinstance(v, bool):
            return int(v)
        return int(v)
    except Exception:
        return None


def eval_casts(expr, env):
    """Evaluates an expression containing Java casts."""
    s = expr.strip()
    for _ in range(8):
        m = CAST.search(s)
        if not m:
            break
        j = m.end()
        while j < len(s) and s[j] == " ":
            j += 1
        if j < len(s) and s[j] == "(":
            depth, k = 0, j
            while k < len(s):
                if s[k] == "(":
                    depth += 1
                elif s[k] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                k += 1
            operand = s[j + 1:k]
            end = k + 1
            val = eval_casts(operand, env)
        else:
            mm = re.match(r"-?[\w$]+(?:\[[^\]]*\])?(?:\.[\w$]+)?", s[j:])
            if not mm:
                return None
            operand = mm.group(0)
            end = j + len(operand)
            val = eval_plain(operand, env)
            if val is None:
                val = eval_casts(operand, env)
        if val is None:
            return None
        s = s[:m.start()] + str(FUNCS["to_" + m.group(1)](val)) + s[end:]
    return eval_plain(s, env)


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


def parse_class(rel):
    text = open(os.path.join(base, rel), encoding="utf-8", errors="replace").read()
    lines = text.split("\n")
    decryptors = []
    for m in re.finditer(r"(?:private |public )?static (?:void|Object|String)\s+(\w+)\(([^)]*)\) \{", text):
        if "Object[]" in m.group(2):
            params = [p.strip() for p in m.group(2).split(",")]
            decryptors.append((m.group(1), [p.split()[0] for p in params[:-1]]))
    if not decryptors:
        return None

    # literal byte[]/int[] tables and aliases
    tables = {}
    for mm in re.finditer(r"(\w+)\s*=\s*new (byte|short|int|char)\[\]\s*\{([^}]*)\}", text):
        try:
            vals = [int(x.strip()) for x in mm.group(3).split(",")]
            tables[mm.group(1)] = [to_sbyte(v) for v in vals] if mm.group(2) == "byte" else vals
        except ValueError:
            pass
    for mm in re.finditer(r"(\w+)\s*=\s*new byte\[(\d+)\]", text):
        size = int(mm.group(2))
        seg = text[mm.end():mm.end() + 6000]
        g = re.search(r"arraycopy\(\"((?:[^\"\\]|\\.)*)\"(?:\.getBytes\(\"[^\"]*\"\))?\s*,\s*0,\s*" + re.escape(mm.group(1)) + r"\s*,\s*0,\s*(\d+)\)", seg)
        if g:
            data = decode_literal(g.group(1))[:size]
            tables.setdefault(mm.group(1), [to_sbyte(b) for b in data] + [0] * (size - len(data)))
    for _ in range(3):
        for mm in re.finditer(r"^\s*(\w+)\s*=\s*(\w+)\s*;", text, re.M):
            if mm.group(1) not in tables and mm.group(2) in tables:
                tables[mm.group(1)] = tables[mm.group(2)]

    # static scalar fields set to integer literals
    scalars = {}
    for mm in re.finditer(r"^\s*(\w+)\s*=\s*(-?\d+)\s*;", text, re.M):
        scalars[mm.group(1)] = int(mm.group(2))

    names = {d[0] for d in decryptors}
    calls = []
    env = dict(scalars)
    for n, raw in enumerate(lines):
        s = raw.strip()
        if not s or s.startswith("//") or s.startswith("*") or s.startswith("/*"):
            continue
        if s.startswith("Object[]") or s.startswith("String[]") or s.startswith("Throwable "):
            continue
        # arraycopy of a literal into a local byte[]
        mm = re.match(r"System\.arraycopy\(\"((?:[^\"\\]|\\.)*)\"(?:\.getBytes\(\"[^\"]*\"\))?\s*,\s*0,\s*(\w+)\s*,\s*0,\s*(\d+)\)\s*;", s)
        if mm and isinstance(env.get(mm.group(2)), list):
            data = [to_sbyte(b) for b in decode_literal(mm.group(1))[:int(mm.group(3))]]
            env[mm.group(2)][:len(data)] = data
            continue
        # element assignment
        mm = re.match(r"(\w+)\[(\w+)\]\s*=\s*(.+);$", s)
        if mm and isinstance(env.get(mm.group(1)), list):
            idx = int(mm.group(2)) if mm.group(2).isdigit() else env.get(mm.group(2))
            if isinstance(idx, int) and 0 <= idx < len(env[mm.group(1)]):
                v = eval_casts(mm.group(3), env)
                if v is not None:
                    env[mm.group(1)][idx] = v
            continue
        # decryptor call
        cm = re.match(r"(?:(\w+)\.)?(\w+)\((.*)\)\s*;$", s)
        if cm and cm.group(2) in names and "static" not in s:
            types = next(t for nm, t in decryptors if nm == cm.group(2))
            args = split_args(cm.group(3))
            if len(args) != len(types) + 1:
                continue
            vals, ok = [], True
            for t, a in zip(types, args):
                if a == "null":
                    vals.append(None)
                elif isinstance(env.get(a), list):
                    vals.append(list(env[a]))
                elif a in env:
                    vals.append(env[a])
                elif a in tables:
                    vals.append(list(tables[a]))
                else:
                    v = eval_casts(a, env)
                    if v is None:
                        ok = False
                        break
                    vals.append(v)
            if ok:
                calls.append({"method": cm.group(2), "line": n + 1, "args": vals})
            continue
        # assignment (typed or register form)
        mm = re.match(r"(?:(?:final )?(?:int|byte|short|char|long|boolean|int\[\]|byte\[\]|short\[\]|char\[\])\s+)?(\w+)\s*=\s*(.+);$", s)
        if not mm:
            continue
        name, expr = mm.group(1), mm.group(2).strip()
        if expr.startswith("new "):
            am = re.match(r"new (byte|short|int|char)\[\]\s*\{([^}]*)\}$", expr)
            if am:
                try:
                    vals = [int(x.strip()) for x in am.group(2).split(",")]
                    env[name] = [to_sbyte(v) for v in vals] if am.group(1) == "byte" else vals
                except ValueError:
                    pass
                continue
            bm = re.match(r"new byte\[(\d+)\]$", expr)
            if bm:
                env[name] = [0] * int(bm.group(1))
            continue
        if expr in env:
            env[name] = env[expr] if not isinstance(env[expr], list) else list(env[expr])
            continue
        if expr in tables:
            env[name] = list(tables[expr])
            continue
        im = re.match(r"^(\w+)\[(\w+)\]$", expr)
        if im and isinstance(env.get(im.group(1)), list):
            idx = int(im.group(2)) if im.group(2).isdigit() else env.get(im.group(2))
            if isinstance(idx, int) and 0 <= idx < len(env[im.group(1)]):
                env[name] = env[im.group(1)][idx]
            continue
        v = eval_casts(expr, env)
        if v is None and name in scalars:
            v = None
        if v is not None:
            env[name] = v
    # scalar fields are used by name inside expressions
    if scalars:
        for c in calls:
            pass
    return {"class": rel, "decryptors": [{"name": a, "types": b} for a, b in decryptors], "calls": calls}


def main():
    out_path = sys.argv[1]
    result = []
    for rel in sys.argv[2:]:
        info = parse_class(rel)
        if info is None:
            print("no decryptor in", rel)
            continue
        print("%-46s %-56s calls %3d" % (rel.split("\\")[-1][:46], ",".join(d["name"] + "(" + ",".join(d["types"]) + ")" for d in info["decryptors"])[:56], len(info["calls"])))
        for c in info["calls"][:3]:
            print("      ", c["method"], [a if not isinstance(a, list) else ("[%d]%s" % (len(a), a[:6])) for a in c["args"]])
        result.append(info)
    json.dump(result, open(out_path, "w", encoding="utf-8"))


if __name__ == "__main__":
    main()
