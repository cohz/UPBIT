"""Second pass over the app's public endpoints with the parameter formats the app uses, saving
the interesting responses under http2/ for closer inspection.

Usage: python httpprobe4.py
"""
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
SAVE = os.path.join(HERE, "http2")
os.makedirs(SAVE, exist_ok=True)
HEADERS = {"User-Agent": "okhttp/4.12.0", "Accept": "application/json", "Accept-Language": "ko-KR", "Quotation-Channel": "upbit-android",
           "platform": "android", "Upbit-Platform": "Android"}
NOW = int(time.time() * 1000)
BTC = "CRIX.UPBIT.KRW-BTC"


def fetch(url, data=None, save=None, show=200, headers=None):
    body = json.dumps(data).encode() if data else None
    h = dict(headers or HEADERS)
    if body:
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=h)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            status, hdrs, raw = resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as e:
        status, hdrs, raw = e.code, dict(e.headers), e.read()
    except Exception as e:  # noqa: BLE001
        print("FAIL %s %s" % (url[:90], str(e)[:80]))
        return None
    ms = (time.time() - t0) * 1000
    enc = (hdrs.get("Content-Encoding") or "").lower()
    if "gzip" in enc or raw[:2] == b"\x1f\x8b":
        try:
            raw = gzip.decompress(raw)
            enc = "gzip->plain"
        except OSError:
            pass
    text = raw.decode("utf-8", "replace")
    if save:
        open(os.path.join(SAVE, save), "wb").write(raw)
    cache = " ".join("%s=%s" % (k, hdrs[k]) for k in ("age", "cache-control", "cf-cache-status", "content-encoding", "last-modified") if k in hdrs)
    print("%d %7d %5.0fms %-40s %s | %s" % (status, len(raw), ms, cache[:40], url.split("//")[1][:95], " ".join(text.split())[:show]))
    return text


def main():
    C = "https://crix-api-cdn.upbit.com/v1"
    fetch(C + "/crix/recent?codes=%s&nonce=%d" % (BTC, NOW), save="crix_recent_btc.json")
    fetch(C + "/crix/masters?codes=%s&regionCode=KR&nonce=%d" % (BTC, NOW))
    fetch(C + "/crix/recent/relatedMarkets?codes=%s&nonce=%d" % (BTC, NOW))
    fetch(C + "/crix/trades/ticks?code=%s&count=3&nonce=%d" % (BTC, NOW))
    fetch(C + "/crix/candles/lines?code=%s&nonce=%d" % (BTC, NOW), show=120)
    fetch(C + "/crix/recent/prices?baseCurrencyCode=KRW&nonce=%d" % NOW, save="crix_recent_prices.json", show=120)
    for t in ("0", "1", "2", "3", "CAUTION", "WARNING"):
        fetch(C + "/crix/notice?code=%s&noticeType=%s&nonce=%d" % (BTC, t, NOW), show=260)
    fetch(C + "/crix/recent/relatedForex?codes=%s&nonce=%d" % (BTC, NOW))
    fetch("https://crix-static.upbit.com/v2/crix_master?nonce=%d" % NOW, save="crix_master.json")
    # graphql at the builder's base path
    for path in ("graphql", "api/graphql", "graphql/"):
        fetch("https://api-manager.upbit.com/" + path, {"query": "query { keyValueEntries(keys: [\"auto_orders\"]) }"}, show=300)
    fetch("https://ccx.upbit.com/api/v1/status/network/histories?currency=BTC&net_type=BTC&page=1&per=20", save="network_histories.json")
    fetch("https://ccx-public.upbit.com/info/public-api/v1/market-notices?market=%s" % BTC, show=200)
    fetch("https://datalab-static.upbit.com/platform/v1/index/candles/lines/IDX.UPBIT.UBMI/latest", show=160)
    fetch("https://api-manager.upbit.com/api/v1/laboratory?os=and", show=200)
    for name in ("upbit_android", "com.dunamu.exchange", "upbit_aos", "upbit-aos"):
        fetch("https://api-manager.upbit.com/api/v1/app_version?app_name=%s&os=android&app_version=1.39.0" % name, show=120)
    fetch("https://ccx.upbit.com/api/v1/status/network/histories?currency=ETH&net_type=ETH&page=1&per=5", show=300)
    fetch("https://cms-disclosure-api.upbit.com/api/v1/disclosure?page=1&size=50", save="disclosure.json")
    fetch("https://cms-news-api.upbit.com/api/v2/news", save="cms_news.json", show=100)
    fetch("https://cms-news-api.upbit.com/api/v2/coin-report?page=1&per_page=50", save="coin_report.json", show=100)
    fetch("https://cs-hc.upbit.com/api/v1/coin_master", save="coin_master.json", show=100)
    fetch("https://api-manager.upbit.com/api/v1/featured_contents/thread/coin_info?page=1&per_page=50", save="coin_info.json", show=100)
    fetch("https://ads.upbit.com/ads/v1/ads", save="ads.json", show=100)
    fetch("https://datalab-static.upbit.com/platform/v1/index/recent", save="index_recent.json", show=100)
    fetch("https://pub-info.upbit.com/api/v1/announcements?os=android&page=1&per_page=50&category=trade&is_darkmode=false", save="pub_announcements_trade.json", show=100)
    fetch("https://pub-info.upbit.com/api/v1/announcements?os=android&page=1&per_page=50&category=all&is_darkmode=false", save="pub_announcements_all.json", show=100)
    fetch("https://pub-info.upbit.com/api/v1/announcements/latest?os=android", save="pub_announcements_latest.json", show=300)
    fetch("https://pub-info.upbit.com/api/v1/categories?os=android", show=300)
    fetch("https://api-manager.upbit.com/api/v1/kv/auto_orders?nonce=%d" % NOW, save="kv_auto_orders.json", show=600)
    fetch("https://kr-druid-ocr.upbit.com/api/kr/ocr/v1/public_key", save="ocr_public_key.json")
    fetch("https://kr-druid-ocr.upbit.com/api/kr/ocr/v2/license/android", save="ocr_license.json")
    fetch("https://ccx-public.upbit.com/recurring-buy/api/v1/home", save="rb_home.json")
    fetch("https://ccx-public.upbit.com/recurring-buy/api/v1/currencies", save="rb_currencies.json")
    fetch("https://ccx-public.upbit.com/recurring-buy/api/v1/presets", save="rb_presets.json")
    fetch("https://search.upbit.com/currency/api/v1/cryptocurrency/search?quoteCurrencyCode=KRW&keyword=%s" % urllib.parse.quote("비트"), save="search.json")


if __name__ == "__main__":
    main()
