"""Decodes the serialized protobuf file descriptors embedded as string
literals in the generated Java classes of the realtime model and prints the
equivalent .proto definitions.

Usage: python proto_dump.py <directory with *Proto.java> [out file]
"""
import glob
import os
import re
import sys


def java_unescape(s):
    out, i, n = [], 0, len(s)
    while i < n:
        c = s[i]
        if c != "\\":
            out.append(ord(c) & 0xFF if ord(c) <= 255 else 63)
            i += 1
            continue
        i += 1
        e = s[i]
        if e in "01234567":
            m = re.match(r"[0-7]{1,3}", s[i:]).group(0)
            out.append(int(m, 8))
            i += len(m)
        elif e == "u":
            m = re.match(r"u+[0-9a-fA-F]{4}", s[i:]).group(0)
            out.append(int(m[-4:], 16) & 0xFF)
            i += len(m)
        else:
            out.append({"n": 10, "t": 9, "r": 13, "b": 8, "f": 12, '"': 34, "'": 39, "\\": 92}.get(e, ord(e) & 0xFF))
            i += 1
    return bytes(out)


def varint(b, i):
    r, s = 0, 0
    while True:
        c = b[i]
        i += 1
        r |= (c & 0x7F) << s
        if not c & 0x80:
            return r, i
        s += 7


def fields(b):
    """Top level fields of a message as (number, wire type, value) tuples."""
    i, out = 0, []
    while i < len(b):
        key, i = varint(b, i)
        num, wt = key >> 3, key & 7
        if wt == 0:
            v, i = varint(b, i)
        elif wt == 2:
            ln, i = varint(b, i)
            v = b[i:i + ln]
            i += ln
        elif wt == 5:
            v = b[i:i + 4]
            i += 4
        elif wt == 1:
            v = b[i:i + 8]
            i += 8
        else:
            raise ValueError("wire type %d" % wt)
        out.append((num, wt, v))
    return out


TYPES = {1: "double", 2: "float", 3: "int64", 4: "uint64", 5: "int32", 6: "fixed64", 7: "fixed32", 8: "bool",
         9: "string", 12: "bytes", 13: "uint32", 15: "sfixed32", 16: "sfixed32", 17: "sfixed64", 18: "int32"}
LABELS = {1: "", 2: "required ", 3: "repeated "}


def enum_def(b):
    name = ""
    vals = []
    for num, _, v in fields(b):
        if num == 1:
            name = v.decode()
        elif num == 2:
            vn, vnum = "", 0
            for n2, _, v2 in fields(v):
                if n2 == 1:
                    vn = v2.decode()
                elif n2 == 2:
                    vnum = v2
            vals.append((vn, vnum))
    return name, vals


def message_def(b, indent, known_enums, prefix):
    lines = []
    name = ""
    nested, enums, oneofs = [], [], []
    for num, _, v in fields(b):
        if num == 1:
            name = v.decode()
        elif num == 3:
            nested.append(v)
        elif num == 4:
            enums.append(v)
        elif num == 8:
            oneofs.append(v.decode())
        elif num == 7:
            options = v
    full = prefix + name
    lines.append("%smessage %s {" % ("  " * indent, name))
    for e in enums:
        en, vals = enum_def(e)
        lines.append("%s  enum %s {" % ("  " * indent, en))
        lines.extend("%s    %s = %d;" % ("  " * indent, vn, vnum) for vn, vnum in vals)
        lines.append("%s  }" % ("  " * indent))
        known_enums.add(full + "." + en)
        for vn, vnum in vals:
            known_enums.add(full + "." + en + "." + vn)
    for n in nested:
        lines.extend(message_def(n, indent + 1, known_enums, full + "."))
    for num, _, v in fields(b):
        if num != 2:
            continue
        fn, fnum, label, ftype, tname, default = "", 0, 1, 0, "", None
        oneof_index = None
        for n2, _, v2 in fields(v):
            if n2 == 1:
                fn = v2.decode()
            elif n2 == 3:
                fnum = v2
            elif n2 == 4:
                label = v2
            elif n2 == 5:
                ftype = v2
            elif n2 == 6:
                tname = v2.decode()
            elif n2 == 7:
                default = v2.decode()
            elif n2 == 9:
                oneof_index = v2
        if ftype in (11, 14) or tname:
            t = tname.lstrip(".")
            t = t.replace("com.dunamu.crix.front.protobuf.", "")
        else:
            t = TYPES.get(ftype, "type%d" % ftype)
        extra = ""
        if oneof_index is not None:
            extra = "  // oneof %s" % oneofs[oneof_index]
        if default is not None:
            extra += "  // default %s" % default
        lines.append("%s  %s%s %s = %d;%s" % ("  " * indent, LABELS.get(label, ""), t, fn, fnum, extra))
    lines.append("%s}" % ("  " * indent))
    return lines


def main():
    d = sys.argv[1]
    out_lines = []
    for path in sorted(glob.glob(os.path.join(d, "*Proto.java"))):
        text = open(path, encoding="utf-8", errors="replace").read()
        # every string array literal that starts with a serialized descriptor (0x0a = field 1, name)
        for m in re.finditer(r'new String\[\]\s*\{((?:"(?:[^"\\]|\\.)*"\s*,?\s*)+)\}', text):
            body = m.group(1)
            parts = re.findall(r'"((?:[^"\\]|\\.)*)"', body)
            data = b"".join(java_unescape(p) for p in parts)
            if not data or data[0] != 0x0A:
                continue
            try:
                top = fields(data)
            except Exception:
                continue
            names = [v.decode() for n, _, v in top if n == 1]
            if not names or not names[0].endswith(".proto"):
                continue
            lines = ['// %s (from %s)' % (names[0], os.path.basename(path))]
            pkg, deps, msgs, enums = "", [], [], []
            known = set()
            for num, _, v in top:
                if num == 2:
                    pkg = v.decode()
                elif num == 3:
                    deps.append(v.decode())
                elif num == 4:
                    msgs.append(v)
                elif num == 5:
                    enums.append(v)
            lines.append('package %s;' % pkg)
            lines.extend('import "%s";' % x for x in deps)
            for e in enums:
                en, vals = enum_def(e)
                lines.append("enum %s {" % en)
                lines.extend("  %s = %d;" % (vn, vnum) for vn, vnum in vals)
                lines.append("}")
            for msg in msgs:
                lines.extend(message_def(msg, 0, known, pkg + "."))
            lines.append("")
            out_lines.extend(lines)
    result = "\n".join(out_lines)
    if len(sys.argv) > 2:
        open(sys.argv[2], "w", encoding="utf-8", newline="\n").write(result)
        print("wrote %d lines to %s" % (len(out_lines), sys.argv[2]))
    else:
        print(result)


if __name__ == "__main__":
    main()
