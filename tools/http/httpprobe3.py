"""Calls the app's public (unauthenticated) endpoints from this PC and reports status, size,
cache headers and a body snippet. Only GET requests are made (and one read-only graphql query).

Usage: python httpprobe3.py [name filter]
"""
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
UA = "okhttp/4.12.0"
HEADERS = {"User-Agent": UA, "Accept": "application/json", "Accept-Language": "ko-KR", "Quotation-Channel": "upbit-android",
           "platform": "android", "Upbit-Platform": "Android"}
NOW = int(time.time() * 1000)
Q = urllib.parse.quote

GETS = [
    # recurring-buy (ccx-public)
    ("ccx-public recurring-buy home", "https://ccx-public.upbit.com/recurring-buy/api/v1/home"),
    ("ccx-public recurring-buy presets", "https://ccx-public.upbit.com/recurring-buy/api/v1/presets"),
    ("ccx-public recurring-buy currencies", "https://ccx-public.upbit.com/recurring-buy/api/v1/currencies"),
    ("ccx-public market-notices", "https://ccx-public.upbit.com/info/public-api/v1/market-notices?market=KRW-BTC"),
    # more features (ccx)
    ("ccx more-features", "https://ccx.upbit.com/more-feature/api/v1/more-features"),
    ("ccx more-features android", "https://ccx.upbit.com/more-feature/api/v1/more-features?os=android"),
    ("ccx network histories", "https://ccx.upbit.com/api/v1/status/network/histories?currency=BTC&net_type=BTC&page=1&per_page=20"),
    ("ccx whitelists recaptcha", "https://ccx.upbit.com/api/v1/whitelists/recaptcha?app_id=upbit"),
    ("ccx carriers", "https://ccx.upbit.com/login/v1/identity_verification/carriers"),
    ("ccx currencies", "https://ccx.upbit.com/api/v1/currencies"),
    # crix (quotation cdn)
    ("crix notice", "https://crix-api-cdn.upbit.com/v1/crix/notice?code=KRW-BTC&noticeType=CAUTION&nonce=%d" % NOW),
    ("crix notice no type", "https://crix-api-cdn.upbit.com/v1/crix/notice?code=KRW-BTC&nonce=%d" % NOW),
    ("crix masters", "https://crix-api-cdn.upbit.com/v1/crix/masters?codes=KRW-BTC,KRW-ETH&regionCode=KR&nonce=%d" % NOW),
    ("crix recent prices", "https://crix-api-cdn.upbit.com/v1/crix/recent/prices?baseCurrencyCode=KRW&nonce=%d" % NOW),
    ("crix related markets", "https://crix-api-cdn.upbit.com/v1/crix/recent/relatedMarkets?codes=KRW-BTC&nonce=%d" % NOW),
    ("crix related forex", "https://crix-api-cdn.upbit.com/v1/crix/recent/relatedForex?codes=KRW-BTC&nonce=%d" % NOW),
    ("forex recent", "https://crix-api-cdn.upbit.com/v1/forex/recent?codes=FRX.KRWUSD&nonce=%d" % NOW),
    ("crix week", "https://crix-api-cdn.upbit.com/v1/crix/market/week?type=market&baseDate=20261225&nonce=%d" % NOW),
    ("crix trades ticks", "https://crix-api-cdn.upbit.com/v1/crix/trades/ticks?code=KRW-BTC&count=5&nonce=%d" % NOW),
    ("crix candles lines", "https://crix-api-cdn.upbit.com/v1/crix/candles/lines?code=KRW-BTC&nonce=%d" % NOW),
    ("crix trends change_rate", "https://crix-api-cdn.upbit.com/v1/crix/trends/change_rate?includeNonactive=false&codeOnly=false&newListingMarketEmphasis=false&regionCode=KR&nonce=%d" % NOW),
    ("crix master", "https://crix-static.upbit.com/v2/crix_master?nonce=%d" % NOW),
    # cms
    ("cms news", "https://cms-news-api.upbit.com/api/v2/news?category=blockchain"),
    ("cms news no category", "https://cms-news-api.upbit.com/api/v2/news"),
    ("cms coin-report", "https://cms-news-api.upbit.com/api/v2/coin-report?page=1&per_page=5"),
    ("cms disclosure", "https://cms-disclosure-api.upbit.com/api/v1/disclosure?page=1&size=5"),
    ("cms disclosure search", "https://cms-disclosure-api.upbit.com/api/v1/disclosure/search?query=%s&page=1&size=5" % Q("비트코인")),
    # search
    ("search", "https://search.upbit.com/currency/api/v1/cryptocurrency/search?quoteCurrencyCode=KRW&keyword=%s" % Q("비트")),
    ("search empty", "https://search.upbit.com/currency/api/v1/cryptocurrency/search?quoteCurrencyCode=KRW&keyword="),
    # datalab
    ("datalab index master", "https://datalab-static.upbit.com/platform/v1/index/master"),
    ("datalab index recent", "https://datalab-static.upbit.com/platform/v1/index/recent"),
    ("datalab index candles", "https://datalab-static.upbit.com/platform/v1/index/candles/lines/idx1/latest"),
    # ads
    ("ads", "https://ads.upbit.com/ads/v1/ads"),
    # api-manager public
    ("featured coin_info", "https://api-manager.upbit.com/api/v1/featured_contents/thread/coin_info?page=1&per_page=5"),
    ("banner groups", "https://api-manager.upbit.com/api/v1/banner_groups?screen=more_banner&os=android"),
    ("app version", "https://api-manager.upbit.com/api/v1/app_version?app_name=upbit&os=android&app_version=1.39.0"),
    ("app update required", "https://api-manager.upbit.com/api/v1/app_update/required?app_name=upbit&os=android&app_version=1.39.0"),
    ("laboratory", "https://api-manager.upbit.com/api/v1/laboratory?os=android"),
    ("kv auto_orders", "https://api-manager.upbit.com/api/v1/kv/auto_orders?nonce=%d" % NOW),
    ("kv hybrid_allow_hosts", "https://api-manager.upbit.com/api/v1/kv/hybrid_allow_hosts?nonce=%d" % NOW),
    ("kv orderbook_view:and", "https://api-manager.upbit.com/api/v1/kv/orderbook_view:and?nonce=%d" % NOW),
    ("kv upbitbiz_app_bottom_banner", "https://api-manager.upbit.com/api/v1/kv/upbitbiz_app_bottom_banner?nonce=%d" % NOW),
    # ocr / cs
    ("ocr public key", "https://kr-druid-ocr.upbit.com/api/kr/ocr/v1/public_key"),
    ("ocr license", "https://kr-druid-ocr.upbit.com/api/kr/ocr/v2/license/android"),
    ("cs coins", "https://cs-hc.upbit.com/api/v1/coins"),
    ("cs coin_master", "https://cs-hc.upbit.com/api/v1/coin_master"),
    ("cs coins v2", "https://cs-hc.upbit.com/api/v2/coins"),
    # druid listing (existence only; the report form is a POST and is not submitted)
    ("druid listing report GET", "https://kr-druid-listing.upbit.com/api/kr/listing/v1/report/coin"),
    ("druid listing root", "https://kr-druid-listing.upbit.com/api/kr/listing/v1"),
]
GRAPHQL = [("graphql keyValueEntries", "https://api-manager.upbit.com/api/graphql",
            {"query": "query { keyValueEntries(keys: [\"auto_orders\", \"hybrid_allow_hosts\", \"orderbook_view:and\", "
                      "\"upbitbiz_app_bottom_banner\"]) }"})]


def call(label, url, data=None):
    body = json.dumps(data).encode() if data else None
    headers = dict(HEADERS)
    if body:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            status, hdrs, text = resp.status, dict(resp.headers), resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        status, hdrs, text = e.code, dict(e.headers), e.read().decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        print("%-30s FAIL %s" % (label, str(e)[:100]))
        return None
    ms = (time.time() - t0) * 1000
    cache = " ".join("%s=%s" % (k, hdrs[k]) for k in ("age", "x-cache", "cf-cache-status", "cache-control", "x-apigw-cache", "server") if k in hdrs)
    snippet = " ".join(text.split())[:230]
    print("%-30s %d %6d %5.0fms %s | %s" % (label, status, len(text), ms, cache[:90], snippet))
    return text


def main():
    flt = sys.argv[1] if len(sys.argv) > 1 else ""
    for label, url in GETS:
        if flt in label:
            call(label, url)
    for label, url, data in GRAPHQL:
        if not flt or flt in label:
            call(label, url, data)


if __name__ == "__main__":
    main()
