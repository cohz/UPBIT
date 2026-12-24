# 호가·체결 참여자 식별 가능성 — 심층 조사

> **결론**: 업비트 **공개 데이터에는 참여자/계정/주문 단위 식별자가 전혀 없다.** 호가는 가격레벨 집계값뿐이고, 체결은 순번(sequential_id)과 공격자 방향(ask_bid)만 준다. 모든 uuid(member/pocket/order/asset/tradeUuid)와 accessKeys는 **인증(본인 계정) 전용**이다. 조사일 2026-12-25.

## 1. 공개 호가창 (`/v1/orderbook`)
```
GET https://api.upbit.com/v1/orderbook?markets=KRW-BTC&level=0
```
- 필드: `market, timestamp, total_ask_size, total_bid_size, orderbook_units[], level`
- `orderbook_units` 단위: **`ask_price, bid_price, ask_size, bid_size`** 뿐 — 가격레벨별 **집계 수량만**. 주문 개수·주문 ID·참여자 없음.
- 앱 proto `CrixOrderbookUnit`도 동일(askPrice/bidPrice/askSize/bidSize). L3(주문별) 피드 없음.

## 2. 공개 체결 (`/v1/trades/ticks`)
```
GET https://api.upbit.com/v1/trades/ticks?market=KRW-BTC&count=200
```
- 필드: `market, trade_date/time_utc, timestamp, trade_price, trade_volume, prev_closing_price, change_price, **ask_bid**, **sequential_id**`
- **maker/taker·계정·주문ID 없음.** `sequential_id` = 체결 순번(≈ timestamp_ms × 10⁴), 참여자가 아니라 **정렬/중복제거용**.
- 얻는 주문수준 정보는 **공격자 방향(ask_bid)** 과 **순번**뿐.

## 3. proto의 식별자 필드 — 전부 전용(인증) 채널
`data/resources/realtime.proto` 전수 검색 결과 식별 uuid는 모두 **PrivateFrontModelInfo.accessKeys 가 필요한 전용 채널**에만 존재:
- `CrixOrder`: `uuid, tradeUuid, pocketUuid` — **본인 주문**
- `CrixAsset`: `assetUuid, pocketUuid` — **본인 잔고**
- 공개 `CrixTrade`: `sequentialId`뿐 (계정 아님)

## 4. uuid/member/account 쓰는 엔드포인트 — 전부 auth=true
`data/endpoints/endpoints.tsv`에서 `member_uuid/order_uuid/pocket_uuid`를 쓰는 행은 **모두 인증 필요**, 전부 본인 계정 범위:
- `ccx.upbit.com/api/v1/orders/clear/multiple` (order_uuids, PATCH, auth)
- `ccx.upbit.com/api/v1/open_api/tokens` (pocket_uuid, auth)
- `attraction.upbit.com/certifications/balance|transaction` (member_uuid_list, auth — 세무증명)
- **공개(auth=false) 엔드포인트 중 uuid/member/account/holder/whale/rank 반환: 0개.**

## 결론 — 할 수 있는 것 / 없는 것
- ❌ **불가**: "누가 얼마 걸었는지", 특정 지갑/고래의 주문 추적, 주문별 식별, 메이커/테이커 신원. (모든 메이저 거래소 공통; 공개 L3 없음)
- ✅ **가능(익명 집계)**: 공격자 방향 흐름(ask_bid tape), 호가 임밸런스·대형벽·스푸핑 패턴, 체결 순번 기반 정렬. → `microstructure-edges.md` 참조.
