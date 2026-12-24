"""Shows why the decryptor calls of one class could not be evaluated statically.

Usage: python dbg_calls.py <class> (for example j.x5We)
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import newstyle_args2 as N  # noqa: E402

cls = sys.argv[1]
index = N.build_index()
N.INDEX = index
rel = cls.replace(".", os.sep) + ".java"
r = N.process(rel, index=index)
print(r if r is None else {k: v for k, v in r.items() if k != "calls"})
for c in (r or {}).get("calls", []):
    print("  call", c)
