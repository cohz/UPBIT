"""Watches Upbit's public endpoints (the ones the app itself uses) and reports every change the
moment it appears: new notices, new or reclassified markets in the master, news, disclosures.

Usage: python upbit_monitor.py [--seconds N] [--log monitor_log.jsonl] [--quiet]

Only public, unauthenticated GET requests are made (about 1 request per second in total).
"""
import argparse
import datetime
import gzip
import json
import re
import sys
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
HEADERS = {"User-Agent": "okhttp/4.12.0", "Accept": "application/json", "Accept-Language": "ko-KR",
           "Quotation-Channel": "upbit-android"}
PUB = "https://pub-info.upbit.com/api/v1"
KEYWORDS = re.compile(r"신규 거래지원|디지털 자산 추가|거래지원 종료|유의 종목|에어드랍|거래 유의|입출금|점검|상장|종료")


def now_kst():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))


def get(url, timeout=10):
    """Returns (text, request milliseconds)."""
    t0 = time.time()
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return raw.decode("utf-8", "replace"), (time.time() - t0) * 1000


class Monitor:
    def __init__(self, log, quiet):
        self.log, self.quiet = open(log, "a", encoding="utf-8"), quiet
        self.state = {}
        self.tasks = []

    def say(self, text, kind="info"):
        stamp = now_kst().strftime("%H:%M:%S.%f")[:-3]
        if not self.quiet or kind != "poll":
            print("[%s] %-6s %s" % (stamp, kind, text), flush=True)
        self.log.write(json.dumps({"seen_kst": stamp, "kind": kind, "text": text}, ensure_ascii=False) + "\n")
        self.log.flush()

    def every(self, name, seconds, fn):
        self.tasks.append([name, seconds, fn, 0.0, 0])

    def run(self, seconds):
        self.deadline = time.time() + seconds if seconds else None
        self.say("monitor started: %d tasks" % len(self.tasks))
        while True:
            for task in self.tasks:
                if time.time() - task[3] >= task[1]:
                    task[3] = time.time()
                    task[4] += 1
                    try:
                        task[2]()
                    except Exception as e:  # noqa: BLE001
                        self.say("%s failed: %s" % (task[0], str(e)[:120]), "error")
            if self.deadline and time.time() > self.deadline:
                break
            time.sleep(0.2)
        counts = ", ".join("%s x%d" % (t[0], t[4]) for t in self.tasks)
        self.say("monitor stopped (%s)" % counts)


