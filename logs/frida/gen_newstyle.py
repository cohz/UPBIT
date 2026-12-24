"""Writes newstyle.js with the call list embedded (callsites/newstyle_run.json)."""
import json

data = json.load(open("../callsites/newstyle_req.json", encoding="utf-8"))
template = open("newstyle.js.template", encoding="utf-8").read()
open("newstyle.js", "w", encoding="utf-8", newline="\n").write(template.replace("__DATA__", json.dumps(data)))
print("classes", len(data), "calls", sum(len(d["calls"]) for d in data))
