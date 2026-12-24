"""Writes bulk job files for the Frida agent from callsites/all_calls.json.

Calls with identical class, decryptor and arguments are merged (the same
string is produced), and jobs are grouped into batches ordered by priority:
URL builders, request classes, the rest of package j, com.dunamu, other
libraries.

Usage: python gen_bulk.py [max_calls_per_batch]
Writes frida/bulk_NN.jobs.json (read by run_bulk.py) and callsites/bulk_index.json.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
FRIDA = os.path.join(HERE, "frida")
LIMIT = int(os.sys.argv[1]) if len(os.sys.argv) > 1 else 2500

BUILDERS = ("QF2f Knrm DAl I2vx D1A0 TCuz XDe2 JpZt IfNm smvs s2F qDfS Nncn XeY1 Nyp BQNX N7ao uQH FEbx ecUk fH MDrA qGSv sLz "
            "zvXO S1ER iHTN NcIy BjDb eTf0 xG2U Qsy4 plfQ aMC5 P4U9 Ocrx pZ7x bd1g jaum kzLB NrsN nIto llzo ZK1J AC DtPZ "
            "xTeD pQ6I EcBl NVn3 EBKo").split()


def priority(cls, requests):
    simple = cls.split(".")[-1]
    pkg = cls.rsplit(".", 1)[0] if "." in cls else ""
    if pkg == "j" and simple in BUILDERS:
        return 0
    if cls in requests:
        return 1
    if pkg == "j":
        return 2
    if cls.startswith("com.dunamu"):
        return 3
    return 4


def main():
    data = json.load(open(os.path.join(HERE, "callsites", "all_calls.json"), encoding="utf-8"))
    requests = set()
    rm = os.path.join(HERE, "req_map.json")
    if os.path.exists(rm):
        requests = set("j." + r["class"] for r in json.load(open(rm, encoding="utf-8")) if "\\" not in r["class"])
        requests |= set(r["path"][:-5].replace("\\", ".") for r in json.load(open(rm, encoding="utf-8")))
    jobs = {}
    for r in data:
        if not r.get("calls"):
            continue
        cls = r["class"][:-5].replace("\\", ".")
        for c in r["calls"]:
            key = (cls, c["name"], tuple(json.dumps(a) for a in c["args"]))
            job = jobs.setdefault(key, {"cls": cls, "method": c["name"], "args": c["args"], "lines": []})
            job["lines"].append(c["line"])
    types = {}
    for r in data:
        if "decryptors" not in r:
            continue
        cls = r["class"][:-5].replace("\\", ".")
        for d in r["decryptors"]:
            types[(cls, d["name"])] = d["types"]
    merged = {}
    for (cls, name, _), job in jobs.items():
        merged.setdefault((cls, name), {"cls": cls, "method": name, "types": types[(cls, name)], "calls": []})
        merged[(cls, name)]["calls"].append([job["lines"]] + job["args"])
    order = sorted(merged.values(), key=lambda j: (priority(j["cls"], requests), j["cls"], j["method"]))
    batches, cur, count = [], [], 0
    for job in order:
        cur.append(job)
        count += len(job["calls"])
        if count >= LIMIT:
            batches.append(cur)
            cur, count = [], 0
    if cur:
        batches.append(cur)
    index = []
    for i, b in enumerate(batches):
        name = "bulk_%02d" % i
        json.dump(b, open(os.path.join(FRIDA, name + ".jobs.json"), "w", encoding="utf-8"), ensure_ascii=False,
                  separators=(",", ":"))
        index.append({"name": name, "jobs": len(b), "calls": sum(len(j["calls"]) for j in b),
                      "classes": len({j["cls"] for j in b})})
    json.dump(index, open(os.path.join(HERE, "callsites", "bulk_index.json"), "w", encoding="utf-8"), indent=1)
    print("classes %d, jobs %d, unique calls %d, batches %d" % (
        len({j["cls"] for j in order}), len(order), sum(len(j["calls"]) for j in order), len(batches)))
    for row in index:
        print(row)


if __name__ == "__main__":
    main()
