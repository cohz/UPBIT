# 실시간·미시구조 우위 6가지 (공개·무인증·실측)

> 전부 `api.upbit.com` / `crix-api-cdn.upbit.com` 공개 데이터로 라이브 재현·측정(2026-12-25 KST). 개별 주문자 식별은 불가(→ `orderbook-identity.md`)하나, **익명 집계 기반 구조적 우위**는 수치로 확정됐다. 로컬 시계가 서버 대비 ~1.5s 뒤처져 **절대 지연은 신뢰 불가 → 채널 비교는 동일 로컬 클럭 상대값**으로만 측정.

## EDGE 1 — 공개 WS ticker가 상태필드(상폐/유의/거래중단)를 실시간 push
`wss://api.upbit.com/websocket/v1` ticker 프레임이 매 틱 `market_state·market_warning·is_trading_suspended·delisting_date`를 실어 보냄 → 공지 폴링 전에 상태전이를 push로 받는 채널.
- 구독: `[{"ticket":"t"},{"type":"ticker","codes":["KRW-BTC"]},{"format":"DEFAULT"}]`
- 실측: 33필드 수신, `market_state='ACTIVE', market_warning='NONE', is_trading_suspended=False`. proto의 CrixMarketState/MarketEventType와 일치.
- REST 대체 채널: `crix-api-cdn.upbit.com/v1/crix/recent?codes=CRIX.UPBIT.KRW-BTC`도 `marketState/isTradingSuspended/delistingDate/marketWarning` 무인증 노출.
- 한계: "급증"류 전용 이벤트(TRADING_VOLUME_SOARING 등)는 공개 ws type엔 없음(앱 전용 바이너리). 전이 선행폭은 전이 이벤트 발생 시 표본 필요(평시엔 전이 미발생).

## EDGE 2 — WS 체결 프레임에 최우선호가(top-of-book) 번들 + seq 단조
`{"type":"trade"}` 프레임이 체결마다 `best_ask_price/size, best_bid_price/size`를 함께 제공 → orderbook 별도 구독 없이 **체결 시점의 인사이드 쿼트를 공짜·저지연**으로 동기 확보.
- 실측: KRW-BTC bid 65,152,000/0.191, ask 65,169,000/0.0021. 15초 41건 seq 역전 0(완전 단조). REST `/trades/ticks`엔 best_* **없음**(ws 전용 이점).

## EDGE 3 — 체결 tape 속도·매수/매도 볼륨 쏠림 수치화
초당 체결수 + BID/ASK 볼륨 쏠림 → 단기 모멘텀 신호.
- 실측(15s): KRW-BTC 2.7건/s, volSkew −0.62(매도 우위) / XRP +0.36 / DOGE −1.00. **건수 쏠림 ≠ 볼륨 쏠림**(BTC는 건수 ASK多지만 대형 매도볼륨 집중) → 소액 다수 vs 대형 소수 구분 가능.
- 한계: 익명 집계(주문자 ID 없음), 표본 짧음.

## EDGE 4 — 호가 임밸런스·대형벽·스푸핑 포착 + level 집계
`/v1/orderbook?level=L`의 total_ask/bid 비율로 상시 임밸런스, 레벨별 KRW 명목으로 대형벽, 수초 반복 스냅샷으로 벽 생성/취소(스푸핑) 포착.
- 실측(KRW-XRP 1Hz×10): 지속 임밸런스 bid/ask ≈ 3.25~3.35(1,060원에 상시 ~495M KRW 매수벽). snap1 매수벽 +70M KRW 추가, snap4 매도벽 −66M KRW 취소 = **수초 내 스푸핑성 추가/취소 포착**.
- `level` 버킷: KRW-BTC ask 65,162,000(틱)→65,170,000(만원)→65,200,000(십만원). `supported_levels=[0,10000,100000,1000000,10000000]`.
- 한계: ws orderbook 채널(~8프레임/s)이 REST 1Hz보다 **벽 추적 해상도 8배** → 스푸핑 포착엔 ws 권장.

## EDGE 5 — 김치/삼각 프리미엄 + 거래소 내부 코인별 괴리
KRW·USDT 마켓 + FX(`forex/recent?codes=FRX.KRWUSD`) 교차로 실시간 프리미엄. 동일 거래소 내 코인별 내재 USDT/KRW 불일치가 삼각 신호.
- 실측: FX 1,334.5 / BTC 프리미엄 +0.91%(내재 1,346.68) / ETH +1.25%(내재 1,351.12) / KRW-USDT +0.86%. → **BTC vs ETH 내재환율 0.33% 괴리**(공개값만으로 산출되는 미스프라이싱).
- 한계: FX는 기준고시(초단위 아님)라 절대 프리미엄 오차. 실현은 체결 스프레드+수수료(0.05~0.25%) 차감 후 검증 필요.

## EDGE 6 — WS push가 REST/CDN 폴링보다 ~0.4s 신선
동일 체결(같은 sequential_id)을 ws가 폴러보다 먼저 전달 → 폴링 간격 사각지대 제거(상장/급등 체결 선취).
- 실측(20s): REST−WS 중앙값 **+442ms**, CDN−WS **+412ms**(0.6s 폴 기준). 즉 폴러가 같은 체결을 ~0.4s 늦게 확인.
- 한계: 폴 간격이 지연을 지배 → "push vs poll 구조 우위"의 측정. 절대 왕복은 로컬 환경 의존.

## 종합
- **참여자 식별은 불가**(공개 L3 없음)하지만, **구조적 우위 5개(EDGE 2~6)는 지금 수치로 확정**: ws 인사이드쿼트 번들 · 체결쏠림 · 호가 임밸런스/스푸핑 · 거래소 내부 삼각괴리 · push>poll 신선도.
- EDGE 1(상태 push)은 상폐/유의/거래중단 **전이 순간**의 선행폭을 전이 이벤트가 나야 확정 가능(계속 감시 중).