def build(m):
    def latest():
        key, text, ms = "announcements_latest", *get(PUB + "/announcements/latest?os=android")
        data = json.loads(text)["data"]
        if self_has(key) and m.state[key] != data:
            old = m.state[key]
            m.say("ANNOUNCEMENT changed %s -> %s (+%.0f ms request)" % (old.get("listed_at"), data.get("listed_at"), ms), "ALERT")
            notices()
        m.state[key] = data
        m.say("announcements/latest %s (%.0f ms)" % (data.get("listed_at"), ms), "poll")

    def notices():
        text, ms = get(PUB + "/announcements?os=android&page=1&per_page=30&category=all&is_darkmode=false")
        items = json.loads(text)["data"]["notices"]
        first = "notices" not in m.state
        known = m.state.setdefault("notices", {})
        for n in items:
            if n["id"] in known:
                continue
            known[n["id"]] = n
            if first:
                continue
            listed = datetime.datetime.fromisoformat(n["first_listed_at"])
            delay = (now_kst() - listed).total_seconds()
            kind = "ALERT" if KEYWORDS.search(n["title"]) or n.get("category") == "거래" else "new"
            m.say("NOTICE %s | %s | %s | first listed %s (seen %.0f s later) id=%s" % (
                n["category"], n["listed_at"], n["title"], n["first_listed_at"], delay, n["id"]), kind)
        if first:
            m.say("notices loaded: %d, newest %s" % (len(known), items[0]["first_listed_at"] if items else None))

    def news_latest():
        key = "news_latest"
        data = json.loads(get(PUB + "/announcements/news/latest?os=android")[0])["data"]
        if self_has(key) and m.state[key] != data:
            m.say("NEWS-ANNOUNCEMENT changed -> %s" % data.get("listed_at"), "ALERT")
        m.state[key] = data

    def master():
        text, ms = get("https://crix-static.upbit.com/v2/crix_master?nonce=%d" % int(time.time() * 1000))
        items = {c["code"]: c for c in json.loads(text)}
        old = m.state.get("master")
        m.state["master"] = items
        if old is None:
            m.say("master loaded: %d markets (%s)" % (len(items), ", ".join("%s %d" % kv for kv in sorted(
                {s: sum(1 for c in items.values() if c["marketState"] == s) for s in {c["marketState"] for c in items.values()}}.items()))))
            return
        for code, c in items.items():
            o = old.get(code)
            if o is None:
                m.say("MASTER new market %s %s state=%s listing=%s (UTC)" % (code, c["koreanName"], c["marketState"], c.get("listingDateTime")), "ALERT")
            elif any(o.get(f) != c.get(f) for f in ("marketState", "listingDateTime", "delistingDate", "delistingDateTime", "listingCountdownEnabled")):
                m.say("MASTER changed %s %s: %s" % (code, c["koreanName"], ", ".join(
                    "%s %s->%s" % (f, o.get(f), c.get(f)) for f in ("marketState", "listingDateTime", "delistingDate", "delistingDateTime", "listingCountdownEnabled") if o.get(f) != c.get(f))), "ALERT")
        for code in old:
            if code not in items:
                m.say("MASTER removed %s %s" % (code, old[code]["koreanName"]), "ALERT")
        m.say("master %d markets (%.0f ms)" % (len(items), ms), "poll")

    def coin_master():
        items = {c["code"]: c for c in json.loads(get("https://cs-hc.upbit.com/api/v1/coin_master")[0])}
        old = m.state.get("coin_master")
        m.state["coin_master"] = items
        if old is None:
            m.say("coin_master loaded: %d codes" % len(items))
            return
        for code, c in items.items():
            if code not in old:
                m.say("COIN_MASTER new code %s %s created_at %s (UTC)" % (code, c["korean_name"], c["created_at"]), "ALERT")

    def news():
        lst = json.loads(get("https://cms-news-api.upbit.com/api/v2/news")[0])["data"]["list"]
        first = "news" not in m.state
        known = m.state.setdefault("news", set())
        for n in lst:
            if n["id"] not in known:
                known.add(n["id"])
                if not first:
                    listed = datetime.datetime.fromisoformat(n["created_at"])
                    m.say("NEWS %s | %s (seen %.0f s later)" % (n["created_at"], n["title"], (now_kst() - listed).total_seconds()), "news")
        if first:
            m.say("news loaded: %d, newest %s" % (len(known), lst[0]["created_at"] if lst else None))

    def disclosure():
        data = json.loads(get("https://cms-disclosure-api.upbit.com/api/v1/disclosure?page=1&size=10")[0])["data"]
        first = "disclosure" not in m.state
        known = m.state.setdefault("disclosure", set())
        for n in data:
            if n["id"] not in known:
                known.add(n["id"])
                if not first:
                    m.say("DISCLOSURE %s | %s" % (n["createdAt"], n["title"]), "ALERT")
        if first:
            m.say("disclosures loaded: %d, newest %s" % (len(known), data[0]["createdAt"] if data else None))

    def ads():
        ads = json.loads(get("https://ads.upbit.com/ads/v1/ads")[0])
        sig = json.dumps(ads, sort_keys=True, ensure_ascii=False)
        if "ads" in m.state and m.state["ads"] != sig:
            m.say("ADS configuration changed", "ALERT")
        m.state["ads"] = sig

    def kv():
        for key in ("auto_orders", "hybrid_allow_hosts", "orderbook_view:and", "upbitbiz_app_bottom_banner"):
            value = get("https://api-manager.upbit.com/api/v1/kv/%s?nonce=%d" % (urllib.request.quote(key), int(time.time() * 1000)))[0]
            k = "kv:" + key
            if k in m.state and m.state[k] != value:
                m.say("KV changed %s" % key, "ALERT")
            m.state[k] = value

    def self_has(key):
        return key in m.state

    m.every("announcements/latest", 1.0, latest)
    m.every("announcements/news/latest", 2.0, news_latest)
    m.every("crix_master", 10.0, master)
    m.every("cms news", 30.0, news)
    m.every("cms disclosure", 60.0, disclosure)
    m.every("coin_master", 300.0, coin_master)
    m.every("ads", 300.0, ads)
    m.every("kv", 300.0, kv)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=0)
    ap.add_argument("--log", default="monitor_log.jsonl")
    ap.add_argument("--quiet", action="store_true", help="hide routine poll lines")
    args = ap.parse_args()
    m = Monitor(args.log, args.quiet)
    build(m)
    m.run(args.seconds)


if __name__ == "__main__":
    main()
