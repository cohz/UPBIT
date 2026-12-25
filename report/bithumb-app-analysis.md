# 빗썸 Android 앱 분석 (base.apk v4.0.0)

> `C:\Users\USER\Desktop\bithumb_4.0.0\base.apk` (115MB, dex 10개) 문자열 기반 RE(apktool/jadx 없이 strings+zipfile). 업비트 RE와 비교관점. 조사일 2026-12-25.

## 1. 호스트
| 호스트 | 용도 |
|---|---|
| `gw.bithumb.com` | **신 API 게이트웨이**(회원/거래/입출금, 인증) |
| `api.bithumb.com` | **공개 시세 API** — 레거시 `/public/*` + **업비트 호환 `/v1/*`** |
| `wss1.bithumb.com/public`, `/stream` | **실시간 웹소켓**(시세/체결/호가) |
| `wss2.bithumb.com/wp` | 웹소켓(보조/푸시 추정) |
| `feed/m-feed.bithumb.com` | 콘텐츠 피드 | 
| `content/message/queue/perform-queue/mobile-update/fido/support.bithumb.com` | 콘텐츠·알림·큐·업데이트·FIDO·고객센터 |

(dev/qa/stage 변형 다수 — 개발환경 URL 노출)

## 2. 실시간 웹소켓 — 업비트와 동형
`wss://wss1.bithumb.com/public`(구독형, **빗썸 자체 포맷**). 채널 타입: **ticker · transaction · orderbook · orderbookdepth**, snapshot/realtime 구분, subscribe/unsubscribe.
> ⚠️ **정정(실측)**: 업비트 포맷으로 구독하려면 **`wss://ws-api.bithumb.com/websocket/v1`** 를 써야 함. `wss1.bithumb.com/public`에 업비트 포맷을 보내면 `{"status":"SUCCESS"}` ack만 주고 즉시 끊김(그쪽은 빗썸 고유 포맷 전용). `ws-api.../websocket/v1`에서 trade/orderbook 업비트 동형 수신 확인(trade엔 `ttms`, 업비트 orderbook엔 `tms`; 빗썸 orderbook엔 `tms` 없음).

## 3. ★ 업비트 호환 `/v1` API — 라이브 검증 완료
`api.bithumb.com`이 **업비트와 동일 포맷의 `/v1`** 를 제공(전부 HTTP 200 실측):
- `/v1/market/all` → `[{"market":"KRW-BTC","korean_name":"비트코인","english_name":"Bitcoin"}…]`
- `/v1/ticker?markets=KRW-BTC`, `/v1/orderbook?markets=KRW-BTC`
- **`/v1/candles/minutes/1?market=KRW-BTC&count=1`** (진짜 1분봉 — 레거시 `/public/candlestick`의 200개 캡 한계 극복)
- `/v1/trades/ticks?market=KRW-BTC&count=1`
→ **업비트용 코드·분석을 빗썸에 그대로 재사용 가능.** 교차거래소 레이턴시 분석에 결정적.

## 4. 입출금 상태 — 빗썸판 `status/wallet`
- 공개 `GET api.bithumb.com/public/assetsstatus/ALL` → **526코인** `{deposit_status, withdrawal_status}` (0/1).
- 실측: 거래중(KRW∪BTC) 491, **거래無지만 상태有 35개 = 전부 `입금0/출금1`(상폐 출금전용)**, 선개방(입금1·거래無) **0개**.
- gw(인증) `/coin-inout/*`: `deposit-address/{coin}/{networkKey}`, `info`·`info/{coin}`, `latest`, `notice/{coin}`, `emergency`, `addressBook/*`, `ars/*`, `deposit-application/*`.
- 공지: `articles/notices/pinned-and-recent`, `articles/notices/banner`.

## 5. 업비트 대비 — 상장 선행신호 관점
| | 업비트 | 빗썸 |
|---|---|---|
| 지갑 상태 소스 | `network/histories` (상태별 **타임스탬프 이력**) | `assetsstatus` (**0/1 이진 플래그**, 이력 없음) |
| 선행 리드 | config `paused` **수주 전** 관측 가능 | 입금 플래그는 **상장 임박에 flip**(짧은 리드) |
| 열거 | status/wallet로 심볼없이 전수 | assetsstatus로 심볼없이 전수(526) |
→ **빗썸은 "몇 주 전 config 타임스탬프" 같은 장기 선행신호가 없다.** 입출금 플래그 변화는 상장 직전에만 뜸. 장기 선행은 업비트 쪽이 우위.

## 6. 기타
- 차트: **TradingView v25** 번들(`assets/chart/`).
- 주문: gw `/exchange/*`(AutoSplitOrder/TWAP 등 고급주문), `/asset/*`(잔고·평단·출금가능).
- 보안: ASM(앱실드), FIDO, OCR 패키지락.

## 7. 문자열 심층 마이닝 (신규상장·보안)
- **하드코딩 시크릿 없음**(테스트 문자열뿐). 외부 호스트: posicube(OCR KYC)·ahnlab TDS(앱보안)·KB/kakao(뱅킹·간편인증)·braze/appsflyer(분석)·tradingview.
- **신규상장 내부 구조**(앱 내부·gw/인증, 공개 아님): `newCoinList`·`newCoins`·`newlyListedCoinData`·`NEWLY_LISTED_RES_IDX`·`isNewCoin`·`realTimeNewCoinRegister`·`UP_LISTING_PUSH`(상장 푸시알림 타입)·`CRYPTO_LISTING`·`_speciallaw/network/NewTokenInfo`(특금법 토큰정보).
- `/v1/market/all?isDetails=true` 공개필드 = `market, korean_name, english_name, **market_warning**`(신규코인 플래그 없음). → **신규상장 정보는 gw(인증) 쪽**이며, 업비트처럼 공개로 수주 전 노출되는 채널은 빗썸엔 안 보임.

## 결론
빗썸은 **업비트 호환 `/v1` + 동형 웹소켓**을 제공해 **교차거래소 전략을 단일 코드로** 구현 가능하고, `/v1/candles/minutes`로 **분봉 해상도 레이턴시 측정**이 가능하다. 단 **상장 선행신호의 '길이'는 업비트(수주)가 빗썸(임박)보다 우월** — 선점은 업비트 config 신호로 잡고, 체결/매도는 빗썸 `/v1`·ws로 실행하는 조합이 합리적.
