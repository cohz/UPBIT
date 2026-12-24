"""Interpreter for the subset of Java that redex emits around the call sites
of the string decryptors: declarations, assignments, array literals, casts,
integer arithmetic with Java width and signedness, string building, control
flow (if/else, loops, try) and the Android framework calls whose results are
constants on the analysed device.

Values:
  Num(kind, v)     byte/short/char/int/long (Python int, wrapped) or float/double
  str              java.lang.String
  bool             boolean
  Arr(kind, a)     array of primitives (list of Num) or references
  SB(parts)        StringBuilder
  None             null
  UNK              not known statically (propagates through every operation)
  Bounded(lo, hi)  device dependent integer within [lo, hi]
"""
import json
import math
import os
import re
import struct

# a loop body is run a few times only: decryptor arguments do not depend on the iteration
MAX_LOOP = 4


class Unsupported(Exception):
    """Syntax this interpreter does not handle."""


class JavaThrow(Exception):
    """Exception raised by the evaluated code."""


class Exit(Exception):
    def __init__(self, kind, value=None):
        Exception.__init__(self, kind)
        self.kind = kind          # return | throw | break | continue
        self.value = value


class _Unk(object):
    __slots__ = ()

    def __repr__(self):
        return "UNK"


UNK = _Unk()


class Bounded(object):
    __slots__ = ("lo", "hi")

    def __init__(self, lo, hi):
        self.lo, self.hi = lo, hi

    def __repr__(self):
        return "Bounded(%d..%d)" % (self.lo, self.hi)


BITS = {"byte": 8, "short": 16, "char": 16, "int": 32, "long": 64}
INTS = ("byte", "short", "char", "int", "long")
FLOATS = ("float", "double")


def wrap(v, k):
    if k in BITS:
        b = BITS[k]
        v &= (1 << b) - 1
        if k != "char" and v >= 1 << (b - 1):
            v -= 1 << b
    return v


class Num(object):
    __slots__ = ("k", "v")

    def __init__(self, k, v):
        self.k = k
        self.v = v

    def __repr__(self):
        return "Num(%s,%r)" % (self.k, self.v)


class Arr(object):
    __slots__ = ("k", "a")

    def __init__(self, k, a):
        self.k = k
        self.a = a

    def __repr__(self):
        return "Arr(%s,[%d])" % (self.k, len(self.a))


class SB(object):
    __slots__ = ("parts",)

    def __init__(self, parts):
        self.parts = parts


def as_int(v):
    """Python int of a Num with an integral kind, else None."""
    if isinstance(v, Num) and v.k in INTS:
        return v.v
    if isinstance(v, bool):
        return 1 if v else 0
    return None


# ---------------------------------------------------------------- tokenizer

_TOKEN = re.compile(r"""
    [\s]+ | //[^\n]* | /\*.*?\*/
  | (?P<str>"(?:[^"\\\n]|\\.)*")
  | (?P<chr>'(?:[^'\\\n]|\\(?:u+[0-9a-fA-F]{4}|[0-7]{1,3}|.))')
  | (?P<num>0[xX][0-9a-fA-F_]+[lL]?|0[bB][01_]+[lL]?
        |[0-9][0-9_]*\.[0-9_]*(?:[eE][+-]?[0-9]+)?[fFdD]?
        |\.[0-9][0-9_]*(?:[eE][+-]?[0-9]+)?[fFdD]?
        |[0-9][0-9_]*[eE][+-]?[0-9]+[fFdD]?
        |[0-9][0-9_]*[lLfFdD]?)
  | (?P<id>[A-Za-z_$][A-Za-z0-9_$]*)
  | (?P<op>>>>=|>>>|<<=|>>=|\+\+|--|&&|\|\||==|!=|<=|>=|\+=|-=|\*=|/=|%=|&=|\|=|\^=|<<|>>|->|::|[^\s])
""", re.X | re.S)

_ESC = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", '"': '"', "'": "'", "\\": "\\", "s": " "}
_OCT = re.compile(r"[0-7]{1,3}")
_OPEN = {"(": ")", "[": "]", "{": "}"}


class TokenError(Exception):
    pass


def unescape(body):
    out, i, n = [], 0, len(body)
    while i < n:
        c = body[i]
        if c != "\\":
            out.append(c)
            i += 1
            continue
        i += 1
        e = body[i]
        if e == "u":
            while body[i] == "u":
                i += 1
            out.append(chr(int(body[i:i + 4], 16)))
            i += 4
        elif e in "01234567":
            m = _OCT.match(body, i)
            out.append(chr(int(m.group(0), 8)))
            i = m.end()
        else:
            out.append(_ESC.get(e, e))
            i += 1
    return "".join(out)


def parse_num(t):
    k = "int"
    if t[-1] in "lL":
        k = "long"
        t = t[:-1]
    elif not t.lower().startswith(("0x", "0b")) and t[-1] in "fFdD":
        k = {"f": "float", "d": "double"}[t[-1].lower()]
        t = t[:-1]
    t = t.replace("_", "")
    low = t.lower()
    if k == "int" and not low.startswith(("0x", "0b")) and ("." in t or "e" in t):
        k = "double"
    if k in FLOATS:
        return Num(k, float(t))
    if low.startswith("0x"):
        v = int(t[2:], 16)
    elif low.startswith("0b"):
        v = int(t[2:], 2)
    elif len(t) > 1 and t[0] == "0" and t.isdigit():
        v = int(t, 8)
    else:
        v = int(t)
    return Num(k, wrap(v, k))


