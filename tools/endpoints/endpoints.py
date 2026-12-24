"""Builds the endpoint table of every REST request class: HTTP method, host, path, query parameters.

Usage: python endpoints.py
Reads the decompiled sources, req_map.tsv, callsites/all_strings.tsv and decrypted_urls.tsv;
writes callsites/endpoints.tsv (one row per request class).

A path or query value followed by '*' was not decrypted at its own call site: the nearest
unused decrypted string of the same class was taken instead.
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = r"C:\Users\user\Desktop\Upbit\decompile\sources"
OUT = os.path.join(HERE, "callsites", "endpoints.tsv")

# server id -> (url builder class, service label, production host); from j.QF2f and decrypted_urls.tsv
SERVERS = {
    0: ("EBKo", "CommonType.None", "?"),
    1: ("S1ER", "Upbit", "ccx.upbit.com"), 2: ("n3P", "Quotation", "crix-api-cdn.upbit.com"),
    3: ("Nyp", "ApiManager", "api-manager.upbit.com"), 4: ("kzLB", "Push v2", "push-api.upbit.com"),
    5: ("NrsN", "Master", "crix-static.upbit.com"), 6: ("llzo", "Cs v1", "cs-hc.upbit.com"),
    7: ("S1ER", "Upbit", "ccx.upbit.com"), 10: ("pQ6I", "Panda", "panda.upbit.com"),
    11: ("llzo", "Cs v2", "cs-hc.upbit.com"), 12: ("ZK1J", "NFT", "nx.upbit.com"),
    13: ("AC", "OAuth v1", "accounts.upbit.com"), 15: ("DtPZ", "UpbitLogin v1", "ccx.upbit.com"),
    16: ("bd1g", "Upbit preview", "ccx.upbit.com"), 17: ("nIto", "ForexMaster", "crix-static.upbit.com"),
    18: ("FEbx", "Attraction", "attraction.upbit.com"), 19: ("uQH", "Druid", "kr-druid-listing.upbit.com"),
    20: ("EcBl", "OCR", "kr-druid-ocr.upbit.com"), 21: ("BQNX", "ApiManager graphql", "api-manager.upbit.com"),
    22: ("P4U9", "Upbit autoinvest", "ccx.upbit.com"), 23: ("aMC5", "Upbit preview autoinvest", "ccx.upbit.com"),
    24: ("xTeD", "FraudReporting", "ufr.upbit.com"), 25: ("Ocrx", "Upbit order", "ccx.upbit.com"),
    26: ("pZ7x", "Upbit account", "ccx.upbit.com"), 27: ("qGSv", "DataLab", "datalab-static.upbit.com"),
    29: ("kzLB", "Push v3", "push-api.upbit.com"), 30: ("N7ao", "CmsNews", "cms-news-api.upbit.com"),
    31: ("N7ao", "CmsDisclosure", "cms-disclosure-api.upbit.com"), 32: ("llzo", "Cs v3", "cs-hc.upbit.com"),
    33: ("ecUk", "Search", "search.upbit.com"), 34: ("fH", "CCX_PUBLIC", "ccx-public.upbit.com"),
    35: ("NVn3", "Ads", "ads.upbit.com"), 36: ("iHTN", "Upbit twap", "ccx.upbit.com"),
    37: ("NcIy", "Upbit auto-order", "ccx.upbit.com"), 38: ("BjDb", "Upbit exchange-notification", "ccx.upbit.com"),
    39: ("eTf0", "Upbit my-report", "ccx.upbit.com"), 40: ("zvXO", "Upbit more-feature", "ccx.upbit.com"),
    41: ("xG2U", "Upbit lending", "ccx.upbit.com"), 42: ("XeY1", "PubInfo", "pub-info.upbit.com"),
    43: ("Qsy4", "Upbit pocket", "ccx.upbit.com"), 44: ("plfQ", "Upbit", "ccx.upbit.com"),
    45: ("DtPZ", "UpbitLogin v2", "ccx.upbit.com"), 46: ("jaum", "GrowthEvent", "apps.upbit.com"),
    47: ("sLz", "(sLz)", "?"), 48: ("MDrA", "CCX_PUBLIC", "ccx-public.upbit.com"),
}
# path segments that the builders take from their fields instead of decrypted constants
FIELD_SEGMENTS = {"kzLB": {"BQNA": "v2|v3"}, "llzo": {"aj6e": "v1|v2|v3"}, "AC": {"aj6e": "v1"},
                  "DtPZ": {"aj6e": "v1|v2"}, "Ocrx": {"aj6e": "v1"}, "pZ7x": {"S4y6": "v1"}, "fH": {"aj6e": "recurring-buy"}}
# okhttp3.Request.Builder method names of this build (identified by their original line numbers)
BUILDER_METHODS = {"S4y6": "POST", "aj6e": "PUT", "S9sc": "PATCH", "BaF4": "DELETE"}

CALL = re.compile(r"^\s*([A-Za-z0-9_$]+)\.([A-Za-z0-9_$]+)\(.*,\s*(objArr[0-9]*)\);\s*$")
ALIAS = re.compile(r"^\s*Object\[\] ([A-Za-z0-9_$]+) = ([A-Za-z0-9_$]+);\s*$")
DECL = re.compile(r"^\s*Object ([A-Za-z0-9_$]+) = (objArr[0-9]*)\[0\];")
BUILDER_DECL = re.compile(r"HttpUrl\.Builder ([A-Za-z0-9_$]+) = ")
STEP = re.compile(r"([A-Za-z0-9_$.]+)\.(S9sc|BaF4|Y3sL)\(")
HELPER = re.compile(r"^\s*[A-Za-z0-9_$]+\.S4y6\(([A-Za-z0-9_$]+), \(\(String\) ([A-Za-z0-9_$]+)\)\.intern\(\), (.+)\);\s*$")
REQ_CALL = re.compile(r"request\$Builder\.([A-Za-z0-9_$]+)\((.*)\);")
BODY_ARG = re.compile(r"requestBody|formBody|multipartBody|objBQNA|\(RequestBody\)")


def read(path):
    return open(path, encoding="utf-8", errors="replace").read().split("\n")


def method_body(lines, header_re):
    """Returns the line range of the first method whose declaration matches, up to its closing brace."""
    start = next((i for i, l in enumerate(lines) if header_re.search(l)), None)
    if start is None:
        return range(0)
    depth, i = 0, start
    while i < len(lines):
        depth += lines[i].count("{") - lines[i].count("}")
        if depth == 0 and i > start:
            break
        i += 1
    return range(start, i + 1)


def load_strings():
    table, by_class = {}, {}
    for line in open(os.path.join(HERE, "callsites", "all_strings.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) == 4:
            for ln in p[2].split(","):
                if ln.isdigit():
                    cls = p[0].rsplit(".", 1)[-1]
                    table.setdefault((cls, p[1], int(ln)), p[3])
                    by_class.setdefault(cls, []).append((int(ln), p[3]))
    return table, {c: sorted(v) for c, v in by_class.items()}


STRINGS, CLASS_STRINGS = load_strings()


def split_args(text):
    """Splits 'a, b, c); rest' at top-level commas."""
    out, depth, cur = [], 0, ""
    for ch in text:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                break
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
            continue
        cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def expr(text, values):
    text = text.strip()
    m = re.match(r"^\(\(String\) ([A-Za-z0-9_$]+)\)\.intern\(\)$", text)
    if m:
        return values.get(m.group(1), "{?}")
    if re.match(r'^".*"$', text):
        return text[1:-1]
    m = re.match(r"^String\.valueOf\((.*)\)$", text)
    if m:
        return expr(m.group(1), values)
    m = re.match(r"^this\.([A-Za-z0-9_$]+)(?:\.getPath\(\))?$", text)
    if m:
        return "{this.%s}" % m.group(1)
    return "{%s}" % text[:50]


def walk(lines, rng, cls, builders):
    """Walks a method body and returns the ordered URL steps [(kind, value, call line)] and request-builder calls."""
    pending, values, steps, req_calls, alias = {}, {}, [], [], {}
    for i in rng:
        line = lines[i]
        m = ALIAS.match(line)
        if m:
            alias[m.group(1)] = alias.get(m.group(2), m.group(2))
            continue
        m = CALL.match(line)
        if m and m.group(1) == cls:
            pending[alias.get(m.group(3), m.group(3))] = (m.group(2), i + 1)
            continue
        m = DECL.match(line)
        if m and alias.get(m.group(2), m.group(2)) in pending:
            method, ln = pending[alias.get(m.group(2), m.group(2))]
            text = STRINGS.get((cls, method, ln))
            values[m.group(1)] = (text, ln) if text is not None else ("{?%s@%d}" % (method, ln), ln)
            continue
        m = HELPER.match(line)
        if m and m.group(1) in builders:
            value, ln = values.get(m.group(2), ("{?}", i + 1))
            steps.append(("q", "%s=%s" % (value, expr(m.group(3), {})), ln))
            continue
        m = BUILDER_DECL.search(line)
        if m:
            builders.add(m.group(1))
        for m in STEP.finditer(line):
            recv, op = m.group(1), m.group(2)
            if recv not in builders:
                continue
            args = split_args(line[m.end():])
            if op == "S9sc":
                value, ln = values.get(re.sub(r"^\(\(String\) ([A-Za-z0-9_$]+)\)\.intern\(\)$", r"\1", args[0].strip()), (None, i + 1))
                steps.append(("p", value if value is not None else expr(args[0], {}), ln))
            elif op == "BaF4" and len(args) >= 2:
                value, ln = values.get(re.sub(r"^\(\(String\) ([A-Za-z0-9_$]+)\)\.intern\(\)$", r"\1", args[0].strip()), (None, i + 1))
                steps.append(("q", "%s=%s" % (value if value is not None else expr(args[0], {}), expr(args[1], {})), ln))
            else:
                value, ln = values.get(re.sub(r"^\(\(String\) ([A-Za-z0-9_$]+)\)\.intern\(\)$", r"", args[0].strip()), (None, i + 1))
                steps.append(("s", value if value is not None else expr(args[0], {}), ln))
        for m in REQ_CALL.finditer(line):
            req_calls.append((m.group(1), m.group(2)))
    return steps, req_calls


def fill(steps, cls):
    """Replaces an undecrypted value by the only unused decrypted string of the class whose call site lies
    between the neighbouring resolved call sites; what is left over takes the remaining unused strings of
    the class in call-site order (both marked '*')."""
    used = {(v, ln) for _, v, ln in steps if not v.startswith("{?")}
    pool = [x for x in CLASS_STRINGS.get(cls, []) if not x[1].startswith("{?") and (x[1], x[0]) not in used]
    out = list(steps)
    for i, (kind, value, ln) in enumerate(out):
        if not value.startswith("{?"):
            continue
        before = max([s[2] for s in steps[:i] if not s[1].startswith("{?")] + [0])
        after = min([s[2] for s in steps[i + 1:] if not s[1].startswith("{?")] + [10 ** 9])
        inside = [x for x in pool if before < x[0] < after]
        if len(inside) == 1:
            pool.remove(inside[0])
            out[i] = (kind, inside[0][1] + "*", ln)
    for i, (kind, value, ln) in enumerate(out):
        if value.startswith("{?") and pool:
            out[i] = (kind, pool.pop(0)[1] + "*", ln)
    return [(k, v) for k, v, _ in out]


def find_file(name):
    for root, _, files in os.walk(SRC):
        if name + ".java" in files:
            return os.path.join(root, name + ".java")
    return None


def base_paths():
    bases = {}
    for builder in sorted({v[0] for v in SERVERS.values()}):
        path = os.path.join(SRC, "j", builder + ".java")
        if not os.path.exists(path):
            continue
        lines = read(path)
        variants = []
        for name in ("BQNA", "BaF4", "aj6e"):
            steps, _ = walk(lines, method_body(lines, re.compile(r"HttpUrl\.Builder %s\(\)" % name)), builder, set())
            variants.append(steps)
        out = []
        for i in range(max(len(v) for v in variants)):
            kind = variants[0][i][0] if len(variants[0]) > i else "p"
            value = next((v[i][1] for v in variants if len(v) > i and not v[i][1].startswith("{?")),
                         variants[0][i][1] if len(variants[0]) > i else "?")
            if kind != "p":
                continue
            if value.startswith("{this."):
                value = FIELD_SEGMENTS.get(builder, {}).get(value[6:-1], value)
            out.append(value)
        # the three builder variants repeat the same segments: what is left takes the unused
        # decrypted strings of the class in call-site order
        spare = [t for _, t in CLASS_STRINGS.get(builder, []) if t != "https" and t not in out and not t.startswith("{?")]
        out = [spare.pop(0) + "*" if v.startswith("{?") and spare else v for v in out]
        bases[builder] = out
    return bases


def http_method(lines):
    """POST/PUT/PATCH/DELETE when a body (or nothing, for delete) is passed to the request builder."""
    names = ["request\$Builder"]
    for line in lines:
        m = re.match(r"^\s*Request\.Builder ([A-Za-z0-9_$]+) = request\$Builder;", line)
        if m:
            names.append(re.escape(m.group(1)))
    call = re.compile(r"(?:%s)\.([A-Za-z0-9_$]+)\((.*)\);" % "|".join(names))
    found = []
    for line in lines:
        for m in call.finditer(line):
            name, args = m.group(1), m.group(2).strip()
            literal = re.match(r'^"([A-Z]+)"\s*,', args)
            if literal:
                found.append(literal.group(1))
            elif name in BUILDER_METHODS and (BODY_ARG.search(args) or (name in ("S9sc", "BaF4") and args == "")):
                found.append(BUILDER_METHODS[name])
            elif name == "S4y6" and args.startswith('"'):
                found.append(args[1:-1].upper())
    order = ["POST", "PUT", "PATCH", "DELETE"]
    return next((m for m in order if m in found), found[0] if found else "GET")


def main():
    bases = base_paths()
    rows = [["class", "server", "service", "host", "base", "path", "query", "method", "auth", "response", "segments(decrypted)", "request-builder-calls"]]
    for line in open(os.path.join(HERE, "req_map.tsv"), encoding="utf-8").read().split("\n")[1:]:
        p = line.split("\t")
        if len(p) < 3 or not p[0]:
            continue
        p += [""] * (8 - len(p))
        name, server, auth, resp = p[0], p[1], p[2], p[3]
        path = find_file(name)
        if not path:
            continue
        lines = read(path)
        pkg_cls = os.path.relpath(path, SRC)[:-5].replace(os.sep, ".")
        simple = pkg_cls.rsplit(".", 1)[-1]
        builder, service, host = SERVERS.get(int(server), ("?", "?", "?")) if server.isdigit() else ("?", "?", "?")
        steps, req_calls = walk(lines, method_body(lines, re.compile(r"void BQNA\(HttpUrl\.Builder")), simple, {"httpUrl$Builder"})
        steps = fill(steps, simple)
        segments = [v for k, v in steps if k == "p"]
        query = [v for k, v in steps if k == "q"]
        strings = " | ".join(dict.fromkeys(s for _, s in CLASS_STRINGS.get(simple, [])))
        rows.append([pkg_cls, server, service, host, "/".join(bases.get(builder, [])),
                     "/" + "/".join(segments) if segments else "", "; ".join(query), http_method(lines), auth, resp,
                     strings, " || ".join("%s(%s)" % (n, a[:40]) for n, a in req_calls)[:260]])
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write("\t".join(str(x).replace("\t", " ").replace("\n", " ") for x in r) + "\n")
    print("rows %d -> %s" % (len(rows) - 1, OUT))
    for cls in sorted(bases):
        print("  base %-6s /%s" % (cls, "/".join(bases[cls])))


if __name__ == "__main__":
    main()
