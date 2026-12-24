"""Computes the arguments of every string-decryptor call of a decompiled class
by interpreting the method bodies with the Java interpreter
(java_eval / java_parser / java_evaluator / java_exec).

A decryptor is a method whose last parameter is Object[]; the interpreter
records each call to it whose scalar and array arguments are all known.

process(rel) -> {"class", "decryptors": [{"name", "types", "line"}],
                 "calls": [{"name", "line", "args"}], "failed": [...], "errors": n}
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import java_eval as E
from java_exec import Java

BASE = r"C:\Users\user\Desktop\Upbit\decompile\sources"
MODS = {"public", "private", "protected", "static", "final", "transient", "volatile", "abstract", "native",
        "synchronized", "strictfp", "default"}
CONTROL = {"if", "for", "while", "switch", "catch", "synchronized", "try", "return", "new", "else", "do", "throw",
           "assert"}
PRIM_PKG = {"java.lang.String": "String", "java.lang.Object": "Object", "java.lang.Integer": "Integer",
            "java.lang.Long": "Long", "java.lang.Boolean": "Boolean"}


def param_types(tokens):
    """Parameter type names (without parameter names) of a parameter list."""
    parts, cur, depth = [], [], 0
    for kd, x, _ in tokens:
        if kd == "op" and x in "([<":
            depth += 1
        elif kd == "op" and x in ")]>":
            depth -= 1
        if kd == "op" and x == "," and depth == 0:
            parts.append(cur)
            cur = []
            continue
        cur.append((kd, x))
    if cur:
        parts.append(cur)
    out = []
    for p in parts:
        p = [t for t in p if not (t[0] == "id" and t[1] == "final")]
        if not p:
            continue
        # the last identifier is the parameter name unless the type is an array
        if p[-1][0] == "id":
            p = p[:-1]
        name, dims, i, n = "", 0, 0, len(p)
        gen = 0
        while i < n:
            kd, x = p[i]
            if kd == "op" and x == "<":
                gen += 1
            elif kd == "op" and x in (">",):
                gen -= 1
            elif kd == "op" and x == ">>":
                gen -= 2
            elif kd == "op" and x == "[":
                dims += 1
            elif kd == "id" and gen == 0:
                name += x
            i += 1
        name = PRIM_PKG.get(name, name.split(".")[-1]) if name else "?"
        out.append(name + "[]" * dims)
    return out


def matching_open(toks, close):
    """Index of the '(' matching the ')' at the given index."""
    depth = 0
    i = close
    while i >= 0:
        kd, x, _ = toks[i]
        if kd == "op":
            if x == ")":
                depth += 1
            elif x == "(":
                depth -= 1
                if depth == 0:
                    return i
        i -= 1
    return -1


def close_index(toks, open_idx):
    """Index of the bracket closing the one at open_idx."""
    want = {"(": ")", "{": "}", "[": "]"}[toks[open_idx][1]]
    depth = 0
    for i in range(open_idx, len(toks)):
        kd, x, _ = toks[i]
        if kd != "op":
            continue
        if x in "([{":
            depth += 1
        elif x in ")]}":
            depth -= 1
            if depth == 0:
                return i
    return len(toks)


def plain(v):
    if isinstance(v, E.Num):
        return v.v
    if isinstance(v, bool):
        return 1 if v else 0
    if isinstance(v, E.Arr):
        return [x.v for x in v.a]
    return None


def known(v):
    if v is None:
        return True
    if isinstance(v, E.Num):
        return True
    if isinstance(v, bool):
        return True
    if isinstance(v, E.Arr):
        return all(isinstance(x, E.Num) for x in v.a)
    return False


class ConstResolver(object):
    """OtherClass.STATIC_FINAL read from the other decompiled class."""

    FIELD = re.compile(r"(?m)^[ \t]*(?:(?:public|private|protected|static|final)\s+)+([\w.$]+(?:<[^=\n]*?>)?(?:\[\])*)\s+(\w+)\s*=\s*([^;\n]+);")

    def __init__(self, index):
        self.index = index
        self.cache = {}
        self.depth = 0

    def class_field(self, cls, field):
        key = (cls, field)
        if key in self.cache:
            return self.cache[key]
        v = E.UNK
        path = self.index.get(cls.split(".")[-1])
        if path and self.depth < 4:
            try:
                v = self._read(path, field)
            except Exception:
                v = E.UNK
        self.cache[key] = v
        return v

    def _read(self, path, field):
        text = open(path, encoding="utf-8", errors="replace").read()
        m = None
        for m in self.FIELD.finditer(text):
            if m.group(2) == field:
                break
            m = None
        if m is None or "static" not in m.group(0):
            return E.UNK
        self.depth += 1
        try:
            p = Java(E.tokenize(m.group(3)), resolver=self)
            v = p.eval(p.expr(), {})
        finally:
            self.depth -= 1
        return E.UNK if isinstance(v, (E.Bounded,)) or v is E.UNK or isinstance(v, E.Arr) else v


def run_tokens(toks, env, statics, resolver, hooks):
    p = Java(toks, statics=statics, resolver=resolver, hooks=hooks)
    while not p.eof():
        save = p.i
        try:
            p.statement(env, True)
        except (E.Exit, E.JavaThrow, RecursionError):
            break
        except Exception:
            p.errors.append((p.peek()[2], "internal"))
            p.i = save
            try:
                p.skip_statement()
            except Exception:
                break
    return p


def process(rel, text=None, index=None):
    path = os.path.join(BASE, rel)
    if text is None:
        text = open(path, encoding="utf-8", errors="replace").read()
    if "Object[]" not in text:
        return None
    try:
        toks = E.tokenize(text)
    except E.TokenError:
        return None
    n = len(toks)
    resolver = ConstResolver(index) if index is not None else None

    # ---- methods: ')' '{' with a declaration-like header before the '('
    methods = []
    for j in range(1, n - 1):
        if toks[j][0] == "op" and toks[j][1] == "{" and toks[j - 1][0] == "op" and toks[j - 1][1] == ")":
            k = matching_open(toks, j - 1)
            if k <= 0:
                continue
            name_tok = toks[k - 1]
            if name_tok[0] != "id" or name_tok[1] in CONTROL:
                continue
            if k >= 2 and toks[k - 2][0] == "id" and toks[k - 2][1] == "new":
                continue
            start = k - 2
            while start > 0:
                kd, x, _ = toks[start]
                if kd == "op" and x in (";", "{", "}"):
                    break
                start -= 1
            header = [t for t in toks[start + 1:k - 1]]
            static = any(t[0] == "id" and t[1] == "static" for t in header)
            types = param_types(toks[k + 1:j - 1])
            end = close_index(toks, j)
            methods.append({"name": name_tok[1], "static": static, "types": types, "body": (j + 1, end),
                            "line": name_tok[2], "depth": sum(1 for t in toks[:k] if t[0] == "op" and t[1] in "([{")
                            - sum(1 for t in toks[:k] if t[0] == "op" and t[1] in ")]}")})

    decryptors = {}
    for m in methods:
        if m["static"] and m["types"] and m["types"][-1] == "Object[]":
            decryptors.setdefault(m["name"], m["types"][:-1])
    if not decryptors:
        return None
    hooks = {name: types for name, types in decryptors.items()}
    statics = {}
    finals = set()

    # ---- class level members of the first top level type
    first = next((i for i, t in enumerate(toks) if t[0] == "op" and t[1] == "{"), None)
    if first is not None:
        depth, i, chunk_start = 1, first + 1, first + 1
        while i < n and depth > 0:
            kd, x, _ = toks[i]
            if kd == "op" and x == "{":
                if depth == 1:
                    chunk = toks[chunk_start:i]
                    has_eq = any(t[0] == "op" and t[1] == "=" for t in chunk)
                    if not has_eq:
                        end = close_index(toks, i)
                        mods = [t[1] for t in chunk if t[0] == "id" and t[1] in MODS]
                        is_method = any(t[0] == "op" and t[1] == ")" for t in chunk)
                        words = [t[1] for t in chunk if t[0] == "id"]
                        if not is_method and "static" in mods and not any(w in ("class", "interface", "enum") for w in words):
                            run_tokens(toks[i + 1:end], statics, statics, resolver, hooks)
                            # counters and seeds written in static blocks change at run time:
                            # only the encrypted tables they build stay known
                            for k2 in [k2 for k2, v2 in statics.items() if not isinstance(v2, E.Arr)]:
                                if k2 not in finals:
                                    del statics[k2]
                        i = chunk_start = end + 1
                        continue
                    # initializer braces: part of the field initializer
                    i = close_index(toks, i) + 1
                    continue
                i = close_index(toks, i) + 1
                continue
            if kd == "op" and x in "([":
                i = close_index(toks, i) + 1
                continue
            if kd == "op" and x == "}":
                depth -= 1
                i += 1
                chunk_start = i
                continue
            if kd == "op" and x == ";" and depth == 1:
                chunk = toks[chunk_start:i]
                eq = next((q for q, t in enumerate(chunk) if t[0] == "op" and t[1] == "="), None)
                if eq is not None and eq >= 2:
                    mods = [t[1] for t in chunk[:eq] if t[0] == "id" and t[1] in MODS]
                    name = chunk[eq - 1][1]
                    if "static" in mods and chunk[eq - 1][0] == "id":
                        try:
                            p = Java(chunk[eq + 1:], statics=statics, resolver=resolver)
                            v = p.eval(p.expr(), statics)
                        except Exception:
                            v = E.UNK
                        if known(v):
                            statics[name] = v
                            if "final" in mods:
                                finals.add(name)
                i += 1
                chunk_start = i
                continue
            i += 1

    # ---- methods that call a decryptor
    calls, failed, errors = [], [], 0
    for m in methods:
        lo, hi = m["body"]
        body = toks[lo:hi]
        if not any(t[0] == "id" and t[1] in decryptors and q + 1 < len(body) and body[q + 1][0] == "op"
                   and body[q + 1][1] == "(" for q, t in enumerate(body)):
            continue
        p = run_tokens(body, {}, statics, resolver, hooks)
        errors += len(p.errors)
        for name, line, vals in p.calls:
            if all(known(v) for v in vals):
                calls.append({"name": name, "line": line, "args": [plain(v) for v in vals]})
        failed.extend(p.failed)
    return {
        "class": rel,
        "decryptors": [{"name": k, "types": v} for k, v in decryptors.items()],
        "calls": calls,
        "failed": len(failed),
        "errors": errors,
    }


def build_index():
    index = {}
    for root, _, names in os.walk(BASE):
        for nm in names:
            if nm.endswith(".java"):
                index.setdefault(nm[:-5], os.path.join(root, nm))
    return index


def _work(rel):
    import time
    t0 = time.time()
    try:
        r = process(rel, index=INDEX)
    except Exception as e:
        r = {"class": rel, "error": repr(e)[:200]}
    if r is not None:
        r["secs"] = round(time.time() - t0, 2)
    import java_evaluator as EV
    new = EV.CONST_USED - EV.CONST_REPORTED
    EV.CONST_REPORTED |= new
    if r is not None and new:
        r["used"] = sorted(new)
    return r


INDEX = {}


def _init(index_path):
    global INDEX
    INDEX = json.load(open(index_path, encoding="utf-8"))


def main():
    inv = os.path.join(HERE, "newstyle_inventory.tsv")
    rels = [l.split("\t")[0] for l in open(inv, encoding="utf-8").read().split("\n")[1:] if l.strip()]
    extra = [l.strip() for l in open(os.path.join(HERE, "standard_classes.txt"), encoding="utf-8") if l.strip()] \
        if os.path.exists(os.path.join(HERE, "standard_classes.txt")) else []
    ipath = os.path.join(HERE, "class_index.json")
    if not os.path.exists(ipath):
        json.dump(build_index(), open(ipath, "w", encoding="utf-8"))
    out_path = os.path.join(HERE, "callsites", "all_calls.json")
    import time
    started = time.time()
    index = json.load(open(ipath, encoding="utf-8"))
    from multiprocessing import Pool
    results = []
    used = set()
    done = [0]
    with Pool(10, initializer=_init, initargs=(ipath,)) as pool:
        for r in pool.imap_unordered(_work, rels + extra, chunksize=4):
            done[0] += 1
            if r is not None:
                results.append(r)
                used.update(r.pop("used", ()))
            if done[0] % 200 == 0:
                print("progress", done[0], "of", len(rels) + len(extra), "%.0fs" % (time.time() - started), flush=True)
    results.sort(key=lambda r: r["class"])
    json.dump(results, open(out_path, "w", encoding="utf-8"), ensure_ascii=False)
    ok = sum(len(r.get("calls", [])) for r in results)
    print("classes %d, with calls %d, calls %d, failed %d, errors %d" % (
        len(results), sum(1 for r in results if r.get("calls")), ok,
        sum(r.get("failed", 0) for r in results), sum(r.get("errors", 0) for r in results)))
    json.dump(sorted(used), open(os.path.join(HERE, "callsites", "const_used.json"), "w"), indent=1)
    print("constants consulted:", len(used))
    slow = sorted(results, key=lambda r: -r.get("secs", 0))[:12]
    print("slowest:", [(r["class"][-40:], r.get("secs")) for r in slow])


if __name__ == "__main__":
    main()
