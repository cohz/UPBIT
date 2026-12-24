"""Runs a small agent inside the running Upbit app and collects its messages.

Usage: python run_probe.py <agent.js> <max_seconds> <out.jsonl> <pid>
Stops at the agent's 'done' message. Exit codes: 0 done, 2 attach failed,
4 script not loaded, 5 app gone, 6 time limit.
"""
import json
import os
import sys
import threading
import time
from pathlib import Path

import frida
import frida_tools

AGENT, SECONDS, OUT, PID = sys.argv[1], float(sys.argv[2]), sys.argv[3], int(sys.argv[4])
DEVICE = "emulator-5554"
ready = threading.Event()
state = {"done": False, "loaded": False, "attached": False, "error": ""}

source = (Path(frida_tools.__file__).parent / "bridges" / "java.js").read_text(encoding="utf-8")
source += "\n" + open(AGENT, encoding="utf-8").read()
fh = open(OUT, "w", encoding="utf-8")


def on_message(message, data):
    if message.get("type") != "send":
        fh.write(json.dumps({"type": "script_error", "message": str(message)[:400]}, ensure_ascii=False) + "\n")
        state["error"] = str(message)[:300]
        ready.set()
        return
    d = message["payload"]
    fh.write(json.dumps(d, ensure_ascii=False) + "\n")
    fh.flush()
    if d.get("type") == "done":
        state["done"] = True
        ready.set()


def setup():
    try:
        device = frida.get_device(DEVICE, timeout=15)
        session = device.attach(PID)
        state["attached"] = True
        session.on("detached", lambda reason, crash: ready.set())
        script = session.create_script(source)
        script.on("message", on_message)
        script.load()
        state["loaded"] = True
    except Exception as e:
        state["error"] = str(e)[:300]
        ready.set()


t0 = time.time()
threading.Thread(target=setup, daemon=True).start()
while not state["loaded"] and not ready.is_set() and time.time() - t0 <= 90:
    time.sleep(0.5)
code = 0
if not state["loaded"]:
    code = 4 if state["attached"] else 2
    print("set-up failed: %s" % (state["error"] or "timed out"), flush=True)
else:
    while not ready.wait(1):
        if time.time() - t0 > SECONDS:
            code = 6
            break
    if not state["done"]:
        code = code or 5
fh.flush()
print("ran %.1f s, exit %d" % (time.time() - t0, code), flush=True)
os._exit(code)
