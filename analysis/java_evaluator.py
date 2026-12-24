"""Evaluation of the AST built by java_parser.Parser (mixin)."""
import java_eval as E
from java_eval import (UNK, Bounded, Num, Arr, SB, BITS, FLOATS, as_int, arith, bitop, shift, cmp, cast, jstr, is_true,
                       CONST_CALLS, DEVICE, CONST_FIELDS, boxed_static, math_static, textutils, string_method,
                       java_format, Unsupported, JavaThrow)
from java_parser import BOXED

CONST_USED = set()
CONST_REPORTED = set()


def _ints(args):
    """Arguments for the constant functions: Num becomes int, strings stay."""
    out = []
    for x in args:
        v = as_int(x)
        if isinstance(x, (str, Bounded)):
            out.append(x)
        elif isinstance(x, Num) and x.k in FLOATS:
            out.append(float(x.v))
        elif v is None:
            return None
        else:
            out.append(v)
    return out


def var_names(node):
    """Names of the variables an AST node reads."""
    out = []
    stack = [node]
    while stack:
        n = stack.pop()
        if isinstance(n, tuple):
            if n and n[0] == "var":
                out.append(n[1])
            stack.extend(x for x in n[1:] if isinstance(x, (tuple, list)))
        elif isinstance(n, list):
            stack.extend(x for x in n if isinstance(x, (tuple, list)))
    return out


