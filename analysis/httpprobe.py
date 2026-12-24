"""GETs public Upbit endpoints with the app's headers and prints status, time and a body excerpt.
Usage: python httpprobe.py
"""
import gzip, json, sys, time
import urllib.request, urllib.error

HEADERS = {"Accept": "application/json", "User-Agent": "okhttp/4.12.0", "platform": "android", "Upbit-Platform": "Android",
           "app_version_code": "3123", "Quotation-Channel": "upbit-android"}
URLS = [
    "https://pub-info.upbit.com/api/v1/announcements?os=android&page=1&per_page=3&category=all&is_darkmode=false",
    "https://pub-info.upbit.com/api/v1/announcements?os=android&page=1&per_page=3",
    "https://pub-info.upbit.com/announcements?os=android&page=1&per_page=3",
    "https://pub-info.upbit.com/",
    "https://api-manager.upbit.com/api/v1/announcements?os=android&page=1&per_page=2&category=trade&is_darkmode=false",
    "https://ccx.upbit.com/api/v1/more-feature/api/v1/android",
    "https://ccx.upbit.com/api/v1/more-features/android",
    "https://ccx.upbit.com/more-feature/api/v1/android",
    "https://ccx.upbit.com/more-feature/api/v1",
    "https://api.upbit.com/api/v1/more-feature/api/v1/android",
    "https://api-manager.upbit.com/api/v1/more-feature/api/v1/android",
    "https://ccx-public.upbit.com/info/public-api/v1",
    "https://api-manager.upbit.com/api/graphql",
    "https://api-manager.upbit.com/api/v1/emergency_notice?os=and",
    "https://api-manager.upbit.com/api/v1/kv/hybrid_allow_hosts",
    "https://api-manager.upbit.com/api/v1/kv/upbitbiz_app_bottom_banner",
    "https://api-manager.upbit.com/api/v1/kv/orderbook_view:and",
    "https://api-manager.upbit.com/api/v1/kv/more_features",
    "https://pages.upbit.com/api/kr_status.json",
    "https://datalab-static.upbit.com/platform/v1/index/master",
    "https://crix-static.upbit.com/v2/crix_master_timestamp",
    "https://crix-static.upbit.com/v2/forexmaster",
    "https://crix-api-cdn.upbit.com/v1/crix/trends/acc_trade_price_24h?codes=CRIX.UPBIT.KRW-BTC",
    "https://search.upbit.com/currency/api/v1/search?keyword=비트",
    "https://api.upbit.com/api/v1/market/all?is_details=false",
]
for u in URLS:
    t0 = time.time()
    try:
        req = urllib.request.Request(u, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=12) as r:
                body = r.read(600)
                code, hdrs = r.status, dict(r.headers)
        except urllib.error.HTTPError as e:
            body, code, hdrs = e.read(600), e.code, dict(e.headers)
        ms = (time.time() - t0) * 1000
        text = body.decode("utf-8", errors="replace").replace("\n", " ")
        print("%s %4.0fms %s\n      %s" % (code, ms, u, text[:230]))
    except Exception as e:
        print("ERR  %s  %s" % (u, str(e)[:120]))
