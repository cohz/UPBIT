"""Dumps the first binary frames of the realtime websocket as hex.

Usage: python ws_raw.py <type name> [code] [key]
"""
import asyncio
import json
import struct
import sys

import websockets

sys.stdout.reconfigure(encoding="utf-8")
URL = "wss://crix-ws-first.upbit.com/websocket"
HEADERS = {"User-Agent": "okhttp/4.12.0", "Quotation-Channel": "upbit-android", "platform": "android",
           "Upbit-Platform": "Android", "app_version_code": "3123"}


async def main():
    type_name = sys.argv[1] if len(sys.argv) > 1 else "crixTrade"
    code = sys.argv[2] if len(sys.argv) > 2 else "KRW-BTC"
    key = sys.argv[3] if len(sys.argv) > 3 else "type"
    async with websockets.connect(URL, extra_headers=HEADERS, open_timeout=10, max_size=None) as ws:
        cmd = {key: type_name, "codes": [code], "isOnlyRealtime": True, "isOnlySnapshot": True}
        await ws.send(json.dumps(cmd))
        for n in range(4):
            raw = await asyncio.wait_for(ws.recv(), timeout=10)
            if isinstance(raw, str):
                print("TEXT %s" % raw[:600])
                continue
            print("BIN %d bytes" % len(raw))
            i = 0
            while i + 5 <= len(raw):
                ln = struct.unpack(">I", raw[i:i + 4])[0]
                print("  @%d lenfield=%d typebyte=%d next=%s" % (i, ln, raw[i + 4], raw[i + 5:i + 5 + 24].hex()))
                i += 4 + ln if ln > 0 else len(raw)
            print("  head: " + raw[:160].hex(" "))
            print("  tail: " + raw[-48:].hex(" "))


asyncio.run(main())