def tokenize(code, start=0, end=None):
    """Tokens of code[start:end] as (kind, value, line) triples."""
    end = len(code) if end is None else end
    toks = []
    line = code.count("\n", 0, start) + 1
    pos = start
    while pos < end:
        m = _TOKEN.match(code, pos, end)
        if m is None or m.end() > end:
            raise TokenError("token error at %d: %r" % (pos, code[pos:pos + 30]))
        pos = m.end()
        text = m.group(0)
        kind = m.lastgroup
        if kind is None:
            line += text.count("\n")
        elif kind == "str":
            toks.append(("str", unescape(text[1:-1]), line))
        elif kind == "chr":
            s = unescape(text[1:-1])
            if len(s) != 1:
                raise TokenError("bad char literal " + text)
            toks.append(("num", Num("char", ord(s)), line))
        elif kind == "num":
            toks.append(("num", parse_num(text), line))
        elif kind == "id":
            toks.append(("id", text, line))
        elif text == "@":
            nm = _TOKEN.match(code, pos, end)
            pos = nm.end()
            if pos < end and code[pos] == "(":
                pos = skip_balanced(code, pos)
        else:
            toks.append(("op", text, line))
    return toks


def skip_balanced(code, pos):
    """pos is at an opening bracket; returns the index after its closing one."""
    want = _OPEN[code[pos]]
    stack = [want]
    pos += 1
    m = _TOKEN.match(code, pos)
    while m:
        pos = m.end()
        text = m.group(0)
        if m.lastgroup is None:
            pass
        elif text in _OPEN:
            stack.append(_OPEN[text])
        elif text in ")]}":
            stack.pop()
            if not stack:
                return pos
        m = _TOKEN.match(code, pos)
    raise TokenError("unbalanced brackets")


# ------------------------------------------------------------- Java values

def jfloat(x):
    if x != x:
        return "NaN"
    if x == float("inf"):
        return "Infinity"
    if x == float("-inf"):
        return "-Infinity"
    if x == int(x) and abs(x) < 1e7:
        return "%d.0" % int(x)
    return repr(float(x))


def jstr(v):
    if v is None:
        return "null"
    if v is UNK:
        return "<unk>"
    if isinstance(v, str):
        return v
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, Num):
        if v.k == "char":
            return chr(v.v)
        if v.k in FLOATS:
            return jfloat(v.v)
        return str(v.v)
    if isinstance(v, SB):
        return "".join(jstr(p) for p in v.parts)
    return repr(v)


def is_true(c):
    """Truth of a condition: True, False or None when unknown."""
    if isinstance(c, bool):
        return c
    return None


def to_int(v):
    if isinstance(v, Num):
        if v.k in INTS:
            return wrap(v.v, "int")
        if v.k in FLOATS:
            if v.v != v.v or v.v in (float("inf"), float("-inf")):
                return 0
            return wrap(int(v.v), "int")
        return 0
    if isinstance(v, bool):
        return 1 if v else 0
    if isinstance(v, Bounded):
        return v
    return None


def to_long(v):
    if isinstance(v, Num):
        if v.k in INTS:
            return wrap(v.v, "long")
        if v.k in FLOATS:
            if v.v != v.v or v.v in (float("inf"), float("-inf")):
                return 0
            return wrap(int(v.v), "long")
    if isinstance(v, bool):
        return 1 if v else 0
    return None


def to_float(v):
    if isinstance(v, Num):
        return float(v.v)
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    return None


def _idiv(x, y):
    if y == 0:
        raise JavaThrow("ArithmeticException: / by zero")
    q = abs(x) // abs(y)
    return -q if (x < 0) != (y < 0) else q


def arith(op, a, b):
    if a is UNK or b is UNK:
        return UNK
    if not (isinstance(a, Num) and isinstance(b, Num)):
        return UNK
    ka, kb = a.k, b.k
    if ka == "double" or kb == "double":
        k = "double"
    elif ka == "float" or kb == "float":
        k = "float"
    elif ka == "long" or kb == "long":
        k = "long"
    else:
        k = "int"
    x, y = a.v, b.v
    if k in FLOATS:
        if op == "+":
            r = x + y
        elif op == "-":
            r = x - y
        elif op == "*":
            r = x * y
        elif op == "/":
            if y == 0:
                if x == 0 or x != x:
                    r = float("nan")
                else:
                    neg = (x < 0) != (math.copysign(1.0, y) < 0)
                    r = float("-inf") if neg else float("inf")
            else:
                r = x / y
        else:
            if y == 0:
                r = float("nan")
            else:
                r = math.fmod(x, y)
    elif op == "+":
        r = x + y
    elif op == "-":
        r = x - y
    elif op == "*":
        r = x * y
    elif op == "/":
        r = _idiv(x, y)
    else:
        r = x - _idiv(x, y) * y
    return Num(k, wrap(r, k) if k not in FLOATS else r)


def bitop(op, a, b):
    if a is UNK or b is UNK:
        return UNK
    if isinstance(a, bool) and isinstance(b, bool):
        return {"&": a and b, "|": a or b, "^": a != b}[op]
    xa, xb = as_int(a), as_int(b)
    if xa is None or xb is None:
        return UNK
    k = "long" if (isinstance(a, Num) and a.k == "long") or (isinstance(b, Num) and b.k == "long") else "int"
    r = {"&": xa & xb, "|": xa | xb, "^": xa ^ xb}[op]
    return Num(k, wrap(r, k))


def shift(op, a, b):
    if a is UNK or b is UNK:
        return UNK
    xa, xb = as_int(a), as_int(b)
    if xa is None or xb is None:
        return UNK
    k = "long" if (isinstance(a, Num) and a.k == "long") else "int"
    n = xb & (63 if k == "long" else 31)
    if op == "<<":
        return Num(k, wrap(xa << n, k))
    if op == ">>":
        return Num(k, wrap(xa >> n, k))
    return Num(k, wrap((xa & ((1 << BITS[k]) - 1)) >> n, k))


