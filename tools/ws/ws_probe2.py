"""Talks to the app's realtime websocket with the app's own command format and
decodes the binary frames ([4-byte big-endian length][type byte][protobuf list]).

Usage: python ws_probe2.py [seconds] [host index 0|1]
"""
import asyncio
import json
import random
import struct
import sys
import time

import websockets

sys.stdout.reconfigure(encoding="utf-8")
URLS = ["wss://crix-ws-first.upbit.com/websocket", "wss://crix-ws-second.upbit.com/websocket"]
KEYS = ["firstConnection", "secondConnection"]
UUID = "%08x-%04x-%4x-%04x-%012x" % (random.getrandbits(32), random.getrandbits(16), random.getrandbits(16) | 0x4000,
                                     (random.getrandbits(16) & 0x3FFF) | 0x8000, random.getrandbits(48))
TICKET = "upbit_android-1.39.0-" + UUID


def message(cmds):
    """The array the app sends: command objects, then the ticket, then the output format."""
    cmds = [dict(c) for c in cmds]
    cmds.append({"ticket": TICKET})
    cmds.append({"format": "PRTBUF_LIST"})
    return json.dumps(cmds)
HEADERS = {"User-Agent": "okhttp/4.12.0", "Quotation-Channel": "upbit-android", "Quotation-Ticket": "2017_cryptocurrenty_k" + UUID[:16],
           "platform": "android", "Upbit-Platform": "Android", "app_version_code": "3123"}
TYPES = {0: "forex", 1: "recentCrix", 2: "crixTrade", 3: "crixOrderbook", 4: "crixOrder", 5: "shortRecentCrix",
         6: "crixEvent", 7: "crixMyOrder", 8: "crixAsset"}
NAMES = {
    "front": {1: "code", 2: "streamType", 3: "timestamp"},
    1: {2: "tradePrice", 3: "openingPrice", 4: "highPrice", 5: "lowPrice", 6: "accTradeVolume", 7: "accBidVolume",
        8: "accTradePrice", 10: "tradeDate", 11: "tradeTime", 12: "askBid", 13: "change", 14: "tradeVolume",
        15: "tradeTimestamp", 16: "prevClosingPrice", 17: "changeRate", 18: "changePrice", 19: "signedChangeRate",
        20: "signedChangePrice", 22: "accAskVolume", 23: "accBidVolume", 24: "highest52WeekPrice", 25: "highest52WeekDate",
        26: "lowest52WeekPrice", 27: "lowest52WeekDate", 28: "marketState", 29: "marketStateForIOS", 30: "delistingDate",
        31: "marketStateForAOS", 32: "delistingDateTime", 33: "listingDate", 34: "listingDateTime", 35: "warningStatus",
        36: "marketWarning", 37: "triggerWarning", 38: "noticeWarning"},
    2: {2: "tradeDate", 3: "tradeTime", 4: "tradeTimestamp", 5: "tradePrice", 6: "tradeVolume", 7: "askBid",
        8: "prevClosingPrice", 9: "change", 10: "changePrice", 11: "sequentialId"},
    3: {2: "totalAskSize", 3: "totalBidSize", 4: "units", 5: "totalAskPrice", 6: "totalBidPrice", 7: "level"},
    6: {2: "marketEvents"},
    0: {2: "date", 3: "time", 4: "recurrenceCount", 5: "basePrice", 6: "openingPrice", 7: "highPrice", 8: "lowPrice",
        9: "change", 10: "changePrice"},
}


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
    """Returns [(field number, wire type, value)]; unknown wire types are returned as raw bytes."""
    out, i = [], 0
    while i < len(b):
        try:
            key, i = varint(b, i)
        except IndexError:
            break
        num, wt = key >> 3, key & 7
        if wt == 0:
            v, i = varint(b, i)
        elif wt == 1:
            v, i = struct.unpack("<d", b[i:i + 8])[0], i + 8
        elif wt == 2:
            ln, i = varint(b, i)
            v, i = b[i:i + ln], i + ln
        elif wt == 5:
            v, i = struct.unpack("<f", b[i:i + 4])[0], i + 4
        else:
            out.append((num, wt, b[i:i + 8].hex()))
            break
        out.append((num, wt, v))
    return out


def readable(v):
    if isinstance(v, bytes):
        try:
            return v.decode("utf-8")
        except UnicodeDecodeError:
            return "<%d bytes>" % len(v)
    return v


