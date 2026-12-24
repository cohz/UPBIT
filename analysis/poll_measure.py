"""Polls the announcement list and crix_master_timestamp every second for a
while and records latency, new-notice detections and checksum changes."""
import json, time, urllib.request, datetime, sys

KST = datetime.timezone(datetime.timedelta(hours=9))
ANN = "https://api-manager.upbit.com/api/v1/announcements?os=android&page=1&per_page=3&category=all&is_darkmode=false"
TS = "https://crix-static.upbit.com/v2/crix_master_timestamp"
UA = {"User-Agent": "Mozilla/5.0", "Accept-Encoding": "identity"}

import gzip

def get(url):
    t0 = time.time()
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=10) as r:
        body = r.read()
    if body[:2] == bytes([0x1f, 0x8b]):
        body = gzip.decompress(body)
    return time.time() - t0, body

def now():
    return datetime.datetime.now(KST)

out = {"ann_rtt": [], "ts_rtt": [], "events": [], "ts_changes": [], "ann_polls": 0, "ts_polls": 0}
end = time.time() + float(sys.argv[1]) if len(sys.argv) > 1 else time.time() + 150
last_id = None
last_sum = None
while time.time() < end:
    try:
        rtt, body = get(ANN)
        out["ann_rtt"].append(rtt); out["ann_polls"] += 1
        d = json.loads(body)["data"]["notices"]
        top = d[0]
        if last_id is not None and top["id"] != last_id:
            out["events"].append({"at": now().strftime("%H:%M:%S.%f")[:-3], "id": top["id"],
                                  "listed_at": top["listed_at"], "title": top["title"][:60]})
        last_id = top["id"]
    except Exception as e:
        out["events"].append({"error": "ann " + str(e)[:80]})
    try:
        rtt, body = get(TS)
        out["ts_rtt"].append(rtt); out["ts_polls"] += 1
        j = json.loads(body)
        s = j.get("checksum")
        if last_sum is not None and s != last_sum:
            out["ts_changes"].append({"at": now().strftime("%H:%M:%S.%f")[:-3], "checksum": s[:10], "timestamp": j.get("timestamp")})
        last_sum = s
    except Exception as e:
        out["events"].append({"error": "ts " + str(e)[:80]})
    time.sleep(1.0)
json.dump(out, open("poll_measure.json", "w"), ensure_ascii=False)
print("polls", out["ann_polls"], out["ts_polls"], "events", len(out["events"]), "ts_changes", len(out["ts_changes"]))