def cmp(op, a, b):
    if a is UNK or b is UNK:
        return UNK
    if isinstance(a, Num) and isinstance(b, Num):
        if a.k in INTS and b.k in INTS:
            x, y = a.v, b.v
        else:
            x = float(a.v) if a.k in INTS else a.v
            y = float(b.v) if b.k in INTS else b.v
            if x != x or y != y:
                return op == "!="
    elif isinstance(a, bool) and isinstance(b, bool):
        x, y = a, b
    elif isinstance(a, str) and isinstance(b, str):
        x, y = a, b
    elif op in ("==", "!="):
        if a is None or b is None:
            same = a is None and b is None
            return same if op == "==" else not same
        return UNK
    else:
        return UNK
    return {"==": x == y, "!=": x != y, "<": x < y, ">": x > y, "<=": x <= y, ">=": x >= y}[op]


def cast(ty, v):
    if v is UNK or isinstance(v, (Arr, SB, str, bool)) or v is None:
        return v
    if isinstance(v, Bounded):
        return v
    if ty == "int":
        x = to_int(v)
        return UNK if x is None else Num("int", x)
    if ty == "long":
        x = to_long(v)
        return UNK if x is None else Num("long", x)
    if ty == "char":
        x = to_int(v)
        return UNK if x is None else Num("char", x & 0xFFFF)
    if ty == "short":
        x = to_int(v)
        return UNK if x is None else Num("short", wrap(x, "short"))
    if ty == "byte":
        x = to_int(v)
        return UNK if x is None else Num("byte", wrap(x, "byte"))
    if ty in ("float", "double"):
        x = to_float(v)
        return UNK if x is None else Num(ty, x)
    return v


def java_hash(s):
    h = 0
    for c in s:
        h = wrap(h * 31 + ord(c), "int")
    return h


# ----------------------------------------------------- framework constants

# Device dependent values of the analysed emulator (probed at run time with
# Frida; see device_consts.json).
DEVICE = {
    "ViewConfiguration.getFadingEdgeLength": Num("int", 12),
    "ViewConfiguration.getEdgeSlop": Num("int", 12),
    "ViewConfiguration.getScrollBarSize": Num("int", 4),
    "ViewConfiguration.getTouchSlop": Num("int", 8),
    "ViewConfiguration.getWindowTouchSlop": Num("int", 16),
    "ViewConfiguration.getMaximumDrawingCacheSize": Num("int", 1536000),
    "ViewConfiguration.getDoubleTapSlop": Num("int", 100),
    "ViewConfiguration.getScaledTouchSlop": Num("int", 14),
    "ViewConfiguration.getScaledFadingEdgeLength": Num("int", 21),
    "ViewConfiguration.getHoverSlop": Num("int", 7),
    "ViewConfiguration.getPagingTouchSlop": Num("int", 28),
}


def load_device_consts(path):
    if os.path.exists(path):
        for k, v in json.load(open(path, encoding="utf-8")).items():
            DEVICE[k] = UNK if v is None else Num("int", v)


def _n(k, v):
    return lambda a: Num(k, v)


def _plain_int(v):
    """True for an exactly known integer (not a range, boolean or string)."""
    return isinstance(v, int) and not isinstance(v, bool)


def _ints(args):
    out = []
    for x in args:
        v = as_int(x)
        if v is None:
            return None
        out.append(v)
    return out


def _mask(a):
    return a[0] & 0xFFFFFFFF


def _resolve_size(size, spec):
    mode = spec & 0xC0000000
    if mode == 0x80000000:          # UNSPECIFIED
        return size
    if mode == 0x40000000:          # AT_MOST
        return min(size, spec & 0x3FFFFFFF)
    return spec & 0x3FFFFFFF        # EXACTLY


