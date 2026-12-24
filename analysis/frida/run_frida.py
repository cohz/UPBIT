"""Runs a JS agent inside the Upbit app on the emulator with Frida and
collects the messages it sends.

Usage: python run_frida.py <agent.js> <capture_seconds> <out.jsonl> [device_id] [attach]
       With "attach", the app is started normally and attached to after a short
       wait instead of being spawned suspended (the app's native protection
       crashes under early instrumentation).
"""
import json
import sys
import time
from pathlib import Path

import frida
import frida_tools

AGENT, SECONDS, OUT = sys.argv[1], float(sys.argv[2]), sys.argv[3]
DEVICE = sys.argv[4] if len(sys.argv) > 4 else "emulator-5554"
ATTACH = len(sys.argv) > 5
PACKAGE = "com.dunamu.exchange"

import os

device = frida.get_device(DEVICE, timeout=30)
if os.environ.get("FRIDA_ADDRESS"):
    # Frida server listening on another port, reached through "adb forward".
    device = frida.get_device_manager().add_remote_device(os.environ["FRIDA_ADDRESS"])
source = (Path(frida_tools.__file__).parent / "bridges" / "java.js").read_text(encoding="utf-8")
agent = open(AGENT, encoding="utf-8").read()
if "__CLASSES__" in agent:
    # Names of the classes that carry encrypted strings (from the static scan).
    import json
    names = []
    for line in open(Path(AGENT).parent.parent / "encrypted_classes.txt", encoding="utf-8"):
        line = line.strip()
        marker = "sources" + "\\"
        if marker in line:
            names.append(line.split(marker, 1)[1].replace("\\", ".").removesuffix(".java"))
    agent = agent.replace("__CLASSES__", json.dumps(names))
source += "\n" + agent


BLOBS = [0]


def on_message(message, data):
    if data is not None:
        # Binary payloads (in-memory dex dumps) go next to the message log.
        with open("%s.%d.bin" % (OUT, BLOBS[0]), "wb") as fh:
            fh.write(data)
        BLOBS[0] += 1
    with open(OUT, "a", encoding="utf-8") as fh:
        if message.get("type") != "send":
            fh.write(json.dumps({"type": "script_error", "message": str(message)}, ensure_ascii=False) + "\n")
        else:
            payload = message["payload"]
            if payload.get("type") == "urls":
                for row in payload["rows"]:
                    fh.write(json.dumps({"type": "url", "service": row[0], "mode": row[1], "url": row[2]}, ensure_ascii=False) + "\n")
            else:
                fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
        fh.flush()


if ATTACH:
    target = sys.argv[5]
    session = device.attach(int(target) if target.isdigit() else target)
else:
    pid = device.spawn([PACKAGE])
    session = device.attach(pid)
script = session.create_script(source)
script.on("message", on_message)
script.load()
if not ATTACH:
    device.resume(pid)
time.sleep(SECONDS)
session.detach()
