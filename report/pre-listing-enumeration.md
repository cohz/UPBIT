# 차기 상장 "열거" 가능성 — 메커니즘 확정 + 실전 워치리스트

> **핵심 결론**: 신규상장 선행신호(지갑 `paused` config)는 실증됐다(9개 코인). "열거 불가"는 **`histories` 경로에만** 해당하며(미지 티커는 400), **`status/wallet` 경로로는 심볼을 몰라도 선스테이징 코인을 탐지할 수 있다**(아래 §사용자가설 검증). 현재 진짜 선스테이징 후보는 0개. 조사일 2026-12-25.

## ★ 교정 — status/wallet으로 심볼 없이 선스테이징 탐지 가능 (사용자 가설 검증)
초기 판단("미지 티커 열거 불가")은 `histories`(currency+net 필수, 미지 티커 400)에만 맞다. 하지만 **`GET https://ccx.upbit.com/api/v1/status/wallet`은 심볼·crix 멤버십과 무관하게 지갑 config 보유 통화를 전부 리스트로 준다**(현재 421개). 따라서 **티커를 미리 몰라도** 이 리스트를 `market/all`과 대조해 "지갑은 있는데 거래 안 되는" 통화를 뽑으면 선스테이징 후보가 된다.

**실측(2026-12-25):** status/wallet 421통화 − 거래중 387 = **거래無 34통화**. 이 중:
- 30개 `withdraw_only` = 상폐 후 출금만 열어둔 레거시(LUNA2·DNT·HBD·ETHW·APENFT·WIN…)
- 4개 `paused` = 전부 점검/사업종료 레거시(ADD "월렛 점검", ETHF·RVC "네트워크 점검", ICZ "프로젝트 사업종료", crix에도 없음)
- → **진짜 미래상장 선스테이징 = 0개** (현재 대기 상장 없음)

**진짜 선스테이징의 식별 서명**(배치코인 histories 실측): `wallet_state=paused` + **`message=None/빈값`**, 최초행, working 이력 없음. (레거시 paused는 "점검/종료" 메시지를 가짐.) 상장 임박 시 `paused → deposit_only → working` 전이.

→ **탐지법**: status/wallet을 폴링해 `거래無 + (paused|deposit_only) + 점검류 메시지 아님`인 통화가 새로 나타나면 = **공지 전 미래상장 후보**. 심볼 사전지식 불필요. (도구: `tools/monitor/` 확장)

## 왜 미지 신규티커 열거가 불가능한가 (메커니즘)
`status/network/histories`의 응답코드 의미(재확정):
- `200` = 그 currency가 그 net에 **지갑 config 보유**
- `404 WalletConfigNotFound` = currency는 유효(crix에 존재)하나 그 net엔 config 없음
- `400 currency does not have a valid value` = **crix_master에 존재하지 않는 티커**
- `400 net_type ...` = net 문자열 무효

**결정적 사실: `network/histories`의 currency 화이트리스트 = `crix_master` 베이스 유니버스와 정확히 일치.**
- 신규 추정 티커 216개 스윕 → crix에 없는 123개는 **전부 400**, crix에 있는 것만 404/200.
- 즉 "아직 crix에 안 올라온 미지 신규코인"은 **400으로만 떨어져 존재 여부조차 질의 불가** → 열거의 근본 한계.

**현재 staged 후보도 0:**
- `crix ACTIVE지만 market/all 거래불가` 차집합 = ∅
- crix_master 미래 `listingDateTime` 0건, `PRELISTING` 상태 자체가 스키마에 없음(ACTIVE 932/DELISTED 292/PREDELISTING 10만)
- 마지막 벌크 스테이징 배치 **2026-10-16 19:17** 은 **소진 완료**(전원 12-23까지 상장)

> ⚠️ **API 스펙 변경**: `network/histories`는 이제 `page`·`per` 파라미터가 **필수**(없으면 400). 예전 `?currency=X&net_type=Y`는 더 이상 안 됨.

## ★ 선개방(pre-opening) 2층위 — 전수 실증 (2026-12-25)
업비트 상장은 **두 번 미리 연다.** 둘 다 공개 데이터로 관측됨.

**① 지갑 config 선생성 = 몇 주 전** (histories `paused` 최초행). DIA: config 2026-10-16 → 상장 12-23 = **+68일**.

**② 입금 선개방 = 거래개시 15~66분 전** (`deposit_only` → `working`). 측정한 39개 상장 코인 **100%가 거래 前 입금창을 먼저 열었다**:

