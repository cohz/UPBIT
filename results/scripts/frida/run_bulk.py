"""Runs the remaining bulk decryptor jobs of several batches in one Frida
session (one attach per app start).

Usage: python run_bulk.py <max_seconds> <pid> [--retry] <batch> [...]
Batch jobs are frida/<batch>.jobs.json. Each batch keeps its state next to
its output file frida/<batch>.jsonl: .done marks a finished main pass,
.from is the first job index still to run, .skipped lists the jobs that were
skipped because the agent stopped responding in them (.givenup: skipped again
in the retry pass), .avoid lists "class|types" keys that must not be invoked.
Without --retry the main pass (from .from on) of every unfinished batch is
run; with --retry only the skipped jobs get their second chance.

Exit codes: 0 nothing left to do, 2 attach failed, 3 stalled (the job is in
frida/stall.json), 4 script not loaded, 5 app gone, 6 time limit.
"""
import json
import os
import sys
import threading
import time
from pathlib import Path

import frida
import frida_tools

args = [a for a in sys.argv[1:] if a != "--retry"]
RETRY = "--retry" in sys.argv
SECONDS, PID = float(args[0]), int(args[1])
BATCHES = args[2:]
H = Path(__file__).resolve().parent
SETUP_LIMIT, STALL = 90.0, 30.0
DEVICE = "emulator-5554"


def read_list(path):
    if not os.path.exists(path):
        return []
    return [int(x) for x in open(path, encoding="utf-8").read().split()]


def plan(name):
    """The jobs of one batch that have to run, with their absolute numbers."""
    jobs = json.load(open(H / (name + ".jobs.json"), encoding="utf-8"))
    out = str(H / (name + ".jsonl"))
    skipped, given = set(read_list(out + ".skipped")), set(read_list(out + ".givenup"))
    frm = read_list(out + ".from")
    frm = frm[0] if frm else 0
    avoid = [l.rstrip("\n") for l in open(out + ".avoid", encoding="utf-8") if l.strip()] \
        if os.path.exists(out + ".avoid") else []
    done = os.path.exists(out + ".done")
    if not done and os.path.exists(out) and '"type": "done"' in open(out, encoding="utf-8", errors="replace").read():
        done = True
    if RETRY:
        nums = [i for i in sorted(skipped - given) if i < len(jobs)]
    elif done:
        nums = []
    else:
        nums = [i for i in range(frm, len(jobs)) if i not in skipped]
        avoided = set(avoid)
        nums = [i for i in nums if jobs[i]["cls"] + "|" + ",".join(jobs[i]["types"]) not in avoided]
    return {"name": name, "jobs": jobs, "nums": nums, "avoid": avoid if not RETRY else []}


plans = [plan(n) for n in BATCHES]
if not any(p["nums"] for p in plans):
    print("nothing left to do", flush=True)
    os._exit(0)

source = (Path(frida_tools.__file__).parent / "bridges" / "java.js").read_text(encoding="utf-8")
source += "\n" + open(H / "bulk_agent.js", encoding="utf-8").read()

lock = threading.Lock()
state = {"last": time.time(), "plan": None, "job": -1, "done": False, "attached": 0.0, "loaded": 0.0, "error": "",
         "finished": []}
ready = threading.Event()
files = {}


def out_file(name):
    if name not in files:
        files[name] = open(H / (name + ".jsonl"), "a", encoding="utf-8")
    return files[name]


def emit(name, payload):
    fh = out_file(name)
    fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
    fh.flush()


def next_batch(script):
    """Posts the first plan with jobs left; returns False when everything was sent."""
    while plans:
        p = plans[0]
        if not p["nums"]:
            plans.pop(0)
            continue
        base = p["nums"][0]
        payload = {"batch": p["name"], "base": base, "jobs": p["jobs"][base:], "avoid": p["avoid"],
                   "only": p["nums"] if p["nums"] != list(range(base, len(p["jobs"]))) else None}
        with lock:
            state["plan"], state["job"] = p, base
            state["last"] = time.time()
        print("start %s at job %d (%d jobs)" % (p["name"], base, len(p["nums"])), flush=True)
        script.post({"type": "start", "payload": payload})
        return True
    return False


def on_message(message, data):
    with lock:
        state["last"] = time.time()
    if message.get("type") != "send":
        print("script error: %s" % str(message)[:300], flush=True)
        state["error"] = str(message)[:300]
        ready.set()
        return
    d = message["payload"]
    kind, name = d.get("type"), d.get("batch")
    if kind == "job":
        with lock:
            state["job"] = d.get("idx", -1)
        return
    if kind == "progress":
        print("  %s %s" % (name, d), flush=True)
        return
    if kind == "done":
        emit(name, d)
        if not RETRY:
            open(H / (name + ".jsonl.done"), "w").close()
        print("%s done: %s" % (name, d), flush=True)
        plans.pop(0)
        if not next_batch(script_holder[0]):
            state["done"] = True
            ready.set()
        return
    emit(name, d)


def on_detached(reason, crash):
    print("session detached: %s" % str(reason)[:200], flush=True)
    ready.set()


script_holder = [None]


def setup():
    try:
        device = frida.get_device(DEVICE, timeout=15)
        session = device.attach(PID)
        state["attached"] = time.time()
        session.on("detached", on_detached)
        script = session.create_script(source)
        script.on("message", on_message)
        script.load()
        script_holder[0] = script
        state["loaded"] = time.time()
        if not next_batch(script):
            state["done"] = True
            ready.set()
    except Exception as e:
        state["error"] = str(e)[:300]
        ready.set()


t0 = time.time()
threading.Thread(target=setup, daemon=True).start()
while not state["loaded"] and not ready.is_set() and time.time() - t0 <= SETUP_LIMIT:
    time.sleep(0.5)
if not state["loaded"]:
    print("set-up failed: %s" % (state["error"] or "timed out after %.0f s" % (time.time() - t0)), flush=True)
    os._exit(4 if state["attached"] else 2)

code = 0
while not ready.is_set():
    time.sleep(1)
    now = time.time()
    with lock:
        idle, plan, job = now - state["last"], state["plan"], state["job"]
    if state["done"]:
        break
    if idle > STALL:
        entry = plan["jobs"][job] if plan else {}
        info = {"batch": plan["name"] if plan else None, "job": job, "cls": entry.get("cls"),
                "method": entry.get("method"), "types": entry.get("types"), "secs": round(idle, 1)}
        open(H / "stall.json", "w", encoding="utf-8").write(json.dumps(info))
        code = 3
        print("no message for %.0f s while in job %s" % (idle, info), flush=True)
        break
    if now - t0 > SECONDS:
        code = 6
        print("time limit reached", flush=True)
        break
if state["done"]:
    code = 0
elif code == 0:
    code = 5
    print("session ended: %s" % (state["error"] or "app gone"), flush=True)
print("ran %.1f s, exit %d" % (time.time() - t0, code), flush=True)
os._exit(code)