_CONST_LIST = [
    ("Color.red", lambda a: Num("int", (_mask(a) >> 16) & 0xFF)),
    ("Color.green", lambda a: Num("int", (_mask(a) >> 8) & 0xFF)),
    ("Color.blue", lambda a: Num("int", a[0] & 0xFF)),
    ("Color.alpha", lambda a: Num("int", (_mask(a) >> 24) & 0xFF)),
    ("Color.rgb", lambda a: Num("int", wrap((a[0] << 16) | (a[1] << 8) | a[2], "int"))),
    ("Color.argb", lambda a: Num("int", wrap((a[0] << 24) | (a[1] << 16) | (a[2] << 8) | a[3], "int"))),
    ("ViewConfiguration.getLongPressTimeout", _n("int", 400)),
    ("ViewConfiguration.getTapTimeout", _n("int", 100)),
    ("ViewConfiguration.getJumpTapTimeout", _n("int", 500)),
    ("ViewConfiguration.getKeyRepeatTimeout", _n("int", 400)),
    ("ViewConfiguration.getKeyRepeatDelay", _n("int", 50)),
    ("ViewConfiguration.getZoomControlsTimeout", _n("int", 3000)),
    ("ViewConfiguration.getGlobalActionKeyTimeout", _n("int", 500)),
    ("ViewConfiguration.getDeviceGlobalActionKeyTimeout", _n("int", 500)),
    ("ViewConfiguration.getDoubleTapTimeout", _n("int", 300)),
    ("ViewConfiguration.getDoubleTapMinTime", _n("int", 40)),
    ("ViewConfiguration.getScrollDefaultDelay", _n("int", 300)),
    ("ViewConfiguration.getMaximumFlingVelocity", _n("int", 8000)),
    ("ViewConfiguration.getMinimumFlingVelocity", _n("int", 50)),
    ("TypedValue.complexToFraction", lambda a: Num("float", 0.0) if a[0] == 0 else UNK),
    ("TypedValue.complexToFloat", lambda a: Num("float", 0.0) if a[0] == 0 else UNK),
    ("AudioTrack.getMinVolume", _n("float", 0.0)),
    ("AudioTrack.getMaxVolume", _n("float", 1.0)),
    ("CdmaCellLocation.convertQuartSecToDecDegrees", lambda a: Num("double", a[0] / 3600.0)),
    ("View.MeasureSpec.getMode", lambda a: Num("int", wrap(a[0] & 0xC0000000, "int"))),
    ("View.MeasureSpec.getSize", lambda a: Num("int", wrap(a[0] & 0x3FFFFFFF, "int"))),
    ("View.MeasureSpec.makeMeasureSpec", lambda a: Num("int", wrap((a[0] & 0x3FFFFFFF) | (a[1] & 0xC0000000), "int"))),
    ("View.resolveSize", lambda a: Num("int", _resolve_size(a[0], a[1]))),
    ("View.resolveSizeAndState", lambda a: Num("int", wrap(_resolve_size(a[0], a[1]) | (a[2] & 0xFF000000), "int"))),
    ("MotionEvent.axisFromString", lambda a: Num("int", _AXIS.get(a[0], -1)) if isinstance(a[0], str) else UNK),
    ("MotionEvent.axisToString", lambda a: UNK),
    ("Long.compare", lambda a: _compare(a[0], a[1])),
    ("Integer.compare", lambda a: _compare(a[0], a[1])),
    ("Integer.compareUnsigned", lambda a: Num("int", ((_mask(a[0]) > _mask(a[1])) - (_mask(a[0]) < _mask(a[1]))))),
    ("Short.compare", lambda a: Num("int", (a[0] > a[1]) - (a[0] < a[1]))),
    ("Byte.compare", lambda a: Num("int", (a[0] > a[1]) - (a[0] < a[1]))),
    ("Float.compare", lambda a: UNK),
    ("Double.compare", lambda a: UNK),
    ("Boolean.compare", lambda a: Num("int", (a[0] is True) - (a[1] is True))),
    ("KeyEvent.getDeadChar", lambda a: Num("int", 0) if 0 in a else UNK),
    ("KeyEvent.normalizeMetaState", lambda a: Num("int", a[0])),
    ("KeyEvent.isModifierKey", lambda a: False if a[0] == 0 else UNK),
    ("KeyEvent.keyCodeFromString", lambda a: UNK),
    ("ExpandableListView.getPackedPositionType", lambda a: Num("int", 1 if int(a[0]) & (1 << 63) else 0) if _plain_int(a[0]) else UNK),
    ("ExpandableListView.getPackedPositionGroup", lambda a: Num("int", wrap((int(a[0]) >> 32) & 0x7FFFFFFF, "int")) if _plain_int(a[0]) else UNK),
    ("ExpandableListView.getPackedPositionChild", lambda a: (Num("int", int(a[0]) & 0x7FFFFFF) if int(a[0]) & (1 << 63) else Num("int", -1))
     if _plain_int(a[0]) else UNK),
    ("ExpandableListView.getPackedPositionForChild", lambda a: Num("long", wrap((1 << 63) | ((int(a[0]) & 0x7FFFFFFF) << 32) | (int(a[1]) & 0x7FFFFFF), "long"))
     if _plain_int(a[0]) and _plain_int(a[1]) else UNK),
    ("ExpandableListView.getPackedPositionForGroup", lambda a: Num("long", wrap((int(a[0]) & 0x7FFFFFFF) << 32, "long"))
     if _plain_int(a[0]) else UNK),
    ("ExpandableListView.isPackedPositionGroup", lambda a: not (int(a[0]) & (1 << 63)) if _plain_int(a[0]) else UNK),
    ("ExpandableListView.isPackedPositionChild", lambda a: bool(int(a[0]) & (1 << 63)) if _plain_int(a[0]) else UNK),
    ("View.getDefaultSize", lambda a: Num("int", a[0])),
    ("Process.getGidForName", lambda a: Num("int", -1) if a[0] == "" else UNK),
    ("Process.getUidForName", lambda a: Num("int", -1) if a[0] == "" else UNK),
    ("KeyEvent.keyCodeFromString", lambda a: Num("int", 0) if a[0] == "" else UNK),
    ("ImageFormat.getBitsPerPixel", lambda a: Num("int", -1) if a[0] == 0 else UNK),
    # measured in the app process on the emulator (probe_consts2.js)
    ("KeyEvent.getModifierMetaStateMask", _n("int", 487679)),
    ("KeyEvent.getMaxKeyCode", _n("int", 316)),
    ("ViewConfiguration.getScrollBarFadeDuration", _n("int", 250)),
    ("ViewConfiguration.getScrollFriction", _n("float", 0.015)),
    ("SystemClock.elapsedRealtimeNanos", lambda a: POSITIVE),
    ("AndroidCharacter.getMirror", lambda a: Num("char", a[0]) if (isinstance(a[0], int) and (0x30 <= a[0] <= 0x39 or 0x41 <= a[0] <= 0x7A)) else UNK),
    ("TextUtils.getTrimmedLength", lambda a: Num("int", len(a[0].strip())) if isinstance(a[0], str) else UNK),
    ("Process.getElapsedCpuTime", lambda a: POSITIVE),
    ("Process.myTid", lambda a: Bounded(1, 1 << 21)),
    ("Process.myPid", lambda a: Bounded(1, 1 << 21)),
    ("Process.myUid", lambda a: Bounded(0, 1 << 15)),
    ("ViewConfiguration.getPressedStateDuration", _n("int", 64)),
    ("View.combineMeasuredStates", lambda a: Num("int", wrap(a[0] | a[1], "int"))),
    ("PointF.length", lambda a: Num("float", math.hypot(a[0], a[1])) if isinstance(a[0], float) and isinstance(a[1], float) else UNK),
    ("Drawable.resolveOpacity", lambda a: Num("int", a[0] if a[0] > a[1] else a[1])),
    ("TextUtils.getCapsMode", lambda a: Num("int", 0) if a[0] == "" else UNK),
    ("View.MEASURED_STATE_MASK", _n("int", 0)),
    ("View.MEASURED_HEIGHT_STATE_SHIFT", _n("int", 16)),
    ("SystemClock.uptimeMillis", lambda a: POSITIVE),
    ("SystemClock.elapsedRealtime", lambda a: POSITIVE),
    ("SystemClock.currentThreadTimeMillis", lambda a: POSITIVE),
    ("System.currentTimeMillis", lambda a: POSITIVE),
    ("System.nanoTime", lambda a: POSITIVE),
]
POSITIVE = Bounded(1, 1 << 62)


