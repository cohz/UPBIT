"""Measures websocket connect + first-message latency on the app's realtime hosts."""
import asyncio, json, time, sys
import websockets

async def test(url, payload):
    t0 = time.time()
    try:
        async with websockets.connect(url, open_timeout=10, close_timeout=2) as ws:
            t_conn = time.time() - t0
            await ws.send(json.dumps(payload))
            t_send = time.time()
            msgs = 0
            t_first = None
            sample = None
            try:
                while time.time() - t0 < 8:
                    raw = await asyncio.wait_for(ws.recv(), timeout=5)
                    if t_first is None:
                        t_first = time.time() - t_send
                        sample = raw[:200]
                    msgs += 1
            except asyncio.TimeoutError:
                pass
            print("%s: connect %.0f ms, first msg %.0f ms, msgs in 8s: %d" % (url, 1000 * t_conn, 1000 * (t_first or -1), msgs))
            if sample: print("   sample:", sample[:180])
    except Exception as e:
        print("%s: ERROR %s" % (url, str(e)[:150]))

async def main():
    payload = [{"ticket": "test"}, {"type": "ticker", "codes": ["KRW-BTC"]}]
    for url in ("wss://crix-ws-first.upbit.com/websocket", "wss://crix-ws-second.upbit.com/websocket"):
        await test(url, payload)

asyncio.run(main())
