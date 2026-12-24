"""Traces the interpreter over one method: statement starts, exits, errors.
Usage: python _trace.py <rel class path> <method name>"""
import sys, os
import java_eval as E
from java_exec import Java
import newstyle_args2 as N
rel, want = sys.argv[1], sys.argv[2]
text = open(os.path.join(N.BASE, rel), encoding="utf-8", errors="replace").read()
toks = E.tokenize(text)
n = len(toks)
hooks = {}
ms = []
for j in range(1, n - 1):
    if toks[j][0] == "op" and toks[j][1] == "{" and toks[j - 1][0] == "op" and toks[j - 1][1] == ")":
        k = N.matching_open(toks, j - 1)
        if k <= 0: continue
        name_tok = toks[k - 1]
        if name_tok[0] != "id" or name_tok[1] in N.CONTROL: continue
        if k >= 2 and toks[k - 2][0] == "id" and toks[k - 2][1] == "new": continue
        start = k - 2
        while start > 0:
            kd, x, _ = toks[start]
            if kd == "op" and x in (";", "{", "}"): break
            start -= 1
        header = [t for t in toks[start + 1:k - 1]]
        static = any(t[0] == "id" and t[1] == "static" for t in header)
        types = N.param_types(toks[k + 1:j - 1])
        end = N.close_index(toks, j)
        if static and types and types[-1] == "Object[]":
            hooks.setdefault(name_tok[1], types[:-1])
        ms.append((name_tok[1], j + 1, end, name_tok[2]))
nm, lo, hi, ln = [m for m in ms if m[0] == want][0]
depth = [0]
orig = Java.statement
def dbg(self, env, run):
    s = self.i
    d = depth[0]; depth[0] += 1
    try:
        orig(self, env, run)
    except Exception as e:
        print("  " * min(d, 6), "stmt", s, "L%d" % self.t[s][2], [x[1] for x in self.t[s:s + 6]], "run" if run else "skip", "-> EXC", type(e).__name__, str(e)[:60])
        depth[0] -= 1
        raise
    depth[0] = d
    if d <= 1:
        print("  " * d, "stmt", s, "L%d" % self.t[s][2], [x[1] for x in self.t[s:s + 7]], "run" if run else "skip", "-> end", self.i, "L%d" % self.t[min(self.i, len(self.t) - 1)][2], self.errors[-1:] if self.errors else "")
Java.statement = dbg
p = N.run_tokens(toks[lo:hi], {}, {}, None, hooks)
print("errors", p.errors[:20])
print("calls", p.calls[:10], "failed", p.failed[:10])
