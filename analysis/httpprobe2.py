"""A few follow-up GETs; prints UTF-8 safely. Usage: python httpprobe2.py"""
import json, sys, time, urllib.parse
import urllib.request, urllib.error
sys.stdout.reconfigure(encoding="utf-8")
BASE = {"Accept": "application/json", "User-Agent": "okhttp/4.12.0", "platform": "android", "Upbit-Platform": "Android", "app_version_code": "3123"}

def get(u, headers=None):
    t0 = time.time()
    try:
        req = urllib.request.Request(u, headers=headers or BASE)
        try:
            with urllib.request.urlopen(req, timeout=12) as r:
                return r.status, (time.time() - t0) * 1000, r.read(900).decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            return e.code, (time.time() - t0) * 1000, e.read(900).decode("utf-8", errors="replace")
    except Exception as e:
        return "ERR", (time.time() - t0) * 1000, str(e)[:150]

for u, h in [
    ("https://pub-info.upbit.com/api/v1/announcements?os=android&page=1&per_page=4&category=trade&is_darkmode=false", None),
    ("https://api.upbit.com/api/v1/market/all", {"User-Agent": "curl/8"}),
    ("https://api.upbit.com/api/v1/candles/minutes/1?market=KRW-BTC&count=1", {"User-Agent": "curl/8"}),
    ("https://search.upbit.com/currency/api/v1/search?keyword=" + urllib.parse.quote("비트"), None),
    ("https://ccx-public.upbit.com/info/public-api/v1/currencies", None),
    ("https://ccx-public.upbit.com/info/public-api/v1/currencies/KRW", None),
    ("https://ccx-public.upbit.com/info/public-api/v1/market/all?is_details=true", None),
    ("https://ccx.upbit.com/api/v1/market/all?is_details=true", None),
    ("https://ccx.upbit.com/api/v1/currencies", None),
    ("https://ccx.upbit.com/api/v1/currencies/KRW", None),
    ("https://ccx.upbit.com/api/v1/orders/get", None),
    ("https://ccx.upbit.com/api/v1/orders/get?market=KRW-BTC&state=wait", None),
    ("https://api-manager.upbit.com/api/v1/kv/deposit_withdrawal_desc", None),
    ("https://api-manager.upbit.com/api/v1/kv/app_update:android", None),
    ("https://api-manager.upbit.com/api/v1/kv/orderbook_view", None),
    ("https://api-manager.upbit.com/api/v1/kv/maintenance", None),
    ("https://api-manager.upbit.com/api/v1/popup_groups?screen_key=main&main=true&android=true", None),
]:
    code, ms, text = get(u, h)
    print("%s %4.0fms %s\n      %s" % (code, ms, u, text.replace("\n", " ")[:330]))