def _num(v):
    return Num("int", v) if isinstance(v, int) and not isinstance(v, bool) else v


def _compare(a, b):
    a, b = _num(a), _num(b)
    hi = cmpx(">", a, b)
    lo = cmpx("<", a, b)
    if hi is UNK or lo is UNK:
        return UNK
    return Num("int", (1 if hi else 0) - (1 if lo else 0))


def cmpx(op, a, b):
    """cmp() that also decides comparisons that are certain for Bounded values."""
    r = cmp(op, a, b)
    if r is not UNK:
        return r
    if isinstance(a, Bounded) and not isinstance(b, Bounded) and as_int(b) is not None:
        lo, hi, n = a.lo, a.hi, as_int(b)
    elif isinstance(b, Bounded) and not isinstance(a, Bounded) and as_int(a) is not None:
        lo, hi, n = b.lo, b.hi, as_int(a)
        op = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}.get(op, op)
    else:
        return UNK
    if op == ">":
        return True if lo > n else (False if hi <= n else UNK)
    if op == "<":
        return True if hi < n else (False if lo >= n else UNK)
    if op == ">=":
        return True if lo >= n else (False if hi < n else UNK)
    if op == "<=":
        return True if hi <= n else (False if lo > n else UNK)
    return UNK


CONST_CALLS = {}
for _name, _f in _CONST_LIST:
    CONST_CALLS[_name] = _f

_AXIS = {"AXIS_X": 0, "AXIS_Y": 1, "AXIS_PRESSURE": 2, "AXIS_SIZE": 3, "AXIS_TOUCH_MAJOR": 4, "AXIS_TOUCH_MINOR": 5,
         "AXIS_TOOL_MAJOR": 6, "AXIS_TOOL_MINOR": 7, "AXIS_ORIENTATION": 8, "AXIS_VSCROLL": 9, "AXIS_HSCROLL": 10,
         "AXIS_Z": 11, "AXIS_RX": 12, "AXIS_RY": 13, "AXIS_RZ": 14, "AXIS_DISTANCE": 24, "AXIS_TILT": 25,
         "AXIS_RELATIVE_X": 27, "AXIS_RELATIVE_Y": 28}

CONST_FIELDS = {
    "View.VISIBLE": 0, "View.INVISIBLE": 4, "View.GONE": 8, "View.NO_ID": -1,
    "ViewGroup.VISIBLE": 0, "ViewGroup.INVISIBLE": 4, "ViewGroup.GONE": 8,
    "MotionEvent.ACTION_DOWN": 0, "MotionEvent.ACTION_UP": 1, "MotionEvent.ACTION_MOVE": 2, "MotionEvent.ACTION_CANCEL": 3,
    "MotionEvent.ACTION_OUTSIDE": 4, "MotionEvent.ACTION_POINTER_DOWN": 5, "MotionEvent.ACTION_POINTER_UP": 6,
    "MotionEvent.ACTION_HOVER_MOVE": 7, "MotionEvent.ACTION_SCROLL": 8, "MotionEvent.ACTION_HOVER_ENTER": 9,
    "MotionEvent.ACTION_HOVER_EXIT": 10, "MotionEvent.ACTION_BUTTON_PRESS": 11, "MotionEvent.ACTION_BUTTON_RELEASE": 12,
    "TypedValue.COMPLEX_UNIT_PX": 0, "TypedValue.COMPLEX_UNIT_DIP": 1, "TypedValue.COMPLEX_UNIT_SP": 2,
    "TypedValue.COMPLEX_UNIT_PT": 3, "TypedValue.COMPLEX_UNIT_IN": 4, "TypedValue.COMPLEX_UNIT_MM": 5,
    "DisplayMetrics.DENSITY_DEFAULT": 160, "DisplayMetrics.DENSITY_LOW": 120, "DisplayMetrics.DENSITY_MEDIUM": 160,
    "DisplayMetrics.DENSITY_TV": 213, "DisplayMetrics.DENSITY_HIGH": 240, "DisplayMetrics.DENSITY_XHIGH": 320,
    "DisplayMetrics.DENSITY_XXHIGH": 480, "DisplayMetrics.DENSITY_XXXHIGH": 640, "DisplayMetrics.DENSITY_NONE": 0,
    "Color.BLACK": -16777216, "Color.WHITE": -1, "Color.RED": -65536, "Color.GREEN": -16711936, "Color.BLUE": -16776961,
    "Color.YELLOW": -256, "Color.CYAN": -16711681, "Color.MAGENTA": -65281, "Color.GRAY": -7829368,
    "Color.LTGRAY": -3355444, "Color.DKGRAY": -12303292, "Color.TRANSPARENT": 0,
    "Gravity.NO_GRAVITY": 0, "Gravity.TOP": 48, "Gravity.BOTTOM": 80, "Gravity.LEFT": 3, "Gravity.RIGHT": 5,
    "Gravity.CENTER": 17, "Gravity.CENTER_VERTICAL": 16, "Gravity.CENTER_HORIZONTAL": 1, "Gravity.FILL": 119,
    "Gravity.FILL_VERTICAL": 112, "Gravity.FILL_HORIZONTAL": 7, "Gravity.CLIP_HORIZONTAL": 8, "Gravity.CLIP_VERTICAL": 128,
    "Gravity.START": 8388611, "Gravity.END": 8388613,
}

