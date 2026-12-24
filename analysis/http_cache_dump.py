"""Prints the entries of an OkHttp disk cache (files <key>.0 headers, <key>.1 body).

Usage: python http_cache_dump.py <cache dir> [count] [body_chars]
"""
import glob
import gzip
import os
import sys
import zlib

d = sys.argv[1]
count = int(sys.argv[2]) if len(sys.argv) > 2 else 20
chars = int(sys.argv[3]) if len(sys.argv) > 3 else 500

entries = []
for p in glob.glob(os.path.join(d, "*.0")):
    entries.append((os.path.getmtime(p), p))
entries.sort(reverse=True)
import time
for mt, p in entries[:count]:
    body_p = p[:-2] + ".1"
    head = open(p, encoding="utf-8", errors="replace").read().split("\n")
    url = head[0] if head else "?"
    body = open(body_p, "rb").read() if os.path.exists(body_p) else b""
    enc = ""
    for h in head:
        if h.lower().startswith("content-encoding:"):
            enc = h.split(":", 1)[1].strip().lower()
    if body[:2] == b"\x1f\x8b":
        try:
            body = gzip.decompress(body)
        except Exception:
            pass
    text = body.decode("utf-8", errors="replace")
    print("=" * 100)
    print(time.strftime("%m-%d %H:%M:%S", time.localtime(mt)), os.path.basename(p)[:-2], head[2] if len(head) > 2 else "", enc)
    print(url[:300])
    print(text[:chars].replace("\n", " "))