def dump(t, payload, limit=900):
    out = []
    for num, wt, v in fields(payload):
        if wt == 2 and num == 1:
            sub = ", ".join("%s=%s" % (NAMES["front"].get(n, "f%d" % n), readable(x)) for n, w, x in fields(v))
            out.append("front{" + sub + "}")
        elif wt == 2 and t == 6 and num == 2:
            names = {1: "eventType", 2: "message", 3: "link", 8: "details", 9: "timestamp", 10: "warningLevel"}
            for n, w, x in fields(v):
                out.append("event{" + ", ".join("%s=%s" % (names.get(nn, "f%d" % nn), readable(xx)) for nn, ww, xx in fields(x)) + "}")
        elif wt == 2 and t == 3 and num == 4:
            unit = []
            for n, w, x in fields(v):
                unit.append("%s=%s" % ({1: "askPrice", 2: "bidPrice", 3: "askSize", 4: "bidSize"}.get(n, "f%d" % n), readable(x)))
            out.append("unit{" + ", ".join(unit) + "}")
        else:
            out.append("%s=%s" % (NAMES.get(t, {}).get(num, "f%d(w%d)" % (num, wt)), readable(v)))
    return " | ".join(out)[:limit]


def frames(raw):
    """Yields (type byte, payload) records of one binary frame."""
    i = 0
    while i + 5 <= len(raw):
        ln = struct.unpack(">I", raw[i:i + 4])[0]
        yield raw[i + 4], raw[i + 5:i + 4 + ln]
        i += 4 + ln


HOST = int(sys.argv[2]) if len(sys.argv) > 2 else 0
SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 6


async def run(label, cmds, seconds=SECONDS, show=3):
    t0 = time.time()
    try:
        async with websockets.connect(URLS[HOST], extra_headers=HEADERS, open_timeout=10, close_timeout=2, max_size=None) as ws:
            t_conn = time.time() - t0
            await ws.send(message(cmds))
            t_send = time.time()
            n, first, samples, texts, per_type = 0, None, [], [], {}
            try:
                while time.time() - t_send < seconds:
                    raw = await asyncio.wait_for(ws.recv(), timeout=seconds)
                    if first is None:
                        first = time.time() - t_send
                    if isinstance(raw, str):
                        texts.append(raw[:300])
                        continue
                    if raw[:1] == b"{":
                        texts.append(raw.decode("utf-8", "replace")[:300])
                        continue
                    for t, payload in frames(raw):
                        n += 1
                        per_type[TYPES.get(t, t)] = per_type.get(TYPES.get(t, t), 0) + 1
                        if len(samples) < show:
                            samples.append("%s %s" % (TYPES.get(t, t), dump(t, payload)))
            except (asyncio.TimeoutError, websockets.ConnectionClosed) as e:
                print("   recv ended: %s" % str(e)[:120])
            print("%s: connect %.0f ms, first %.0f ms, records %d in %.0fs %s" % (
                label, 1000 * t_conn, 1000 * (first if first is not None else -1), n, seconds, per_type))
            for s in samples:
                print("   " + s)
            for s in texts[:2]:
                print("   text: " + s)
            return n > 0
    except Exception as e:  # noqa: BLE001
        print("%s: ERROR %s" % (label, str(e)[:200]))
        return False


async def main():
    ok = await run("trade", [{"type": "crixTrade", "codes": ["KRW-BTC"]}])
    if not ok:
        return
    await run("recent", [{"type": "recentCrix", "codes": ["KRW-BTC", "KRW-ETH"]}])
    await run("orderbook", [{"type": "crixOrderbook", "codes": ["KRW-BTC"]}], show=2)
    await run("orderbook L15", [{"type": "crixOrderbook", "codes": ["KRW-BTC"], "level": "15"}], show=1)
    await run("shortRecent", [{"type": "shortRecentCrix", "codes": ["KRW-BTC"]}], show=2)
    await run("event", [{"type": "crixEvent", "codes": ["KRW-BTC"]}])
    await run("forex", [{"type": "forex", "codes": ["FRX.KRWUSD"]}], show=2)
    await run("all markets trade", [{"type": "crixTrade", "codes": ["KRW-BTC", "KRW-ETH", "KRW-XRP", "KRW-SOL", "KRW-DOGE"]}])
    await run("snapshot flag", [{"type": "recentCrix", "codes": ["KRW-BTC"], "isOnlySnapshot": True}])
    await run("realtime flag", [{"type": "recentCrix", "codes": ["KRW-BTC"], "isOnlyRealtime": True}])


asyncio.run(main())
