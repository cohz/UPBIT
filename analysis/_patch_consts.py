p = "java_eval.py"
t = open(p, encoding="utf-8").read()
a = t.index("# Device dependent values; overridden by device_consts.json when present.")
b = t.index("def load_device_consts(path):")
new = '''# Device dependent values of the analysed emulator (probed at run time with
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


'''
t = t[:a] + new + t[b:]
reps = [
('    ("ViewConfiguration.getKeyRepeatTimeout", _n("int", 500)),\n    ("ViewConfiguration.getKeyRepeatDelay", _n("int", 500)),\n',
 '    ("ViewConfiguration.getKeyRepeatTimeout", _n("int", 400)),\n    ("ViewConfiguration.getKeyRepeatDelay", _n("int", 50)),\n'),
('    ("Long.compare", lambda a: Num("int", (a[0] > a[1]) - (a[0] < a[1]))),\n    ("Integer.compare", lambda a: Num("int", (a[0] > a[1]) - (a[0] < a[1]))),\n',
 '    ("Long.compare", lambda a: _compare(a[0], a[1])),\n    ("Integer.compare", lambda a: _compare(a[0], a[1])),\n'),
('''    ("ExpandableListView.isPackedPositionChild", lambda a: (int(a[0]) & 0x3) == 2),
]
CONST_CALLS = {}
''', '''    ("ExpandableListView.isPackedPositionChild", lambda a: (int(a[0]) & 0x3) == 2),
    ("View.getDefaultSize", lambda a: Num("int", a[0])),
    ("Process.getGidForName", lambda a: Num("int", -1) if a[0] == "" else UNK),
    ("Process.getUidForName", lambda a: Num("int", -1) if a[0] == "" else UNK),
    ("KeyEvent.keyCodeFromString", lambda a: Num("int", 0) if a[0] == "" else UNK),
    ("ImageFormat.getBitsPerPixel", lambda a: Num("int", 1) if a[0] == 0 else UNK),
    ("AndroidCharacter.getMirror", lambda a: Num("char", a[0]) if isinstance(a[0], int) and 0x30 <= a[0] <= 0x39 or 0x41 <= a[0] <= 0x7A else UNK),
    ("TextUtils.getTrimmedLength", lambda a: Num("int", len(a[0].strip())) if isinstance(a[0], str) else UNK),
    ("Process.getElapsedCpuTime", lambda a: POSITIVE),
    ("Process.myTid", lambda a: POSITIVE),
    ("Process.myPid", lambda a: POSITIVE),
    ("Process.myUid", lambda a: POSITIVE),
    ("SystemClock.uptimeMillis", lambda a: POSITIVE),
    ("SystemClock.elapsedRealtime", lambda a: POSITIVE),
    ("SystemClock.currentThreadTimeMillis", lambda a: POSITIVE),
    ("System.currentTimeMillis", lambda a: POSITIVE),
    ("System.nanoTime", lambda a: POSITIVE),
]
POSITIVE = Bounded(1, 1 << 62)


def _compare(a, b):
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
'''),
]
for old, new in reps:
    assert t.count(old) == 1, old[:60]
    t = t.replace(old, new)
open(p, "w", encoding="utf-8", newline="\n").write(t)

p = "java_evaluator.py"
t = open(p, encoding="utf-8").read()
old = '''        v = as_int(x)
        if isinstance(x, str):
            out.append(x)
        elif isinstance(x, Num) and x.k in FLOATS:
            out.append(float(x.v))
        elif v is None or isinstance(x, Bounded):
            return None
        else:
            out.append(v)
'''
new = '''        v = as_int(x)
        if isinstance(x, (str, Bounded)):
            out.append(x)
        elif isinstance(x, Num) and x.k in FLOATS:
            out.append(float(x.v))
        elif v is None:
            return None
        else:
            out.append(v)
'''
assert t.count(old) == 1
t = t.replace(old, new)
a = t.index("    def compare(self, o, a, b):")
b = t.index("    def store(self, target, v, env):")
t = t[:a] + "    def compare(self, o, a, b):\n        return E.cmpx(o, a, b)\n\n" + t[b:]
open(p, "w", encoding="utf-8", newline="\n").write(t)
print("patched")