| 코인 | 입금개방(deposit_only) | 거래개시(working) | 선개방 |
|---|---|---|---|
| CHIP | 2026-04-21 21:00:01 | 22:03:48 | **+66분** |
| BANK | 2026-12-15 12:09:09 | 12:39:15 | +30분 |
| DIA | 2026-12-23 16:17:38 | 16:41:45 | +24분 |
| SUSHI·TRB·SXT | 2026-12-02 14:39 | 14:56 | +17분 |
| DNA | 2026-12-23 16:27:59 | 16:41:56 | +14분 |

→ **단기 "상장 임박" 신호 존재**: `status/wallet`에서 `deposit_only`(또는 `paused`) + **미거래** 상태로 전이 = **거래개시 T−15~66분**. 심볼 사전지식 없이 폴링으로 포착(§교정의 탐지법과 동일 채널). 앞서 "분 단위 임박신호 없음"이라던 판단은 이 전수측정으로 **정정**됨.

## 확정된 선행 edge (실증)
### EDGE A — paused-config 선생성 (최강)
신규상장 코인은 거래 수일~수개월 전 지갑 config가 `paused`로 선생성. 2026-10-16 배치 리드타임: BNB +59d, DIA +68d, MEME2 +47d, ON +38d, HYPE +24d, CARDS +20d, CT +3d.
- **탐지룰**: histories에서 `paused`가 최초행이고 `working` 이력 전무 = 미거래 선생성 후보.
- **노이즈 필터**: ① 기상장 코인의 KRW추가는 기존 config 재사용(first_paused가 2024~2025) → "first_paused가 최근 + working없음"으로 필터. ② 2026-11-09 02:00→07:36 paused→working은 전 코인 공통 = 네트워크 정기점검(상장무관).

### EDGE B — crix_master 상태필드 (상폐 선행 + secondary confirm)
`crix-static.upbit.com/v2/crix_master` (gzip JSON). **PREDELISTING 라이브**(상폐 선행·정확날짜): AHT·CVC·REI→2027-01-18, WAVES→2027-01-11, INIT→2027-01-25. 보유리스크 사전회피.

### EDGE C — crix_master_timestamp 체크섬 폴링 (저비용 트리거)
`crix-static.upbit.com/v2/crix_master_timestamp` = **gzip 89바이트**. 1~3초 폴링→checksum 변하면 crix_master 재조회. 신규 staged 엔트리가 crix에 뜨는 "그 순간"을 잡는 가장 싼 센서.

### EDGE D — 1콜 ETH-probe 분류기 (열거 경계 판정)
임의 티커를 `net_type=ETH&page=1&per=3`로 1회 조회 → 400(crix無)/404(crix有·config他net)/200(ETH config有)으로 즉시 분류.

## 반증된 가설 (증거)
- **deposit_only 선행 → 거짓**: 신규코인 `deposit_only`(입금개방)는 거래개시(listingDateTime) **이후**다(DIA 개시 08:30 vs deposit_only 16:17). CT·HYPE·ON·BNB·MEME2 동일. 선행 아님.
- **datalab index master/recent**: 지수 정의/현재값만, 리밸 일정 사전노출 없음.
- **공개 전체-config 열거 엔드포인트 부재**: `ccx/currencies`=401(auth), `status/network`·`assets`=404.

## 🎯 실전 워치리스트 — KRW 추가상장 후보 79개 (라이브 열거 가능)
BTC/USDT엔 있고 KRW엔 없는 베이스(= KRW 추가상장 후보). `market/all?isDetails=true`로 재생성:
`EIGEN, LDO, SUSHI, PAXG, OCEAN, ENJ, APE, MAGIC, OSMO, TRB, RLC, FLR, ARPA, BICO, BNT, CHR, CTSI, OGN, RAD, SXT, HUMA, PEAQ, RPL, SCR, SWELL, REQ …(총 79)`
→ 이들을 EDGE A(paused-only 전환)·EDGE B(countdown True 전환)·EDGE C(checksum)로 상시감시하면 KRW 추가 공지 전 포착 가능성.

## 권고 감시 파이프라인
EDGE C(89B 폴링)로 crix 변화 트리거 → 변화시 ① `crix ACTIVE − market/all` 차집합 신규출현 / `listingDateTime` 미래값 / `PRELISTING` 출현 체크 ② 79개 KRW-add 풀을 EDGE A로 paused-only 스캔. 현재 전부 음성이나, **다음 벌크배치(10-16 19:17 같은)가 생성되는 순간 이 파이프라인이 최초 포착**한다.