BOXED = {"Integer": "int", "Long": "long", "Short": "short", "Byte": "byte", "Character": "char"}
_FORMAT = re.compile(r"%([-#+ 0,(]*)(\d+)?(?:\.(\d+))?([a-zA-Z%])")


def java_format(fmt, args):
    if not isinstance(fmt, str):
        return UNK
    out, i, n = [], 0, len(args)

    def sub(m):
        nonlocal i
        flags, width, prec, conv = m.group(1), m.group(2), m.group(3), m.group(4)
        if conv == "%":
            return "%"
        if conv == "n":
            return "\n"
        if conv == "b":
            s = "false" if (i < n and args[i] in (False, None)) else "true"
            i += 1
        elif conv == "s" or conv == "S":
            if i >= n or args[i] is UNK:
                return "\x00"
            s = jstr(args[i])
            i += 1
            if conv == "S":
                s = s.upper()
            if prec:
                s = s[:int(prec)]
        elif conv in "dxXoe":
            if i >= n or as_int(args[i]) is None or isinstance(args[i], Bounded):
                return "\x00"
            v = as_int(args[i])
            i += 1
            neg = v < 0
            u = v & 0xFFFFFFFF if v < 0 else v
            if conv == "d":
                s = str(v)
                if neg and "0" in flags and width:
                    return "-" + str(abs(v)).zfill(int(width) - 1)
            elif conv == "o":
                s = oct(u)[2:] if v >= 0 else "-" + oct(-v)[2:]
            else:
                s = format(u, conv) if v >= 0 else "-" + format(-v, conv)
            if "," in flags:
                s = "{:,}".format(v if conv == "d" else int(s))
        elif conv in "feEgG":
            if i >= n or to_float(args[i]) is None:
                return "\x00"
            v = to_float(args[i])
            i += 1
            s = format(v, (flags.replace(",", "") or "") + (width or "") + ("." + (prec or "6")) + conv)
        elif conv == "c":
            if i >= n or as_int(args[i]) is None:
                return "\x00"
            s = chr(as_int(args[i]) & 0xFFFF)
            i += 1
        else:
            return "\x00"
        if width and ("-" in flags) and conv not in "feEgGdxXoe":
            s = s.ljust(int(width))
        return s
    return _FORMAT.sub(sub, fmt)


def math_static(meth, args):
    if meth in ("max", "min"):
        a, b = args[0], args[1]
        if isinstance(a, Num) and a.k in INTS and isinstance(b, Num) and b.k in INTS:
            return a if (as_int(a) >= as_int(b)) == (meth == "max") else b
        c = cmp("<", a, b)
        if c is UNK:
            return UNK
        if (meth == "max") == c:
            return b
        return a
    if not args:
        return UNK
    x = args[0]
    if meth == "abs":
        if not isinstance(x, Num):
            return UNK
        return Num(x.k, abs(x.v) if x.k in FLOATS else wrap(abs(x.v), x.k))
    if meth == "round":
        f = to_float(x)
        if f is None:
            return UNK
        if isinstance(x, Num) and x.k == "float":
            return Num("int", wrap(int(math.floor(f + 0.5)), "int"))
        return Num("long", wrap(int(math.floor(f + 0.5)), "long"))
    if meth in ("floor", "ceil", "rint"):
        f = to_float(x)
        if f is None:
            return UNK
        r = math.floor(f) if meth == "floor" else math.ceil(f) if meth == "ceil" else round(f)
        return Num("double", float(r))
    if meth in ("sqrt", "cbrt", "log", "log10", "exp", "sin", "cos", "tan", "atan", "toDegrees", "toRadians", "asin", "acos"):
        f = to_float(x)
        if f is None:
            return UNK
        fn = {"sqrt": math.sqrt, "cbrt": lambda v: math.copysign(abs(v) ** (1.0 / 3.0), v), "log": math.log,
              "log10": math.log10, "exp": math.exp, "sin": math.sin, "cos": math.cos, "tan": math.tan,
              "atan": math.atan, "asin": math.asin, "acos": math.acos, "toDegrees": math.degrees, "toRadians": math.radians}[meth]
        try:
            r = fn(f)
        except ValueError:
            r = float("nan")
        return Num("double", float(r))
    if meth == "signum":
        f = to_float(x)
        return UNK if f is None else Num("double", float((f > 0) - (f < 0)))
    if meth in ("pow", "atan2", "hypot"):
        a, b = to_float(args[0]), to_float(args[1])
        if a is None or b is None:
            return UNK
        return Num("double", {"pow": a ** b, "atan2": math.atan2(a, b), "hypot": math.hypot(a, b)}[meth])
    if len(args) >= 2:
        v = _ints(args[:2])
        if v is None:
            return UNK
        a, b = v
        k = "long" if any(isinstance(q, Num) and q.k == "long" for q in args[:2]) else "int"
        if b == 0 and meth in ("floorDiv", "floorMod"):
            raise JavaThrow("ArithmeticException")
        r = {"floorDiv": a // b if b else 0, "floorMod": a % b if b else 0, "addExact": a + b,
             "subtractExact": a - b, "multiplyExact": a * b}[meth]
        return Num(k, wrap(r, k))
    return UNK


