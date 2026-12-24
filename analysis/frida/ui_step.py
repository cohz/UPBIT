"""Finds tappable dialog buttons on a dumped Android screen.

Usage: python ui_step.py <ui.xml>
Prints one "text cx cy" line per candidate (allow/confirm/agree style).
"""
import re
import sys

KEYWORDS = ("허용", "확인", "동의", "게스트", "Allow")

xml = open(sys.argv[1], encoding="utf-8", errors="replace").read()
for m in re.finditer(r"<node[^>]*>", xml):
    node = m.group(0)
    text = re.search(r' text="([^"]*)"', node)
    bounds = re.search(r' bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', node)
    if not text or not bounds or not text.group(1).strip():
        continue
    label = text.group(1)
    if any(k in label for k in KEYWORDS):
        cx = (int(bounds.group(1)) + int(bounds.group(3))) // 2
        cy = (int(bounds.group(2)) + int(bounds.group(4))) // 2
        print(label.replace("\n", " ")[:40], cx, cy)