class Evaluator(object):

    def eval(self, node, env):
        op = node[0]
        if op == "lit":
            return node[1]
        if op == "var":
            name = node[1]
            if name in env:
                return env[name]
            return self.statics.get(name, UNK)
        if op == "bin":
            o = node[1]
            a = self.eval(node[2], env)
            if o == "&&":
                t = is_true(a)
                if t is False:
                    return False
                t2 = is_true(self.eval(node[3], env))
                if t2 is False:
                    return False
                return True if (t is True and t2 is True) else UNK
            if o == "||":
                t = is_true(a)
                if t is True:
                    return True
                t2 = is_true(self.eval(node[3], env))
                if t2 is True:
                    return True
                return False if (t is False and t2 is False) else UNK
            return self.binop(o, a, self.eval(node[3], env))
        if op == "tern":
            c = is_true(self.eval(node[1], env))
            if c is None:
                a = self.eval(node[2], env)
                b = self.eval(node[3], env)
                if isinstance(a, Num) and isinstance(b, Num) and a.k == b.k and a.v == b.v:
                    return a
                if isinstance(a, (bool, str)) and a == b:
                    return a
                return UNK
            return self.eval(node[2] if c else node[3], env)
        if op == "un":
            v = self.eval(node[2], env)
            o = node[1]
            if o == "!":
                t = is_true(v)
                return UNK if t is None else (not t)
            if v is UNK or isinstance(v, Bounded):
                return UNK
            if o == "+":
                return v
            if o in ("++", "--"):
                r = arith("+", v, Num("int", 1 if o == "++" else -1))
                self.store(node[2], r, env)
                return r
            x = as_int(v)
            if x is None:
                return UNK
            k = "long" if (isinstance(v, Num) and v.k == "long") else "int"
            if o == "-":
                return Num(k, -x if k == "long" else ((-x + 2 ** 31) % 2 ** 32) - 2 ** 31)
            return Num(k, ~x if k == "long" else ((~x + 2 ** 31) % 2 ** 32) - 2 ** 31)
        if op == "post":
            v = self.eval(node[1], env)
            if v is UNK or isinstance(v, Bounded):
                return UNK
            self.store(node[1], arith("+", v, Num("int", 1)), env)
            return v
        if op == "cast":
            return cast(node[1], self.eval(node[2], env))
        if op == "assign":
            _, o, target, rhs = node
            v = self.eval(rhs, env)
            if o != "=":
                cur = self.eval(target, env)
                if o == "<<=":
                    v = shift("<<", cur, v)
                elif o == ">>=":
                    v = shift(">>", cur, v)
                elif o == ">>>=":
                    v = shift(">>>", cur, v)
                elif o == "+=" and (isinstance(cur, (str, SB)) or isinstance(v, (str, SB))):
                    v = UNK
                else:
                    v = self.binop(o[:-1], cur, v)
            self.store(target, v, env)
            return v
        if op == "index":
            arr = self.eval(node[1], env)
            idx = as_int(self.eval(node[2], env))
            if not isinstance(arr, Arr) or idx is None:
                return UNK
            if 0 <= idx < len(arr.a):
                return arr.a[idx]
            raise JavaThrow("ArrayIndexOutOfBounds %d" % idx)
        if op == "field":
            base = self.eval(node[1], env)
            if isinstance(base, Arr) and node[2] == "length":
                return Num("int", len(base.a))
            return UNK
        if op == "nfield":
            segs = node[1]
            if segs[0] in env:
                base = env[segs[0]]
                if len(segs) == 2 and isinstance(base, Arr) and segs[1] == "length":
                    return Num("int", len(base.a))
                return UNK
            if segs[0] in self.statics:
                base = self.statics[segs[0]]
                if len(segs) == 2 and isinstance(base, Arr) and segs[1] == "length":
                    return Num("int", len(base.a))
                return UNK
            dotted = ".".join(segs)
            if dotted in CONST_FIELDS:
                return Num("int", CONST_FIELDS[dotted])
            if len(segs) >= 2 and self.resolver is not None:
                return self.resolver.class_field(".".join(segs[:-1]), segs[-1])
            return UNK
        if op == "ncall":
            return self.ncall(node[1], node[2], env, node[3])
        if op == "mcall":
            return self.mcall(node[1], node[2], node[3], env, node[4])
        if op == "arrlit":
            return self.make_array(node[1], [self.eval(e, env) for e in node[2]])
        if op == "newarr":
            ty, dims = node[1], node[2]
            if len(dims) != 1 or dims[0] is None:
                return UNK
            size = as_int(self.eval(dims[0], env))
            if size is None or size <= 0 or size > 1 << 20:
                return UNK
            if ty in BITS:
                return Arr(ty, [Num(ty, 0)] * size)
            return Arr(ty, [None] * size)
        if op == "new":
            return self.construct(node[1], [self.eval(a, env) for a in node[2]])
        if op == "base":
            return UNK
        raise Unsupported("node " + op)

    def binop(self, o, a, b):
        if o == "+":
            if isinstance(a, str) or isinstance(b, str):
                if a is UNK or b is UNK or isinstance(a, Bounded) or isinstance(b, Bounded):
                    return UNK
                return jstr(a) + jstr(b)
            if isinstance(a, SB) or isinstance(b, SB):
                return UNK
        if o in ("==", "!=", "<", ">", "<=", ">="):
            return self.compare(o, a, b)
        if o in ("<<", ">>", ">>>"):
            r = shift(o, a, b)
            return r if r is not UNK else self.bounded(o, a, b)
        if o in ("&", "|", "^"):
            return bitop(o, a, b)
        r = arith(o, a, b)
        return r if r is not UNK else self.bounded(o, a, b)

    def bounded(self, o, a, b):
        """What can still be said when an operand is device dependent."""
        for x, y, swapped in ((a, b, False), (b, a, True)):
            if isinstance(x, Bounded) and not isinstance(y, Bounded) and as_int(y) is not None:
                n = as_int(y)
                if o == "+":
                    return Bounded(x.lo + n, x.hi + n)
                if o == "-":
                    if swapped:
                        return Bounded(n - x.hi, n - x.lo)
                    return Bounded(x.lo - n, x.hi - n)
                if o == "<<":
                    n &= 31
                    return Bounded(x.lo << n, x.hi << n)
                if o in (">>", ">>>"):
                    n &= 31
                    if x.lo >= 0 and (x.hi >> n) == (x.lo >> n):
                        return Num("int", x.hi >> n)
        return UNK

    def compare(self, o, a, b):
        return E.cmpx(o, a, b)

    def store(self, target, v, env):
        op = target[0]
        if op == "var":
            env[target[1]] = v
        elif op == "index":
            arr = self.eval(target[1], env)
            idx = as_int(self.eval(target[2], env))
            if isinstance(arr, Arr) and idx is not None and 0 <= idx < len(arr.a):
                if arr.k in BITS:
                    x = as_int(v)
                    arr.a[idx] = UNK if (x is None or isinstance(v, Bounded)) else Num(arr.k, x if arr.k == "long" else x % (1 << BITS[arr.k]) - (2 ** BITS[arr.k] if x % (1 << BITS[arr.k]) >= 2 ** (BITS[arr.k] - 1) and arr.k != "char" else 0))
                else:
                    arr.a[idx] = v
        elif op in ("field", "nfield", "base"):
            pass
        else:
            raise Unsupported("bad assignment target")

    def make_array(self, ty, elems):
        if ty in BITS:
            out = []
            for e in elems:
                x = None if isinstance(e, Bounded) else as_int(e)
                out.append(UNK if x is None else Num(ty, x % (1 << BITS[ty]) - (2 ** BITS[ty] if (ty != "char" and x % (1 << BITS[ty]) >= 2 ** (BITS[ty] - 1)) else 0)))
            return Arr(ty, out)
        return Arr(ty, list(elems))

    def construct(self, ty, args):
        if ty in ("String", "java.lang.String"):
            if not args:
                return ""
            a0 = args[0]
            if isinstance(a0, Arr) and a0.k == "char" and all(isinstance(x, Num) for x in a0.a):
                return "".join(chr(x.v) for x in a0.a)
            if isinstance(a0, Arr) and a0.k in ("byte", "int") and all(isinstance(x, Num) for x in a0.a):
                return bytes(x.v & 0xFF for x in a0.a).decode("ISO-8859-1")
            if isinstance(a0, str):
                return a0
            return UNK
        if ty in ("StringBuilder", "java.lang.StringBuilder"):
            if args and isinstance(args[0], str):
                return SB([args[0]])
            if args and isinstance(args[0], SB):
                return SB(list(args[0].parts))
            return SB([])
        if ty in BOXED or ty == "Boolean":
            return args[0] if args else UNK
        return UNK

    # ---- calls
    def capture(self, name, argnodes, env, line):
        types = self.hooks[name]
        vals, bad, ok = [], [], True
        for idx, node in enumerate(argnodes[:len(types)]):
            v = self.eval(node, env)
            good = v is None or (isinstance(v, (Num, bool)) and not isinstance(v, Bounded))
            if isinstance(v, Arr):
                good = all(isinstance(x, Num) for x in v.a)
            vals.append(v)
            if not good:
                bad.append(idx)
            ok = ok and good
        if ok:
            self.calls.append((name, line, vals))
        else:
            why = []
            for idx in bad:
                for vn in var_names(argnodes[idx]):
                    v = env.get(vn, self.statics.get(vn, UNK))
                    why.append((idx, vn, self.defs.get(vn, -1), "Bounded" if isinstance(v, Bounded) else type(v).__name__))
            self.failed.append((name, line, bad, why))

    def ncall(self, segs, argnodes, env, line):
        name = ".".join(segs)
        if name in DEVICE:
            CONST_USED.add(name)
            return DEVICE[name]
        f = CONST_CALLS.get(name)
        if f is not None:
            CONST_USED.add(name)
            v = _ints([self.eval(a, env) for a in argnodes])
            if v is None:
                return UNK
            try:
                return f(v)
            except JavaThrow:
                raise
            except Exception:
                return UNK
        if segs[0] in env:
            return self.icall(env[segs[0]], segs[-1], argnodes, env, line)
        if segs[0] in self.statics:
            return self.icall(self.statics[segs[0]], segs[-1], argnodes, env, line)
        return self.static_misc(name, argnodes, env, line)

    def mcall(self, basenode, name, argnodes, env, line):
        if basenode[0] == "var":
            v = env[basenode[1]] if basenode[1] in env else self.statics.get(basenode[1], UNK)
        elif basenode[0] == "nfield":
            return self.static_misc(".".join(basenode[1]) + "." + name, argnodes, env, line)
        elif basenode[0] == "base":
            return UNK
        else:
            v = self.eval(basenode, env)
        return self.icall(v, name, argnodes, env, line)

    def icall(self, v, name, argnodes, env, line):
        if v is UNK:
            hook = self.hooks.get(name)
            if hook is not None and len(argnodes) == len(hook) + 1:
                self.capture(name, argnodes, env, line)
            return UNK
        if v is None:
            raise JavaThrow("NullPointerException")
        if isinstance(v, Arr):
            if name == "clone" and not argnodes:
                return Arr(v.k, list(v.a))
            return UNK
        if isinstance(v, str):
            return string_method(v, name, [self.eval(x, env) for x in argnodes])
        if isinstance(v, SB):
            args = [self.eval(x, env) for x in argnodes]
            if name == "append":
                v.parts.extend(args)
                return v
            if name == "toString":
                return jstr(v)
            if name == "length":
                return Num("int", len(jstr(v)))
            return UNK
        if isinstance(v, (Num, bool)):
            args = [self.eval(x, env) for x in argnodes]
            if name in ("intValue", "longValue", "byteValue", "shortValue", "charValue", "floatValue", "doubleValue"):
                return cast({"intValue": "int", "longValue": "long", "byteValue": "byte", "shortValue": "short",
                             "charValue": "char", "floatValue": "float", "doubleValue": "double"}[name], v)
            if name == "toString":
                return jstr(v)
            if name == "hashCode":
                return Num("int", (1231 if v else 1237) if isinstance(v, bool) else as_int(v))
            if name == "equals":
                return cmp("==", v, args[0]) if args else False
            if name == "compareTo" and args and as_int(args[0]) is not None:
                return Num("int", (as_int(v) > as_int(args[0])) - (as_int(v) < as_int(args[0])))
        return UNK

    def static_misc(self, name, argnodes, env, line):
        cls, _, meth = name.rpartition(".")
        if not cls:
            self.try_hook(meth, argnodes, env, line)
            return UNK
        if cls in ("System", "java.lang.System") and meth == "arraycopy":
            a = [self.eval(x, env) for x in argnodes]
            if isinstance(a[0], Arr) and isinstance(a[2], Arr):
                sp, dp, n = as_int(a[1]), as_int(a[3]), as_int(a[4])
                if None not in (sp, dp, n) and sp + n <= len(a[0].a) and dp + n <= len(a[2].a):
                    a[2].a[dp:dp + n] = a[0].a[sp:sp + n]
            return None
        if cls in ("Intrinsics", "kotlin.jvm.internal.Intrinsics") and meth.startswith("check"):
            return self.eval(argnodes[0], env) if argnodes else None
        if cls in ("Arrays", "java.util.Arrays") and meth in ("copyOf", "copyOfRange"):
            a = [self.eval(x, env) for x in argnodes]
            src, n = a[0], as_int(a[1]) if len(a) > 1 else None
            if isinstance(src, Arr) and n is not None:
                hi = as_int(a[2]) if meth == "copyOfRange" and len(a) > 2 else n
                lo, hi = (n, hi) if meth == "copyOfRange" else (0, n)
                if hi is not None and hi >= lo:
                    return Arr(src.k, src.a[lo:hi] + [Num(src.k, 0) if src.k in BITS else None] * max(0, hi - len(src.a)))
            return UNK
        if cls in ("Integer", "Long", "Short", "Byte", "Character", "Boolean", "Float", "Double",
                   "java.lang.Integer", "java.lang.Long"):
            return boxed_static(cls.split(".")[-1], meth, [self.eval(x, env) for x in argnodes])
        if cls in ("Math", "java.lang.Math"):
            return math_static(meth, [self.eval(x, env) for x in argnodes])
        if cls in ("String", "java.lang.String") and meth == "valueOf":
            v = self.eval(argnodes[0], env) if argnodes else UNK
            return UNK if (v is UNK or isinstance(v, Bounded)) else jstr(v)
        if cls in ("String", "java.lang.String") and meth == "format":
            return java_format(self.eval(argnodes[0], env), [self.eval(x, env) for x in argnodes[1:]])
        if cls in ("Objects", "java.util.Objects"):
            a = [self.eval(x, env) for x in argnodes]
            if meth in ("equals", "deepEquals"):
                return cmp("==", a[0], a[1]) if len(a) == 2 else UNK
            if meth == "requireNonNull":
                if a and a[0] is None:
                    raise JavaThrow("NullPointerException")
                return a[0] if a else None
            return UNK
        if cls in ("TextUtils", "android.text.TextUtils"):
            return textutils(meth, [self.eval(x, env) for x in argnodes])
        self.try_hook(meth, argnodes, env, line)
        return UNK

    def try_hook(self, meth, argnodes, env, line):
        hook = self.hooks.get(meth)
        if hook is not None and len(argnodes) == len(hook) + 1:
            self.capture(meth, argnodes, env, line)