def boxed_static(cls, meth, args):
    if not args:
        return UNK
    if meth in ("valueOf", "parseInt", "parseLong", "parseByte", "parseShort", "parseDouble", "parseFloat", "parseBoolean"):
        if meth == "valueOf":
            return args[0]
        if not isinstance(args[0], str):
            return UNK
        try:
            if cls in ("Float", "Double"):
                return Num("float" if cls == "Float" else "double", float(args[0].strip()))
            if cls == "Boolean":
                return args[0].strip().lower() == "true"
            v = int(args[0].strip(), 10)
            return Num(BOXED.get(cls, "int"), wrap(v, BOXED.get(cls, "int")))
        except ValueError:
            raise JavaThrow("NumberFormatException")
    if cls == "Character":
        c = as_int(args[0])
        if c is None:
            return UNK
        ch = chr(c & 0xFFFF)
        if meth == "toString":
            return ch
        if meth == "hashCode":
            return c
        if meth == "getNumericValue":
            return Num("int", int(ch) if ch.isdigit() and ch.isascii() else ord(ch.lower()) - 96 if ch.isalpha() and ch.isascii() else (ord(ch) - ord('\uFF10') if '\uFF10' <= ch <= '\uFF19' else -1 if not (0x2160 <= c <= 0x2182) else UNK))
        if meth in ("isDigit", "isLetter", "isLetterOrDigit", "isUpperCase", "isLowerCase", "isWhitespace", "isSpaceChar", "isAlphabetic", "isBmpCodePoint", "isDefined"):
            return {"isDigit": ch.isdigit(), "isLetter": ch.isalpha(), "isLetterOrDigit": ch.isalnum(),
                    "isUpperCase": ch.isupper(), "isLowerCase": ch.islower(), "isWhitespace": ch.isspace() or ch == " ",
                    "isSpaceChar": ch.isspace(), "isAlphabetic": ch.isalpha(), "isBmpCodePoint": c <= 0xFFFF,
                    "isDefined": True}[meth]
        if meth in ("toUpperCase", "toLowerCase"):
            r = ch.upper() if meth == "toUpperCase" else ch.lower()
            return Num("char", ord(r)) if len(r) == 1 else UNK
        if meth == "charCount":
            return Num("int", 1)
        if meth == "codePointAt":
            return Num("int", args[0])
        return UNK
    if cls == "Boolean":
        if meth == "hashCode":
            return Num("int", 1231 if args[0] is True else 1237)
        if meth == "toString":
            return "true" if args[0] is True else "false"
        return UNK
    if cls in ("Float", "Double"):
        k = "float" if cls == "Float" else "double"
        f = to_float(args[0])
        if meth == "isNaN":
            return f is not None and f != f
        if meth in ("floatToRawIntBits", "floatToIntBits"):
            return UNK if f is None else Num("int", wrap(struct.unpack("i", struct.pack("f", f))[0], "int"))
        if meth in ("doubleToRawLongBits", "doubleToLongBits"):
            return UNK if f is None else Num("long", wrap(struct.unpack("q", struct.pack("d", f))[0], "long"))
        if meth == "intBitsToFloat":
            v = as_int(args[0])
            return UNK if v is None else Num("float", struct.unpack("f", struct.pack("i", wrap(v, "int")))[0])
        if meth == "longBitsToDouble":
            v = as_int(args[0])
            return UNK if v is None else Num("double", struct.unpack("d", struct.pack("q", wrap(v, "long")))[0])
        if meth == "intValue":
            return cast("int", args[0])
        if meth == "toString":
            return UNK if f is None else jfloat(f)
        return UNK
    k = BOXED.get(cls, "int")
    v = as_int(args[0])
    if v is None:
        return UNK
    bits = BITS[k]
    if meth == "toString":
        if len(args) > 1 and as_int(args[1]) is not None:
            base = as_int(args[1])
            if 2 <= base <= 36:
                neg = v < 0
                u = -v if neg else v
                out = ""
                while True:
                    out = "0123456789abcdefghijklmnopqrstuvwxyz"[u % base] + out
                    u //= base
                    if u == 0:
                        break
                return ("-" if neg else "") + out
        return str(v)
    if meth == "hashCode":
        return Num("int", v)
    if meth == "signum":
        return Num("int", (v > 0) - (v < 0))
    if meth == "compare":
        w = as_int(args[1]) if len(args) > 1 else None
        return UNK if w is None else Num("int", (v > w) - (v < w))
    if meth in ("max", "min"):
        w = as_int(args[1]) if len(args) > 1 else None
        return UNK if w is None else (args[0] if (v >= w) == (meth == "max") else args[1])
    if meth == "sum":
        w = as_int(args[1]) if len(args) > 1 else None
        return UNK if w is None else Num("int", wrap(v + w, "int"))
    u = v & ((1 << bits) - 1)
    if meth == "bitCount":
        return Num("int", bin(v & ((1 << bits) - 1) if v >= 0 else u).count("1") if v >= 0 else bin(u).count("1"))
    if meth == "numberOfLeadingZeros":
        return Num("int", bits - u.bit_length())
    if meth == "numberOfTrailingZeros":
        return Num("int", bits if u == 0 else (u & -u).bit_length() - 1)
    if meth == "highestOneBit":
        return Num(k, wrap(0 if u == 0 else 1 << (u.bit_length() - 1), k))
    if meth == "lowestOneBit":
        return Num(k, wrap(u & -u, k))
    if meth == "reverse":
        return Num(k, wrap(int(format(u, "0%db" % bits)[::-1], 2), k))
    if meth == "reverseBytes":
        out = 0
        for i in range(bits // 8):
            out = (out << 8) | ((v >> (8 * i)) & 0xFF)
        return Num(k, wrap(out, k))
    if meth in ("rotateLeft", "rotateRight"):
        d = as_int(args[1]) if len(args) > 1 else None
        if d is None:
            return UNK
        d %= bits
        r = ((v << d) | ((v & ((1 << bits) - 1)) >> (bits - d))) if d else v
        if meth == "rotateRight":
            r = (((v & ((1 << bits) - 1)) >> d) | (v << (bits - d))) if d else v
        return Num(k, wrap(r, k))
    if meth in ("intValue", "longValue", "byteValue", "shortValue"):
        return cast({"intValue": "int", "longValue": "long", "byteValue": "byte", "shortValue": "short"}[meth], args[0])
    if meth in ("toHexString", "toBinaryString", "toOctalString"):
        return format(u, {"toHexString": "x", "toBinaryString": "b", "toOctalString": "o"}[meth])
    if meth in ("parseUnsignedInt", "compareUnsigned") or meth == "remainderUnsigned" or meth == "divideUnsigned":
        return UNK
    return UNK


def textutils(meth, args):
    if meth in ("getOffsetAfter", "getOffsetBefore"):
        if not isinstance(args[0], str) or as_int(args[1]) is None:
            return UNK
        s, off = args[0], as_int(args[1])
        if meth == "getOffsetAfter":
            if off == len(s):
                return Num("int", len(s))
            if off > len(s) or off < 0:
                return UNK
            return Num("int", off + 1)
        if off == 0:
            return Num("int", 0)
        if off > len(s) or off < 0:
            return UNK
        return Num("int", off - 1)
    if meth not in ("indexOf", "lastIndexOf"):
        return UNK
    if not args or not isinstance(args[0], str):
        return UNK
    s = args[0]
    target = args[1] if len(args) > 1 else UNK
    if isinstance(target, Num) and target.k == "char":
        target = chr(target.v)
    if not isinstance(target, str):
        return UNK
    start = as_int(args[2]) if len(args) > 2 and as_int(args[2]) is not None else 0
    end = as_int(args[3]) if len(args) > 3 and as_int(args[3]) is not None else len(s)
    end = min(end, len(s))
    start = max(0, start)
    if meth == "indexOf":
        if target == "":
            return Num("int", min(start, end))
        r = s.find(target, start, end)
    else:
        if target == "":
            return Num("int", start)
        r = s.rfind(target, start, end if len(args) > 3 else None) if len(args) > 2 else s.rfind(target)
        if len(args) > 2 and r != -1 and r + len(target) > end:
            r = -1
    return Num("int", r)


def string_method(s, name, args):
    if name == "length":
        return Num("int", len(s))
    if name == "isEmpty":
        return len(s) == 0
    if name == "isBlank":
        return len(s.strip()) == 0
    if name == "charAt":
        i = as_int(args[0]) if args else None
        if i is None:
            return UNK
        if 0 <= i < len(s):
            return Num("char", ord(s[i]))
        raise JavaThrow("StringIndexOutOfBounds")
    if name == "toCharArray":
        return Arr("char", [Num("char", ord(c)) for c in s])
    if name == "getBytes":
        cs = "UTF-8"
        if args and isinstance(args[0], str):
            cs = args[0]
        try:
            data = s.encode(cs, "replace")
        except LookupError:
            data = s.encode("ISO-8859-1", "replace")
        return Arr("byte", [Num("byte", b - 256 if b >= 128 else b) for b in data])
    if name == "intern":
        return s
    if name == "toString":
        return s
    if name in ("trim", "strip"):
        return s.strip()
    if name == "toUpperCase":
        return s.upper()
    if name == "toLowerCase":
        return s.lower()
    if name == "hashCode":
        return Num("int", java_hash(s))
    if name == "equals":
        return (args[0] == s) if args else False
    if name == "equalsIgnoreCase":
        return (isinstance(args[0], str) and args[0].lower() == s.lower()) if args else False
    if name == "contentEquals":
        return (args[0] == s) if args else False
    if name == "compareTo":
        if not args or not isinstance(args[0], str):
            return UNK
        o = args[0]
        for a, b in zip(s, o):
            if a != b:
                return Num("int", ord(a) - ord(b))
        return Num("int", len(s) - len(o))
    if name in ("indexOf", "lastIndexOf"):
        if not args:
            return UNK
        target = args[0]
        if isinstance(target, Num) and target.k in INTS:
            target = chr(target.v & 0xFFFF)
        if not isinstance(target, str):
            return UNK
        from_ = as_int(args[1]) if len(args) > 1 else 0
        if from_ is None:
            return UNK
        if name == "indexOf":
            return Num("int", s.find(target, max(0, from_)))
        r = s.rfind(target, 0, max(-1, from_) + len(target) + 1) if len(args) > 1 else s.rfind(target)
        return Num("int", r)
    if name == "substring":
        a = as_int(args[0]) if args else None
        b = as_int(args[1]) if len(args) > 1 else len(s)
        if a is None or b is None:
            return UNK
        if 0 <= a <= b <= len(s):
            return s[a:b]
        raise JavaThrow("StringIndexOutOfBounds")
    if name == "subSequence":
        return UNK
    if name == "concat":
        return (s + args[0]) if args and isinstance(args[0], str) else UNK
    if name in ("contains", "startsWith", "endsWith", "regionMatches"):
        if not args:
            return UNK
        if name == "contains":
            return (args[0] in s) if isinstance(args[0], str) else UNK
        if name == "startsWith":
            off = as_int(args[1]) if len(args) > 1 else 0
            return (s.startswith(args[0], off)) if isinstance(args[0], str) and off is not None else UNK
        if name == "endsWith":
            return s.endswith(args[0]) if isinstance(args[0], str) else UNK
        return UNK
    if name == "replace":
        if len(args) >= 2 and isinstance(args[0], str) and isinstance(args[1], str):
            return s.replace(args[0], args[1])
        if len(args) >= 2 and as_int(args[0]) is not None and as_int(args[1]) is not None:
            return s.replace(chr(as_int(args[0]) & 0xFFFF), chr(as_int(args[1]) & 0xFFFF))
        return UNK
    if name in ("split", "chars", "codePoints", "getBytes"):
        return UNK
    if name == "codePointAt":
        i = as_int(args[0]) if args else None
        return Num("int", ord(s[i])) if i is not None and 0 <= i < len(s) else UNK
    if name == "matches":
        return UNK
    return UNK
