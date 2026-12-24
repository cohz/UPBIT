"""Talks to the app's realtime websocket with the app's own command format and
decodes the binary frames ([4-byte big-endian length][type byte][protobuf]).

Usage: python ws_probe.py [key candidates, comma separated]
"""
import asyncio
import json
import struct
import sys
import time

import websockets

sys.stdout.reconfigure(encoding="utf-8")

URLS = ["wss://crix-ws-first.upbit.com/websocket", "wss://crix-ws-second.upbit.com/websocket"]
HEADERS = {"User-Agent": "okhttp/4.12.0", "Quotation-Channel": "upbit-android", "platform": "android",
           "Upbit-Platform": "Android", "app_version_code": "3123"}
TYPES = {0: "forex", 1: "recentCrix", 2: "crixTrade", 3: "crixOrderbook", 4: "crixOrder", 5: "shortRecentCrix",
         6: "crixEvent", 8: "crixAsset"}


def varint(b, i):
    r, s = 0, 0
    while True:
        c = b[i]
        i += 1
        r |= (c & 0x7F) << s
        if not c & 0x80:
            return r, i
        s += 7


def fields(b):
    out, i = [], 0
    while i < len(b):
        key, i = varint(b, i)
        num, wt = key >> 3, key & 7
        if wt == 0:
            v, i = varint(b, i)
        elif wt == 1:
            v = struct.unpack("<d", b[i:i + 8])[0]
            i += 8
        elif wt == 2:
            ln, i = varint(b, i)
            v = b[i:i + ln]
            i += ln
        elif wt == 5:
            v = struct.unpack("<f", b[i:i + 4])[0]
            i += 4
        else:
            raise ValueError("wire type %d" % wt)
        out.append((num, wt, v))
    return out


def readable(v):
    if isinstance(v, bytes):
        try:
            return v.decode("utf-8")
        except UnicodeDecodeError:
            return "<%d bytes>" % len(v)
    return v


NAMES = {
    "front": {1: "code", 2: "streamType", 3: "timestamp"},
    2: {1: "front", 2: "tradeDate", 3: "tradeTime", 4: "tradeTimestamp", 5: "tradePrice", 6: "tradeVolume", 7: "askBid",
        8: "prevClosingPrice", 9: "change", 10: "changePrice", 11: "sequentialId"},
    1: {1: "front", 2: "tradePrice", 3: "openingPrice", 4: "highPrice", 5: "lowPrice", 6: "accTradeVolume", 7: "accBidVolume",
        8: "accTradePrice", 10: "tradeDate", 11: "tradeTime", 12: "askBid", 13: "change", 14: "tradeVolume",
        15: "tradeTimestamp", 16: "prevClosingPrice", 17: "changeRate", 18: "changePrice", 19: "signedChangeRate",
        20: "signedChangePrice", 22: "accAskVolume", 23: "accBidVolume", 24: "highest52WeekPrice", 25: "highest52WeekDate",
        26: "lowest52WeekPrice", 27: "lowest52WeekDate", 28: "marketState", 29: "marketStateForIOS", 30: "delistingDate",
        31: "marketStateForAOS", 32: "delistingDateTime", 33: "listingDate", 34: "listingDateTime", 35: "warningStatus",
        36: "marketWarning", 37: "triggerWarning", 38: "noticeWarning"},
    3: {1: "front", 2: "totalAskSize", 3: "totalBidSize", 4: "units", 5: "totalAskPrice", 6: "totalBidPrice", 7: "level"},
    6: {1: "front", 2: "marketEvents"},
    0: {1: "front", 2: "date", 3: "time", 4: "recurrenceCount", 5: "basePrice", 6: "openingPrice", 7: "highPrice",
        8: "lowPrice", 9: "change", 10: "changePrice"},
}


def dump(t, payload, depth=0):
    out = []
    for num, wt, v in fields(payload):
        name = NAMES.get(t, {}).get(num) or ("front" if num == 1 else "f%d" % num)
        if wt == 2 and num == 1:
            sub = fields(v)
            out.append(name + "{" + ", ".join("%s=%s" % (NAMES["front"].get(n, "f%d" % n), readable(x)) for n, w, x in sub) + "}")
        elif wt == 2 and isinstance(v, (bytes,)) and num == 2 and t == 6:
            for n, w, x in fields(v):
                out.append("event{" + ", ".join("%s=%s" % ({1: "eventType", 2: "message", 3: "link", 8: "details", 9: "timestamp",
                                                           10: "warningLevel"}.get(nn, "f%d" % nn), readable(xx)) for nn, ww, xx in fields(x)) + "}")
        elif wt == 2 and t == 3 and num == 4:
            unit = []
            for nn, ww, xx in fields(v):
                unit.append("%s=%s" % ({1: "askPrice", 2: "bidPrice", 3: "askSize", 4: "bidSize"}.get(nn, "f%d" % nn),
                                       struct.unpack("<d", xx)[0] if isinstance(xx, bytes) and len(xx) == 8 else readable(xx)))
            out.append("unit{" + ", ".join(unit) + "}")
        else:
            out.append("%s=%s" % (name, readable(v)))
    return " | ".join(out)


async def run(url, key, type_name, codes, seconds=8):
    t0 = time.time()
    try:
        async with websockets.connect(url, extra_headers=HEADERS, open_timeout=10, close_timeout=2, max_size=None) as ws:
            t_conn = time.time() - t0
            cmd = {key: type_name, "codes": codes, "isOnlyRealtime": True, "isOnlySnapshot": True}
            await ws.send(json.dumps(cmd))
            t_send = time.time()
            n, first, samples, texts = 0, None, [], []
            try:
                while time.time() - t_send < seconds:
                    raw = await asyncio.wait_for(ws.recv(), timeout=seconds)
                    if first is None:
                        first = time.time() - t_send
                    if isinstance(raw, str):
                        texts.append(raw[:200])
                        continue
                    i = 0
                    while i + 5 <= len(raw):
                        ln = struct.unpack(">I", raw[i:i + 4])[0] - 1
                        t = raw[i + 4]
                        payload = raw[i + 5:i + 5 + ln]
                        n += 1
                        if len(samples) < 4:
                            samples.append("%s %s" % (TYPES.get(t, t), dump(t, payload)[:400]))
                        i += 5 + ln
            except (asyncio.TimeoutError, websockets.ConnectionClosed) as e:
                print("   recv ended: %s" % str(e)[:120])
            print("%s key=%r %s: connect %.0f ms, first %.0f ms, records %d in %ds" % (
                url.split("/")[2], key, type_name, 1000 * t_conn, 1000 * (first or -1), n, seconds))
            for s in samples:
                print("   " + s)
            for s in texts[:3]:
                print("   text: " + s)
            return n > 0
    except Exception as e:
        print("%s key=%r %s: ERROR %s" % (url.split("/")[2], key, type_name, str(e)[:160]))
        return False


async def main():
    keys = sys.argv[1].split(",") if len(sys.argv) > 1 else ["type"]
    url = URLS[0]
    for key in keys:
        ok = await run(url, key, "crixTrade", ["KRW-BTC"], seconds=6)
        if ok:
            print("== key %r works" % key)
            break
    for type_name, codes in (("recentCrix", ["KRW-BTC", "KRW-ETH"]), ("crixOrderbook", ["KRW-BTC"]), ("shortRecentCrix", ["KRW-BTC"]),
                             ("forex", ["FRX.KRWUSD"]), ("crixEvent", ["KRW-BTC"])):
        await run(url, "type", type_name, codes, seconds=6)


asyncio.run(main())
