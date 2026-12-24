#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
wallet_signal.py — 업비트 지갑 상태(status/wallet)를 폴링해 공지 전/동시 신호를 잡는다.

근거(실측, 2026-12-25):
- 신규상장: 상장 코인은 거래지원 공지 수주~수개월 전에 `paused` 지갑 config가 생성된다.
  예) DIA/BNB/EIGEN ETH·BNB 망 config = 2026-10-16 19:17:4x 벌크배치 → 공지는 11~12월.
  → status/network/histories 의 가장 오래된 행(paused)이 공지보다 앞선다(과거증명).
  한계: 어떤 티커가 배치에 있는지 열거하는 공개 경로가 없다 → 티커를 알아야 조회 가능.
- 상폐/유의: status/wallet 의 message 에 '**유의종목 지정' / '**거래지원 종료(예정)' 문구가 실린다.
  이 문구가 등장/변경되는 순간을 폴링하면 거래 유의/종료 공지와 동시~수분 선행으로 잡을 수 있다.

전부 공개·무인증·읽기전용 GET. 거래소에 부담 주지 않게 간격을 지킨다.

사용:
  python wallet_signal.py                         # status/wallet 메시지 변화 감시(계속)
  python wallet_signal.py --interval 10
  python wallet_signal.py --sweep TICKERS.txt     # 티커목록을 network/histories로 훑어 '상장대기(paused-only)' 후보 탐색
"""
import argparse, json, sys, time, urllib.request, datetime

WALLET = "https://ccx.upbit.com/api/v1/status/wallet"
HIST = "https://ccx.upbit.com/api/v1/status/network/histories?currency={c}&net_type={n}&page=1&per=50"
# 상폐/유의 신호로 간주할 메시지 키워드(에어드랍/라우틴 점검은 제외)
SIGNAL_KW = ("유의", "거래지원 종료", "거래 지원 종료", "상장폐지", "거래지원종료")

def get(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "upbit-wallet-signal/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

def now():
    return datetime.datetime.now().strftime("%H:%M:%S")

def is_signal(msg):
    m = (msg or "")
    return any(k in m for k in SIGNAL_KW)

def monitor(interval):
    print(f"[{now()}] status/wallet 감시 시작 (간격 {interval}s). 기준선 수집 중…", flush=True)
    base = {}
    first = True
    while True:
        try:
            data = get(WALLET)
        except Exception as e:
            print(f"[{now()}] 조회 실패: {e}", flush=True); time.sleep(interval); continue
        cur = {x["currency"]: (x.get("wallet_state"), (x.get("message") or "").strip()) for x in data}
        if first:
            base = cur
            sig = sorted(c for c, (_, m) in cur.items() if is_signal(m))
            print(f"[{now()}] 기준선 {len(cur)}개 통화. 현재 유의/종료 문구 보유: {', '.join(sig) or '없음'}", flush=True)
            first = False
        else:
            for c, (st, msg) in cur.items():
                old = base.get(c)
                if old != (st, msg):
                    tag = "🚨신규상폐/유의" if (is_signal(msg) and not (old and is_signal(old[1]))) else "변화"
                    oldtxt = f"{old[0]}/{old[1][:20]}" if old else "(신규통화)"
                    print(f"[{now()}] {tag}  {c}: {oldtxt}  ->  {st}/{msg[:40]}", flush=True)
            base = cur
        time.sleep(interval)

def sweep(path, net_guess=("ETH","BNB","SOL","TRX","XRP","SUI","APT","ADA","ATOM","NEAR")):
    """티커목록을 network/histories로 훑어 '상장대기' 서명(=최초행 paused, working 이력 없음) 탐색."""
    tickers = [t.strip().upper() for t in open(path, encoding="utf-8") if t.strip()]
    print(f"{len(tickers)}개 티커 스윕 (망 후보 {len(net_guess)}종). 간격 0.5s.", flush=True)
    for t in tickers:
        for n in net_guess:
            try:
                d = get(HIST.format(c=t, n=n))
            except Exception:
                time.sleep(0.5); continue
            h = d.get("histories") if isinstance(d, dict) else None
            if h:
                oldest = h[-1]
                states = {r.get("wallet_state") for r in h}
                # 상장대기 서명: 가장 오래된 행이 paused 이고, 아직 working 이력이 없음
                if oldest.get("wallet_state") == "paused" and "working" not in states:
                    print(f"  ★후보 {t} ({n}) 최초 {oldest.get('created_at')} paused, 이력 {sorted(states)}", flush=True)
            time.sleep(0.5)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=int, default=10)
    ap.add_argument("--sweep", metavar="TICKERS.txt")
    a = ap.parse_args()
    try:
        if a.sweep:
            sweep(a.sweep)
        else:
            monitor(a.interval)
    except KeyboardInterrupt:
        print("\n중단.")
