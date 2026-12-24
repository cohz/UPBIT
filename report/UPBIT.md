# Upbit Android 앱 분석 리포트 — 정보 우위 관점

- 대상: `com.dunamu.exchange` v1.39.0 (3123)
- APK: `C:\Users\user\Desktop\Upbit\apk\upbit-1.39.0-3123.apk` (SHA-256 `d943a00359351add0d55caae6af3c4c614f0993c1efff99dcd2a11a9ff44a6f6`)
- 디컴파일 결과: `C:\Users\user\Desktop\Upbit\decompile\`
- 분석 스크립트: `C:\Users\user\.zcode\workspace\draft-bf832e45-8e35-4b05-9678-c4df287d4247\analysis\`
- 결과물·스크립트 사본: `C:\Users\user\Desktop\Upbit\results\`
- **최종 갱신 2026-12-25**: 섹션 15~22(전체 복호화, API 지도 432개, 공개 엔드포인트 실측, 웹소켓 프로토콜, 정보 우위 실측)가 맨 아래에 있다. 섹션 1~14 중 정정된 내용은 §22 참고.

---

## 1. 문자열 암호화 복호화

앱은 DexGuard 계열 보호를 사용하며, 425개 클래스가 같은 표준 복호기를 쓴다.

```
plain[k] = table[off + k] ^ 0x2D02 ^ key ^ ((k * g) mod 2^16)
g = low16(seed ^ 0xDA61B83FC6B02D02)
```

- `seed`: 클래스마다 다른 `static long` 상수
- `key`, `off`, `len`: 각 호출 지점이 넘기는 값
- 숨겨진 함수 `a(int)->long`, `c(long,long,long,int)->long`는 네이티브 런타임에 있어 Frida로 실행 중 앱을 관찰해 규칙을 도출함
- 검증: KrUrls 테이블에서 런타임에 덤프한 URL 194개 중 130개가 글자까지 일치 (나머지는 두 조각을 이어 붙인 값)

결과 파일 (`C:\Users\user\Desktop\Upbit\decompile\`):

| 파일 | 내용 |
|---|---|
| `decrypted_urls.tsv` | URL 표 226행 (호스트·서비스별) |
| `decrypted_strings_all.tsv` | 전체 복호화 문자열 2,664행 (52개 클래스) |
| `decrypted_strings.txt` | 읽기용 목록 |
| `decrypted_strings_unique.txt` | 고유 문자열 819개 |
| `decrypted_strings_newstyle.txt` | 새 형식 복호기 클래스 결과 |
| `standard_strings2.tsv` | 표준 복호기 425개 클래스 중 165개에서 얻은 1,883개 문자열 |
| `api_endpoints.tsv` | 요청 클래스별 복호화된 경로·파라미터 |

미복호화(전체의 약 0.2%): `FitModeResult`(525자), `SwipeDismissBehavior`(552자)

---

## 2. 앱 내부 API 구조 (복호화로 확보)

베이스: **`https://ccx.upbit.com/api/v1/<경로>/<액션>`**

- `/api/v1/orders/get` → 401 (경로 존재, 인증 필요)
- `/api/v1/market_status` → 401 JSON `{"error":{"name":"V1::Exceptions::Unauthorized",...,"origin":"member_uuid is not exists"}}`

복호화된 내부 엔드포인트:

| 클래스 | 경로 / 파라미터 |
|---|---|
| `GetOrders` | `orders/get` — market, markets[], state, limit, kind, page, order_by |
| `u2y0` | `announcements` — is_darkmode, os, page, per_page, category |
| `pEeG` | `crix/notice` — code, noticeType, nonce |
| `H3XD` | `more-features/android` (기능 플래그) |
| `zMft_1` | `market_status` — base_trade_fee_conditions (인증 필요) |
| `IZPx` | `popup_groups` — screen_key, main, android |
| `LTlV` | `personal_settings` — exchange_sector_tag, content, aos |
| `A4FM` | `transfers/chance` |
| `N0Iy` / `Vib0` | `withdraws` — phone, chance, currency |
| `BX7M` | `investments/assets` — currencies[] |
| `Ql3E` | `certifications` — company, TOTP, request_two_factor |
| `xVph` | `two-factors` — two_factor_type |
| `nOVW` / `xDwg` | `members` — nick, suggestion, carf |
| `ErbX` / `Rb35` | `authorize` — response_type, client_id, redirect_uri |
| `VFkX` | `network/list` — wallet_id |
| `jyNZ` | `krw_account`, `cms_account_ownership`, `bank` |
| 그 외 | `pockets/deactivate`, `subscriptions`, `settings`, `FOREXMASTER`, `ORDER`(processing, start_date, end_date) |

---

## 3. 상장 선점의 핵심: `crix_master` (공개, 인증 불필요)

```
GET https://crix-static.upbit.com/v2/crix_master
```

마켓 1,234개, 각 항목:

- `marketState`: `ACTIVE` 934 / `DELISTED` 292 / **`PREDELISTING` 8**
- **`listingDate`, `listingDateTime`, `listingCountdownEnabled`**
- `delistingDate`, `delistingDateTime`, `timestamp`, `orderUnitVersion`

실측 예 (2026-12-24 기준):

- 최근 상장 코인은 `listingDateTime` + `listingCountdownEnabled=true`
  - GEN `2026-12-24 01:00:00`
  - DNA `2026-12-23 09:30:00`
  - DIA `2026-12-23 08:30:00`
- `PREDELISTING` 8개: CVC, WAVES, AHT, REI 등 (`delistingDate` 2027-01-18)
- 앱의 상장 카운트다운 UI(`ListingCountdownUIM(hoursText=...)`, `com.dunamu.exchange.korea.listing.KoreaListingPhaseCoordinator` — Undecided/Scheduled/New/Other)가 이 데이터를 사용

### 저비용 감시용

```
GET https://crix-static.upbit.com/v2/crix_master_timestamp
→ {"timestamp":1798027846367,"checksum":"b5229370389cd0e2f199d9b71695509d"}
```

1~3초 간격으로 이 작은 응답만 폴링하다가 `checksum`이 바뀌면 `crix_master`를 받으면 된다.
새 마켓 등장 / `listingCountdownEnabled=true` / `listingDateTime` 변경 / `PREDELISTING` 전환을 즉시 감지.

**핵심 포인트**: 상장 공지는 "거래지원 안내"가 먼저 뜨고 개시 시각이 나중에 추가되는 경우가 많다(예: GEN 공지 제목 "거래지원 개시 시점 추가"). `crix_master`의 `listingDateTime`은 개시 시각이 정해지는 즉시 채워지므로 **공지 수정보다 crix_master가 먼저 보일 수 있다.**

---

## 4. 공지 API (검증됨)

```
GET https://api-manager.upbit.com/api/v1/announcements?os=android&page=1&per_page=30&category=all&is_darkmode=false
→ 200 OK (os=web도 동일)
```

- 필드: `listed_at`(현재 게시), **`first_listed_at`(최초 게시)**, `category`(거래/입출금/디지털 자산/이벤트/점검/안내), `title`, `id`, `uuid`
- 신규 상장은 `category=거래` + 제목 "신규 거래지원"
  - 예: "디아(DIA), 젠레이어(GEN), 네오소울(DNA) 신규 거래지원 안내" — first_listed `12-23 15:50` → listed `12-23 21:10`
- 공지가 수정되어도 `first_listed_at`에 최초 게시 시각이 남는다

### `crix/notice` (공개)

```
GET https://crix-api-cdn.upbit.com/v1/crix/notice?code=KRW-BTC&noticeType=DELISTING
→ 200 OK (현재 테스트 코인들은 빈 배열 [])
```

- `noticeType`은 `DELISTING` / `UNKNOWN`만 허용 (`ALL`은 400)
- 앱 코드에 `CrixNoticeType`(DELISTING, UNKNOWN)과 `noticeType`, `nonce` 파라미터가 존재

---

## 5. 푸시 구조

`gfqX`(공유 저장소) 키에서 확인:

- `KEY_FIREBASE_TOPIC_MIGRATION`
- `fcm_token_upload_timestamp`
- `KEY_NOTIFICATION_LAST_SEEN_DATE`
- `KEY_PUSH_RECEIVED`
- `fcm_token_upload_timestamp`

→ FCM 토큰 기반 푸시(`push-api.upbit.com`), 공개 토픽 구독 코드는 없음(사용자 토큰별 발송).
FCM 전달 지연이 붙으므로 **직접 폴링이 푸시보다 빠를 수 있다.**

---

## 6. 순서 우위 관점

- 체결 순서는 거래소 매칭엔진의 가격-시간 우선 → 앱 데이터로 바꿀 수 없음
- 대신 실행 속도:
  1. `crix_master`의 `listingDateTime`으로 개장 시각을 정확히 알고 대기
  2. 앱 내부 API(`ccx.upbit.com/api/v1/orders/get` 등, 로그인 토큰 필요) 또는 공개 API로 직접 주문 → UI 탭·렌더링 지연 제거
  3. 실시간 시세는 `crix-ws-first.upbit.com/websocket` / `crix-ws-second.upbit.com/websocket` 직접 구독
  4. 앱에 `quick_reorder`, `chart_cancel_and_new_order_status` 같은 차트 빠른 재주문 기능 존재

---

## 7. 그 밖의 공개 엔드포인트 (앱이 실제 호출)

- `https://pages.upbit.com/api/kr_status.json` → 점검 여부(`maintenance`), 점검 페이지, 제목
- `https://api-manager.upbit.com/api/v1/kv/hybrid_allow_hosts` → KV 설정 (기능 플래그 성격)
- `https://crix-api-cdn.upbit.com/v1/crix/trends/acc_trade_price_24h` → 시세 CDN
- `https://crix-static.upbit.com/v2/crix_master`, `crix_master_timestamp`, `forexmaster` → 마스터
- `https://datalab-static.upbit.com/platform/v1/index/master` → 인덱스 데이터
- `https://ads-content.upbit.com/` → 광고

---

## 8. 실행 순서 제안

1. `announcements` API 1~3초 폴링 (`category=거래` + "신규 거래지원"·"거래지원" 필터)
   - 목록의 `listed_at` / `first_listed_at` / `need_update_badge`로 신규·수정 공지 모두 감지
   - 상세: `GET https://api-manager.upbit.com/api/v1/announcements/{id}` (200, 본문 `body` 포함)
2. `crix_master_timestamp` 1~3초 폴링 → checksum 변경 시 `crix_master` 확인
   - 거래 개시 시각(`listingDateTime`, **UTC**) 확정, `listingCountdownEnabled`, `PREDELISTING` 전환 감지
3. `more-features/android`(기능 플래그, 호스트 미확인) 및 `api-manager.upbit.com/api/v1/kv/<key>` 모니터링
4. 로그인 토큰이 있으면 `market_status`(유의종목 등) 직접 폴링

## 9. 타이밍 실측 (2026-12-23 DIA/GEN/DNA 상장 사례)

`crix_master` 항목의 `timestamp`(KST 환산)와 공지 시각 비교:

| 종목 | 공지 게시/수정 | crix_master 항목 timestamp | crix_master `listingDateTime` | 공지의 거래 개시 시각 |
|---|---|---|---|---|
| DIA | first_listed 12-23 15:50:00 | 12-23 16:44:52 | 12-23 08:30:00 (UTC) | 12-23 17:30 KST |
| DNA | first_listed 12-23 15:50:00 | 12-23 16:45:08 | 12-23 09:30:00 (UTC) | 12-23 18:30 KST |
| GEN | listed 12-23 21:10:08 (개시 시점 변경) | 12-23 21:10:41 | 12-24 01:00:00 (UTC) | 12-24 10:00 KST |

- `listingDateTime`은 **UTC** (DIA 08:30 UTC = 17:30 KST 등 공지와 일치)
- crix_master는 공지보다 **늦게** 갱신됨: GEN은 공지 수정 21:10:08 → crix_master 21:10:41 (**33초 뒤**), DIA/DNA는 공지 15:50 → crix_master 16:44~16:45 (**약 55분 뒤**)
- → **가장 빠른 공개 신호는 announcements API**, crix_master는 개시 시각·카운트다운·상태 확인용
- GEN 개시 시각은 공지에서 18:30 → 21:30 → 다음날 10:00 KST로 두 번 변경됨 → 공지 수정 감지가 중요

## 10. 신규 상장 주문 제한 규칙 (공지 본문에서 확인)

공지 상세 `body`에 명시된 신규 상장 초기 규칙:

- 매수 제한: 거래 지원 이후 약 **5분간 매수 주문 제한**
- 최저 매도가 제한: 거래 지원 이후 약 5분간 전일 종가 대비 **-10% 이하 매도 주문 제한**
- 주문 타입 제한: 거래 지원 이후 약 **2시간 동안 지정가 주문 외 모든 타입·조건 주문 제한**
- 입출금: 공지 게시 시점으로부터 1시간 30분 이내 개시, 거래 개시 시각은 공지에 명시
- (전일 종가·최근 시세 표가 공지 본문에 포함됨)

## 11. 더 깊이 가려면 필요한 것

- **푸시 도착 시각 기록**: 실제 폰에서 상장 푸시가 온 시각을 기록해 두면, 공지 `listed_at`·폴링 감지 시각과 비교해 "폴링이 푸시보다 몇 초 빠른가"를 실측 가능
- **로그인 토큰 또는 Upbit API 키**: 인증이 필요한 앱 API(`orders/get`, `market_status`)와 `more-features/android` 호스트 확인, 주문 자동화 테스트에 필요
- **로그인 상태에서 HTTP Toolkit(에뮬레이터 설치됨) 캡처**: 앱에서 공지·상장·더보기 화면을 열 때의 요청을 캡처하면 미복원 경로(`cms-news-api`, `cms-disclosure-api`, `attraction`, `contents-twitter`, `more-features` 호스트) 확보 가능
- 위 셋 다 없어도 공개 API 폴링 봇은 바로 만들 수 있음

## 12. 한계 / 남은 것

- 공지·crix_master·푸시 중 무엇이 먼저 갱신되는지는 위 표로 일부 확인(공지가 먼저) — 푸시와의 비교는 실측 필요
- `more-features/android` 호스트 미확인 (api-manager/ccx/ccx-public/crix-api-cdn에서 404)
- `cms-news-api.upbit.com`, `cms-disclosure-api.upbit.com`, `contents-twitter.upbit.com`, `attraction.upbit.com` 경로 미복원 (호스트만 확보)
- 미복호화 테이블 2개: `FitModeResult`(525자), `SwipeDismissBehavior`(552자)
- 모든 수집 대상은 공개 엔드포인트 → "초 단위 속도 우위 + 알림 자동화"이지 독점 정보는 아님

## 13. 추가: 새 형식 요청 클래스 런타임 복호화 (2차)

요청 클래스 432개 중 표준 복호기는 33개뿐이고 **399개는 새 형식 복호기**
(`a(byte[],int,char[],int[])`, `a(int[],boolean,byte[])`, `a(int,int[])`, `a(int,byte,int,int,short)` 등)를 쓴다.
이 중 154개 클래스의 호출 인자 562개를 소스에서 계산하고, Frida로 앱의 복호기를 직접 호출해
**87개 클래스에서 312개 문자열**(중복 제거 243개)을 추가 확보했다 → `api_endpoints_newstyle.tsv`

추가로 드러난 내부 API 경로·파라미터(경로 조각 순서대로):

| 클래스 | 문자열 (경로 / 파라미터) |
|---|---|
| `i8Oa` | `v2` / `news` / `category` → **/v2/news** (CmsNews 계열) |
| `a40L` | `orders` / `clear` / `filtered` / `markets[]` / `order_by` / `ASC` → **/api/v1/orders/clear** |
| `A9ht`, `zyoZ` | `qna` / `add` / `question_id` / `content` |
| `AWde` | `certifications` / `two_factor_auths` / `supportable_two_factors` |
| `a5gT`, `bRrC` | `certifications` / `krw_account` / `cms_account` / `delete` / `authy` / `company` / `fds` |
| `KbbB` | `certifications` / `krw_account` / `cms_account_ars` / `request` / `tx_id` / `async_token` |
| `gJIw`, `hGJK`, `k06h`, `mtL3` | `investments` / `events` / `by-pocket`(또는 `by-member`) / `chart-trades` / `event_at_start` / `event_at_end` / `currency` / `nft` |
| `BKE7`, `sgtw` | `v2` / `notification-settings` / `general`, `v1` / `notification-settings` / `do-not-disturb` |
| `Cgup` | `app_update` / `app_version` / `os` / `model` / `os_version` |
| `ExYO` | `cryptocurrency` / `search` / `quoteCurrencyCode` / `keyword` |
| `Fsqy` | `configs` / `latest` / `market` |
| `OuUF` | `crix` / `recent` / `prices` / `baseCurrencyCode` |
| `MAko`, `oTtg` | `open_api` / `tokens` / `pocket_uuid`, `tx_id` / `access_keys` / `trusted_ip_list` |
| `Piiz`, `PhDx`, `k254`, `y6qW` | `member_settings` / `cash_receipt` / `confirmation`, `members` / `settings`, `members` / `terms_agreement` / `token` / `term` / `two_factor_type` |
| `Ow1I` | `workflows` / `fund_password_and_totp` / `verify` / `workflow_txid` / `fund_password` / `security_token` |
| `H2qD`, `q7QY`, `sL7`, `q7QY` | `bank_kycx` / `bank_account_status` / `third_party_terms_agreed`, `account` / `cms` / `ownership` / `otp`, `ownership` / `request` / `bank` |
| `ugRq` | `travelrule` / `vasps` / `rule_out` / `consent` / `vasp_id` |
| `vJvE` | `staking` / `currencies` / `currency` |
| `vNQh` | `funds` / `fiat_sum` / `locked` |
| `ascI` | `whitelists` / `config` |
| `ah0`, `N0AQ` | `registration_chance` / `address` / `net_type`, `additional_request_two_f` / `net_type` / `address` / `address_alias` / `wallet_id` |
| `pkiC` | `group-subscriptions` / `group_name` / `content_name` / `content_options` |
| `kmS6` | `subscriptions` / `id` / `options` / `key` / `value` |
| `dAt6` | `get_public_key` |
| `Jpu0` | `https` / `lang` / `deposit-withdraw-desc` / `crypto-currency-withdraw` / `.json` |
| `DAeE`, `If0D`, `ZWAv`, `DAeE` | `uma` / `carfs` / `countries`, `uma` / `otp` / `email` / `request`, `uma` / `kyc` / `validation` / `workplace` / `name` |
| `GetOrdersPageActive` | (3/5 호출 성공, 문자열은 기호) |

남은 오류 241건은 호출 인자가 소스에서 리터럴로 안 잡히거나(null char[]/int[]) 복호기가 추가 상태를 요구하는 경우.
커버리지: 요청 클래스 432개 중 32(표준) + 87(새 형식) = **119개** 경로·파라미터 확보.

## 14. 실측 결과 (2026-12-24)

### 14.1 폴링 지연 (에뮬레이터 아닌 호스트에서 직접 HTTP 측정)
- `announcements` 목록 API: 평균 **108~114 ms**, p50 111 ms, p95 139~146 ms, 최대 196 ms (104회/78회 측정)
- `crix_master_timestamp`: 평균 **47~48 ms**, p95 60~70 ms, 최대 80~102 ms
- 90초 동안 1초 간격 폴링: `crix_master_timestamp` checksum 변경 **0회**, 새 공지 **0건**
  → crix_master는 자주 바뀌지 않으므로 timestamp만 폴링하는 방식이 저비용으로 유효
- 1초 간격 폴링 시 게시 후 **약 1.1초 내** 감지 가능 (1초 간격 + 110ms RTT)

### 14.2 누가 먼저 갱신되는가 (실데이터 타임스탬프 비교)
| 구분 | 공지 게시(listed_at) | crix_master 항목 timestamp | 지연 |
|---|---|---|---|
| 상장 DIA/DNA | 12-23 15:50:00 | 12-23 16:44:52 / 16:45:08 | **+55분** |
| 상장 GEN(개시 시각 변경) | 12-23 21:10:08 | 12-23 21:10:41 | **+33초** |
| 상폐 CVC | 12-18 16:00:05 | 12-18 16:01:46 | **+1분 41초** |
| 상폐 AHT | 12-18 16:00:22 | 12-18 16:02:14 | **+1분 52초** |
| 상폐 WAVES | 12-11 16:00:00 | 12-11 16:02:32 | **+2분 32초** |
| 상폐 REI | 12-17 18:40:00 | 12-17 18:44:05 | **+4분 05초** |

→ **공지(announcements)가 항상 먼저**. crix_master는 33초~55분 뒤.
→ `crix_master.listingDateTime`은 **UTC** (DIA 08:30 UTC = 17:30 KST 등 공지 본문과 일치).

### 14.3 공지 유형별 채널 (category 파라미터는 영문 id)
- `category=all` 6,145건 / **`trade` 851건** / `digital_asset` 983건 / `notice` 816건 / `maintenance` 462건 / `event` 342건
- 입출금 카테고리는 id 미확인(deposit/withdrawal/deposit_withdrawal 모두 false)
- `GENERAL` → `api-manager.upbit.com/api/v1/announcements`
- `PRESS` → `cms-news-api.upbit.com/api/v2/news?category=press` (200 확인, 현재 빈 목록)
  - 기본 `/api/v2/news`는 뉴스 피드(general/column/tech/policy, 50건)
- `DISCLOSURE` → `cms-disclosure-api.upbit.com` (경로 미발견)

### 14.4 websocket (crix-ws-first/second)
- TLS·업그레이드 핸드셰이크는 성공, 표준 Upbit 구독 페이로드(`ticket`/`ticker`/`codes`)로는 서버가 즉시 1000(OK)로 종료
- 앱은 자체 명령 형식 사용: `CommandType` = CRIX_TRADE, CRIX_ORDERBOOK, FOREX, RECENT_CRIX, CRIX_ORDER, SHORT_RECENT_CRIX, CRIX_EVENT, CRIX_ASSET
- **메시지는 JSON이 아니라 Protobuf** (`com/dunamu/exchange/realtime/model/proto/`: BaseProto, CrixTradeProto, CrixOrderbookProto, CrixOrderProto, CrixEventProto, CrixAssetProto, ForexProto, PingProto, EnumProto)
- 지연 실측은 미완 (protobuf 구독 메시지 구성 필요)

### 14.5 해석
- **"푸시보다 먼저"**: 폴링(1초, ~110ms RTT)은 게시 후 ~1.1초 내 감지. FCM 푸시는 게시 후 발송+전달 지연(수 초~수십 초) → 폴링이 유리할 것으로 추정되나, 실제 푸시 도착 시각은 기기 기록 필요(미실측)
- **"상장 전 선점"**: 공지가 첫 공개 신호. 공지 게시 → 거래 개시까지 보통 1.5시간 이상(예: DIA 15:50 공지 → 17:30 개시 = 100분) → 폴링으로 잡으면 개시 전에 충분히 준비 가능
- crix_master는 선점 신호로는 부적합(공지보다 늦음), 개시 시각 확정·카운트다운·상태 확인용
- 신규 상장 첫 5분 매수 제한, 2시간 지정가 외 주문 제한 등 규칙을 봇에 반영해야 함

---

# 2차 심화 (2026-12-25 추가) — 섹션 15~22

요약: 앱 문자열을 **사실상 전부** 복호화했고(9,603개), 앱이 쓰는 **REST 엔드포인트 432개**를
"메서드 + 호스트 + 경로 + 쿼리" 형태로 표로 만들었으며, 그중 **인증 없이 되는 74개**를 PC에서 실제로 호출해
무엇이 어떤 데이터를 주는지 확인했다. 웹소켓 프로토콜도 확정했다. 결과물은 `C:\Users\user\Desktop\Upbit\results\`에 있다.

| 파일 | 내용 |
|---|---|
| `decompile\decrypted_strings_bulk.tsv` | 복호화 문자열 9,603행 (class, method, lines, text) |
| `decompile\endpoints.tsv` | 요청 클래스 432행: 서버·호스트·베이스·경로·쿼리·메서드·인증 여부 |
| `decompile\request_class_strings.txt` | 요청 클래스별 복호화 문자열 |
| `results\samples\` | 실제 응답 샘플 (공지·마스터·뉴스·공시·광고·KV 등) |
| `results\httpprobe3.log`, `httpprobe4.log` | 공개 엔드포인트 호출 결과 |
| `results\scripts\upbit_monitor.py` | 공지·마스터·뉴스·공시 변화 감시 스크립트 |
| `results\scripts\endpoints.py` | 엔드포인트 표 생성기 |
| `results\scripts\frida\` | 대량 복호화·헤드리스 기동 스크립트 |

## 15. 전체 복호화 결과

앱의 난독화된 문자열은 두 방식으로 암호화되어 있다(표준 복호기 425개 클래스, 새 형식 복호기 3,642개 클래스).
새 형식은 호출 지점에서 Android 프레임워크 상수(`ViewConfiguration.getLongPressTimeout()` 등)로 인자를 만들기 때문에
소스만으로는 값을 알 수 없어, **에뮬레이터 안에서 상수를 실측해 상수 표를 만들고** → 소스에서 인자를 계산하고 →
Frida로 **앱의 복호기를 그대로 호출**했다.

- 대상: 새 형식 복호기 호출 지점 48,527건 중 인자를 계산한 14,890건
- 결과: 15,047회 실행 중 성공 10,551건 → **고유 문자열 9,603개 (2,525개 클래스)**
- 실패 4,496건: `ArrayIndexOutOfBoundsException` 2,593건(인자가 아직 다른 값인 복호기), `NullPointerException` 약 1,900건(인스턴스·로그인 상태가 필요한 복호기)
- 복호화 중 확정한 사실: 웹소켓 명령의 JSON 키는 `type`, 앱 버전 문자열은 `1.39.0`, more-features의 두 번째 경로 조각은 `android`

## 16. API 지도 — 서버 ID → 호스트 → 베이스 경로

요청 클래스는 `server()`로 번호를 돌려주고, `j.QF2f`가 번호를 URL 빌더 클래스에 연결한다(운영 환경 기준).

| ID | 호스트 | 베이스 경로 | 용도 |
|---|---|---|---|
| 1, 7 | `ccx.upbit.com` | `/api/v1` | 핵심 거래·회원 API (주문, 지갑, KYC, 출금…) |
| 15, 45 | `ccx.upbit.com` | `/login/v1`, `/login/v2` | 로그인·토큰 |
| 16, 23 | `ccx.upbit.com` | `/preview/v1`, `/preview/v1/autoinvest` | 프리뷰 기능 |
| 22 | `ccx.upbit.com` | `/autoinvest/api/v1` | 자동투자 |
| 25, 26 | `ccx.upbit.com` | `/order/v1`, `/account/v1` | 주문·계좌 |
| 36, 37, 38, 39 | `ccx.upbit.com` | `/scheduled-invest/api/v1/twap`, `/auto-order/api/v1`, `/exchange/notification/api/v1`, `/my-report/api/v1` | TWAP·자동주문·알림설정·내 리포트 |
| 40 | `ccx.upbit.com` | `/more-feature/api/v1` | 더보기 기능 플래그 (`/more-features/android`) |
| 41, 43 | `ccx.upbit.com` | `/lending/api/v2`, `/pocket/api/v1` | 코인빌리기·포켓 |
| 2 | `crix-api-cdn.upbit.com` | `/v1` | 시세 CDN (`/crix/recent`, `/crix/trades/ticks`, `/crix/candles/lines`, `/crix/notice`, `/crix/trends/*`, `/forex/recent`) |
| 5, 17 | `crix-static.upbit.com` | (없음) | `/v2/crix_master`, `/crix_master_timestamp`, 환율 마스터 |
| 3 | `api-manager.upbit.com` | `/api/v1` | 공지·팝업·KV 설정·앱 버전 |
| 21 | `api-manager.upbit.com` | `/graphql` | `keyValueEntries` 쿼리 |
| 42 | `pub-info.upbit.com` | `/api/v1` | 공지 (비인증 전용 호스트) |
| 4, 29 | `push-api.upbit.com` | `/v2`, `/v3` | 푸시 구독·설정 |
| 6, 11, 32 | `cs-hc.upbit.com` | `/api/v1~v3` | 고객지원 (`/coins`, `/coin_master`, Q&A) |
| 10 | `panda.upbit.com` | `/api/v1` | 미션 |
| 12 | `nx.upbit.com` | `/nx` | NFT |
| 13 | `accounts.upbit.com` | `/oauth/v1` | OAuth |
| 18 | `attraction.upbit.com` | (없음) | 세무 증명 (잔고·손익 증명서) |
| 19 | `kr-druid-listing.upbit.com` | `/api/kr/listing/v1` | 상장 문의·제보 (`POST /report/{…}`) |
| 20 | `kr-druid-ocr.upbit.com` | `/api/kr/ocr` | 신분증 OCR (공개키·라이선스) |
| 24 | `ufr.upbit.com` | `/v2` | 사기거래 신고 |
| 27 | `datalab-static.upbit.com` | `/platform/v1` | 데이터랩 지수 |
| 30 | `cms-news-api.upbit.com` | `/api` | 뉴스 `/v2/news`, 코인 리포트 `/v2/coin-report` |
| 31 | `cms-disclosure-api.upbit.com` | `/api` | 공시 `/v1/disclosure` |
| 33 | `search.upbit.com` | `/currency/api/v1` | 코인 검색 |
| 34, 48 | `ccx-public.upbit.com` | `/recurring-buy/api/v1`, `/info/public-api/v1` | 예약매수 공개 정보, 마켓 공지 |
| 35 | `ads.upbit.com` | `/ads/v1` | 광고·배너 설정 |
| 46 | `apps.upbit.com` | `/events/v1` | 성장 이벤트 |

**정정(이전 섹션 대비)**: 서버 18은 Attraction(세무 증명), 19가 Druid(상장 제보)다. `more-features/android`의 호스트는 `ccx.upbit.com/more-feature/api/v1`이 맞다(한국 거래소는 인증 불필요로 설계돼 있으나, PC에서 호출 시 404 — 로그인 토큰이나 기기 조건이 필요한 것으로 보임).

`endpoints.tsv` 통계: 432행 — **GET 294 · POST 112 · PUT 14 · PATCH 12**, 인증 불필요 **74개**.
표에서 `*`가 붙은 조각은 같은 클래스의 다른 호출 지점에서 복호화된 값을 가져온 것(추정), `{?}`는 미복호화다.
마스터의 `listingDateTime`·`delistingDateTime`과 `coin_master.created_at`은 모두 **UTC**(KST = +9시간)다.

## 17. 공개 엔드포인트 실측 (PC에서 호출, 2026-12-25 03:45~04:00 KST)

### 17.1 200 OK — 실데이터를 주는 것

| 호출 | 결과 |
|---|---|
| `pub-info.upbit.com/api/v1/announcements/latest?os=android` | 최신 공지 시각·뱃지 플래그. **`Cache-Control: public, max-age=1`**, 17 ms |
| `pub-info…/announcements?os=android&page=1&per_page=30&category=all&is_darkmode=false` | 공지 30건 (`per_page` 50은 400). `trade` 852건 / 전체 6,145건 |
| `pub-info…/announcements/news/latest`, `/announcements/news`, `/announcements/news/search`, `/announcements/search`, `/announcements/{uuid}`, `/categories` | 모두 200 |
| `crix-static.upbit.com/v2/crix_master` | gzip 48 KB, 1,234개 (ACTIVE 932 · DELISTED 292 · **PREDELISTING 10**) |
| `cs-hc.upbit.com/api/v1/coin_master`, `/coins` | **1,272개** 마켓(`created_at`, `updated_at`, `enabled`). 공개 마스터에 없는 38개 포함 |
| `crix-api-cdn.upbit.com/v1/crix/recent?codes=CRIX.UPBIT.KRW-BTC` | 현재가·체결시각 (코드는 `CRIX.UPBIT.KRW-BTC` 전체 형식) |
| `…/crix/masters`, `/crix/recent/relatedMarkets`, `/crix/recent/prices`, `/crix/trades/ticks?count=`, `/crix/candles/lines` | 200 (전체 코드 형식 필요) |
| `…/crix/notice?code=…&noticeType=DELISTING` | 종료 예정 공지의 `noticeId`, `createdAt` (WAVES·AHT·MANTRA에서 확인) |
| `…/crix/trends/change_rate`, `/crix/trends/trade_price`, `/crix/trends/acc_trade_price_24h` | 전체 마켓 순위 (약 860 KB) |
| `…/forex/recent?codes=FRX.KRWUSD` | 환율 |
| `cms-news-api.upbit.com/api/v2/news` | **뉴스 피드 50건** (15~20분 간격 갱신, 최신 03:50) |
| `cms-news-api…/api/v2/coin-report` | 코인 리포트 93건 |
| `cms-disclosure-api.upbit.com/api/v1/disclosure?page=1&size=50` | **공시 31건**, `/disclosure/search?query=`, `/disclosure/{id}` |
| `datalab-static.upbit.com/platform/v1/index/master`, `/index/recent` | UBMI 등 지수 |
| `ccx-public.upbit.com/recurring-buy/api/v1/home`, `/presets`, `/currencies` | 예약매수 누적액, 프리셋, **최소 1만~최대 100만 KRW, TWAP 최소 2만** |
| `ccx.upbit.com/api/v1/status/network/histories?currency=BTC&net_type=BTC&page=1&per=20` | 입출금 지갑 점검·중단 이력 (`per` 필수) |
| `ccx.upbit.com/api/v1/whitelists/recaptcha?app_id=upbit` | `{"is_whitelist":false}` |
| `ccx.upbit.com/login/v1/identity_verification/carriers` | 통신사 목록 |
| `api-manager.upbit.com/api/v1/featured_contents/thread/coin_info` | 코인 정보 글 305건 |
| `api-manager…/api/v1/banner_groups?screen=more_banner&os=android` | 배너 |
| `api-manager…/api/v1/app_version`, `/app_update/required`, `/laboratory?os=and`, `/emergency_notice`, `/emergency_popup/*` | 200 |
| `api-manager…/api/v1/kv/<키>` | 원격 설정 (아래 17.3) |
| `api-manager.upbit.com/graphql` (POST, 읽기 전용 쿼리) | 동작 (`/api/graphql`은 404). 아는 키로는 `KeyValueEntry does not exist` |
| `kr-druid-ocr.upbit.com/api/kr/ocr/v1/public_key` | 신분증 이미지 암호화용 RSA 공개키 |
| `kr-druid-ocr…/api/kr/ocr/v2/license/android` | OCR SDK(Posicube) 라이선스 키 |
| `search.upbit.com/currency/api/v1/cryptocurrency/search?quoteCurrencyCode=KRW&keyword=…` | 코인 검색 |
| `ads.upbit.com/ads/v1/ads` | 광고 자리 16곳·40건, `startedAt`/`endedAt` 포함 |

### 17.2 호출했지만 응답이 없는 것

| 호출 | 결과 |
|---|---|
| `ccx.upbit.com/more-feature/api/v1/more-features/android` | 404 (빈 본문) |
| `ccx-public.upbit.com/info/public-api/v1/market-notices?market=…` | 404 (여러 코드 형식 모두) |
| `datalab-static…/platform/v1/index/candles/lines/{지수}/{…}` | 404 (조각 조합 4종 모두) |
| `kr-druid-listing.upbit.com/api/kr/listing/v1/…` | 404 HTML (POST 전용. **제보 접수라 호출하지 않음**) |
| `ccx.upbit.com/api/v1/currencies` | 401 (`member_uuid is not exists`) |

### 17.3 원격 설정(KV) 키 11개 — 모두 비인증으로 읽힘

`GET https://api-manager.upbit.com/api/v1/kv/<키>?nonce=<ms>` → `{"success":true,"data":…}` (모르는 키는 `data:null`)

| 키 | 값 (요약) |
|---|---|
| `auto_orders` | 자동주문 목록: TWAP 활성 |
| `hybrid_allow_hosts` | `upbit.com`, `www.upbit.com`, `web-static.upbit.com` (웹뷰 허용 호스트) |
| `orderbook_view:and` | 호가창 표시 행 수 30 |
| `upbitbiz_app_bottom_banner` | 사업자 안내 배너 표시 여부 |
| `RemoteApp` | **원격제어 앱 차단 목록 30개**: AnyDesk, TeamViewer/QuickSupport, AirDroid/AirMirror, ApowerMirror, RemoteView, Vysor, Splashtop, AweSun, Webkey, Zoho Assist, DeskIn, ISL Light, Supremo, RemotePC와 각 추가 기능(플러그인) 패키지명. 보이스피싱 방지용으로, 설치돼 있으면 앱 사용을 제한하는 목록이다 |
| `bio_conversion_popup` | 생체인증 전환 팝업 (`activate:false`) |
| `deposit_desc_pay_krw_cms`, `bank_info`, `kyc_bank_info` | 원화 입금 안내 문구·은행 정보 (첫 KRW 입금 후 72시간 출금 제한 등) |
| `sub_address_coins_network` | XRP 등 데스티네이션 태그 안내 |

## 18. 웹소켓 프로토콜 (앱 전용 이진 피드)

앱 코드를 읽고 앱 프로세스 안에서 앱의 명령 생성기를 직접 실행해 확인한 형식이다.

```
wss://crix-ws-first.upbit.com/websocket    ← 공개 채널 (trade, recentCrix, orderbook, shortRecent, event, forex)
wss://crix-ws-second.upbit.com/websocket   ← 전용 채널만 (crixOrder, crixAsset)

[ {"type":"crixTrade","codes":["KRW-BTC"]},
  {"ticket":"upbit_android-1.39.0-<UUID>"},
  {"format":"PRTBUF_LIST"} ]
```

- 명령 객체의 추가 필드: 전용 채널은 `"isOnlyRealtime":true,"accessKey":"<변환된 키>"`, 호가창 계열은 `"level":"<n>"`, 스냅샷만 원할 때 `"isOnlySnapshot":true`
- 응답 프레임: `[4바이트 길이(BE)][1바이트 타입][protobuf 목록]`, 타입 = FOREX 0 · RECENT_CRIX 1 · CRIX_TRADE 2 · CRIX_ORDERBOOK 3 · CRIX_ORDER 4 · SHORT_RECENT_CRIX 5 · CRIX_EVENT 6 · CRIX_ASSET 8
- **에러 프레임**: 타입 바이트 `0x7E`, protobuf `{1: 코드, 2: 한국어 메시지}` — 서버가 돌려준 실제 메시지: `Format 이 맞지 않습니다.`, `SIMPLE 은 지원하지 않는 포맷입니다.`, `recentCrix 은 지원하지 않는 타입입니다.`, `티켓이 존재하지 않거나, 유효하지 않습니다.`, `codes 필드가 존재하지 않습니다.`, `Protobuf format is not supported for openapi requests`
- **한계**: 올바른 형식으로 보내면 첫 번째 호스트는 에러 없이 연결을 유지하지만 **PC에서는 데이터가 오지 않는다** (30초간 0건, 같은 시간 공개 웹소켓은 165건). 압축 협상·헤더 유무·플래그·재전송을 바꿔도 같다 → 서버가 앱이 아닌 클라이언트를 조용히 걸러내는 것으로 추정(원인 미확인). 두 번째 호스트는 공개 타입에 즉시 에러를 준다.
- 앱의 OkHttp로 프로세스 안에서 직접 연결을 시도했으나, Frida로 리스너 클래스를 등록하는 순간 프로세스가 종료돼 확인하지 못했다.
- → 실시간 시세는 공개 웹소켓(`api.upbit.com/websocket/v1`)을 쓰는 것이 현실적이다.

## 19. 정보 우위 — 실측으로 가려낸 것

### 19.1 상장 공지 vs 마스터 등록 (최근 12개 마켓, KST)

| 마켓 | 공지 최초 게시 | crix_master 등록 | 거래 개시 |
|---|---|---|---|
| KRW-STABLE | 12-04 13:22 | 12-04 14:24 | 12-04 15:00 |
| BTC·USDT-SAPIEN | 12-07 16:30 | 12-07 18:25 | 12-07 21:30 |
| BTC·USDT-VERONA | 12-09 16:55 | 12-09 17:49 | 12-09 20:00 |
| KRW-IOTX | 12-09 20:40 | 12-09 20:44 | 12-09 21:00 |
| KRW-BNB / BTC·USDT-ZEST | 12-15 11:23 | 12-15 12:19 | 12-15 13:00 / 13:30 |
| KRW-NOT / BTC·USDT-COOKIE | 12-17 11:30 | 12-17 13:50 | 12-17 15:00 / 17:00 |
| BTC·USDT-AEON | 12-17 11:30 | 12-17 16:51 | 12-17 20:10 |
| KRW·BTC·USDT-DIA | 12-23 15:50 | 12-23 16:44 | 12-23 17:30 |
| BTC·USDT-DNA | 12-23 15:50 | 12-23 16:45 | 12-23 18:30 |
| BTC·USDT-GEN | 12-23 15:50 | 12-23 21:10 | 12-24 10:00 |

→ **12건 모두 공지가 마스터보다 먼저** (마스터 등록은 공지·수정 공지 뒤 4초~약 5시간). 마스터를 폴링해도 공지보다 앞설 수 없다.
→ 공지 게시 뒤 거래 개시까지 **20분~8시간 40분** 있다(개시 시각이 나중에 바뀐 GEN은 첫 공지로부터 18시간 뒤). 공지를 게시 직후 잡는 것이 유일한 공개 루트다.

### 19.2 `coin_master`(CS용)은 선제 신호가 아니다

- `created_at`(UTC)이 정시 단위 배치로 몰려 있고(예: 12-23 16:00:05 UTC = 01:00:05 KST), 항상 거래 개시 **뒤**에 만들어진다 (GEN 01:00 KST 개시 → 01:00:05 등록)
- 공개 마스터에 없는 38개 코드(EOS, MATIC, TON, STPT, UPP 등)는 이미 정리된 과거 마켓이다
- 공개 마스터에는 `PREDELISTING`(10개: CVC, WAVES, AHT, REI, INIT — 2027-01-11~25 종료 예정) 상태가 들어 있다 → 보유 종목 위험 확인용

### 19.3 시세 신선도 — 앱용 CDN과 공개 API는 같다

`crix-api-cdn…/crix/recent`와 `api.upbit.com/v1/ticker`를 2초 간격 12회 동시 호출 (BTC·ETH·XRP·SOL):
최근 체결 반영 시각이 48회 중 40회 동일, 공개 API가 먼저 6회, CDN이 먼저 2회. 지연은 둘 다 약 30 ms. → 앱용 시세 엔드포인트로는 우위가 없다.

### 19.4 미리 알 수 있는 정보 소스 (공지 이전)

- **공시 사전 공고** (`cms-disclosure-api`): "재산상 이익 제공 사전 공시" 형태로 이벤트가 시작되기 전에 올라온다 — 예: "무브먼트(MOVE) TOP 트레이딩 이벤트", "솔스티스(SLX) TOP 트레이딩 이벤트", "스테이블 코인 그룹 페어 대상 수수료 무료 이벤트", "API Maker 거래 수수료 무료 이벤트". 또 "매도 계획 공시"(회사 보유 자산 매도 예고)는 매도 압력의 사전 신호다.
- **뉴스 피드** (`cms-news-api…/v2/news`): 15~20분 간격 갱신되는 시황·이슈 기사. 봇으로 헤드라인을 즉시 읽을 수 있다.
- **광고 설정** (`ads/v1/ads`): 시작·종료 시각이 담긴 배너 목록. 이론상 시작 전 캠페인이 미리 올라올 수 있어서(현재는 미시작 항목 0개) 갱신 시 diff를 보면 좋다.

### 19.5 감시 스크립트

```
python upbit_monitor.py                      # 계속 실행 (합계 약 1.6요청/초)
python upbit_monitor.py --seconds 3600 --quiet   # 1시간만, 통계 줄 숨김
```

| 대상 | 간격 | 알림 조건 |
|---|---|---|
| `announcements/latest` | 1초 | `listed_at` 변화 → 새 공지 제목·최초 게시 시각·감지 지연 출력 |
| `announcements/news/latest` | 2초 | 변화 |
| `crix_master` | 10초 | 신규 마켓, 상태 변경, 개시·종료 시각 변경, 삭제 |
| 뉴스 | 30초 | 새 기사 |
| 공시 | 60초 | 새 공시 |
| `coin_master`, 광고, KV | 5분 | 신규 코드, 설정 변경 |

시작 시 기준선을 조용히 잡고 이후 변화만 `ALERT`로 출력한다. 75초·25초 시험 실행에서 오류 없이 동작했다.

## 20. 앱에 내장된 식별자·키 (추가로 찾은 것)

모두 APK 안에 들어 있는 클라이언트 측 값이다. 개인 키·JWT·Open API 시크릿은 없다.

| 종류 | 값 | 위치 |
|---|---|---|
| Amplitude API 키 | `5f3aa052f4cc92657d57c39eba45a896` | `j.B2c` → `Eook.aj6e` (유럽 리전 `api.eu.amplitude.com`, 프록시 `amp-analytics.upbit.com`) |
| Amplitude API 키 2 | `3eab197b7e1c74e0dd86c814f62627cf` | `j.koD` → `jAb3` |
| AppsFlyer dev key | `3nqTNYiVqN5Z7MVRt5H6K5` | `j.B2c` |
| OCR 공개키 | RSA-2048 공개키 (PEM) | `kr-druid-ocr…/v1/public_key` |
| OCR 라이선스 | `posicube_license_key` (256자) | `kr-druid-ocr…/v2/license/android` |
| New Relic 브라우저 키 | `licenseKey db32bfda6c`, `applicationID 1041507597,1041507598` | `kr-druid-listing.upbit.com` 404 페이지 |
| DexGuard 부트스트랿 키 소재 | `d4777b13e9eebd7f8cf99b769b0198ce1512a376f88fe1ef` (24바이트), `ef58c793407d710ba90611a04f509616f999bfe7c0c7f9f61f391872a3cb6aea`, `6665f961c380df9f92b9ee53a066514132403dc0d1b233e7af67f49671c9dfc8` | `DEApp`, `Hilt_KoreaApp`, `FcmService` (보호 런타임용, 유효기간 86400초) |
| ThreatCast 수집 주소 | `https://e63908016bae4a64.threatcast.guardsquare.com/api/ingest/v2/events` | 난독화 클래스 |
| (1차에서 확보) Google API 키·Firebase 프로젝트 `cc-exchange`·Kakao 앱 키·reCAPTCHA site 키 | `resources/res/values/strings.xml` | 리소스 |

분석 키는 이벤트 위조(통계 오염)에 쓰일 수 있다는 점이 유일한 의미이며, 거래 우위와는 무관하다.

## 21. 보호 메커니즘과 분석 방법 (재현용)

- 앱은 2026-12-25 00:45경부터 모든 화면의 `onResume`에서 스스로 종료된다(`WelcomeHybridActivity.onResume`의 가비지 분기, DexGuard 반응으로 추정). Frida가 없어도, 재부팅 후에도 같다. 원인은 특정하지 못했다.
- 우회: 화면 없이 서비스만 띄워 프로세스를 유지한다 — `am force-stop` → `cmd deviceidle tempwhitelist -s com.dunamu.exchange 14400`(root, force-stop 뒤에) → `am startservice -n com.dunamu.exchange/com.google.firebase.messaging.FirebaseMessagingService` → `frida-server -D` → attach. 스크립트: `results\scripts\frida\launch_headless.sh`
- 백그라운드 프로세스가 20초 뒤 얼어붙어 attach가 실패하므로 `device_config put activity_manager_native_boot use_freezer false`로 프리저를 꺼 두었다(재부팅 후에도 유지 확인)
- 절대 하지 말 것: 비행기 모드 켜기(adb 끊김), `stop; start`(부팅 멈춤), `su -c` 안에서 `pkill -f frida-server`(자기 셸이 죽음 → `pkill -9 -x`), Frida로 앱 인터페이스를 구현하는 리스너 클래스 등록(프로세스 즉시 종료)
- Frida 메모: Java 문자열은 NUL에서 잘림(char[]는 반사로 생성), `script.post`는 `payload` 키 필수, `char` 인자는 길이 1 문자열로, Frida 17은 `bridges/java.js`를 앞에 붙여야 함

## 22. 정정·한계·다음 단계

**이전 섹션 정정**

- §3·§14: `PREDELISTING`는 현재 10개(8개 아님)
- §12의 미확인 사항 중 해결: `cms-news-api`(`/api/v2/news`), `cms-disclosure-api`(`/api/v1/disclosure`), `attraction`(서버 18), `more-features` 호스트(`ccx.upbit.com/more-feature/api/v1`)
- §14.4: 웹소켓은 "protobuf 구독 필요"가 아니라 **JSON 명령 배열**을 보내면 된다(§18). 다만 PC에서는 데이터가 오지 않는다.
- §2의 `crix/notice` 코드 형식은 `CRIX.UPBIT.KRW-BTC` 전체 형식이어야 데이터가 나온다.

**한계**

- 웹소켓 첫 호스트가 비앱 클라이언트에 데이터를 주지 않는 이유 미확인
- 복호화 실패 4,496건은 인스턴스 상태·다른 인자가 필요한 복호기
- 인증이 필요한 API 358개는 토큰이 없어 호출하지 못했다(경로·파라미터는 `endpoints.tsv`에 있음)
- 푸시 도착 시각과의 비교는 여전히 미실측 — 실제 푸시 수신 시각을 기록해 비교하면 "폴링이 푸시보다 몇 초 빠른가"가 숫자로 나온다
- 광고 설정의 "시작 전 캠페인"이 실제로 미리 올라오는지는 아직 관찰되지 않았다
- 모든 대상이 공개 데이터다. 독점 정보는 아니며, 우위는 **감지 속도(1초 폴링)와 자동화**에서만 나온다

**바로 쓸 수 있는 것**: §19.5 모니터를 상장 공지가 나오는 시간대(평일 낮, 예: 11~21시 KST)에 띄워 두고, `ALERT`가 뜨면 §10의 초기 제한(매수 5분 제한, 지정가 외 2시간 제한)을 적용해 개시 시각에 대기한다.

---

## 23. "공지보다 먼저" 선점 가능성 — 추가 실측 (2026-12-25)

§19가 "공지가 항상 먼저"임을 보였고, 이번엔 공지 **게시 전**에 신호를 주는 공개 소스가 있는지 후보를 직접 찔러 확인했다. 결론: **없다.** (레이트리밋: `pub-info`는 Cloudflare로 과다 호출 시 1015 반환 → 간격 조절 필요)

| 후보 | 결과 | 근거 |
|---|---|---|
| 로고 CDN `static.upbit.com/logos/{티커}.png` 폴링 | ❌ 공지보다 **늦음** | GEN/DNA/DIA 로고 Last-Modified `12-23 06:59:01~02 UTC`(=15:59 KST) → 공지 최초게시 15:50보다 **9분 뒤**. NOT 11:42(+12분), BNB 11:39(+16분) |
| 공지 ID 순차 선점 `announcements/{id+1}` | ❌ 미발행 초안 **접근 불가** | ID는 순차 정수(최신 6942). 6943·6944·6945·6950·6960 모두 HTTP 404 `{"success":false,"error_message":"Not found"}` |
| `crix_master` / `coin_master` | ❌ 공지보다 늦음 | §19 (33초~5시간 뒤) |
| 푸시(FCM) | ❌ 발송·전달지연 | §14.5 |

- 로고는 공지 **직후**(약 10분) 업로드되므로 "거래지원 안내" 공지만 잡으면 되고, 로고 폴링은 불필요.
- 유일하게 공지보다 이를 수 있는 공개 소스는 §19.4의 **공시 사전 공고**(이벤트·수수료무료)와 **광고 캠페인 diff**뿐이며, 신규 상장 자체의 선행 신호는 아니다.
- → 공개 루트의 최전선은 **공지 API 1초 폴링**이 맞다. 그 앞단(초안·스테이징)은 전부 비공개로 막혀 있다.

---

## 24. 웹소켓 protobuf 스키마 분석 (`data/resources/realtime.proto`)

§18의 앱 전용 실시간 피드를 proto로 복원했다. 프레임 = `[4B 길이(BE)][1B 타입][protobuf]`. 공통 헤더 `FrontModelInfo{code, streamType(SNAPSHOT/REALTIME), timestamp}`, 전용 채널은 `PrivateFrontModelInfo{frontModelInfo, accessKeys[]}`.

메시지 9종(타입바이트): Forex(0)·RecentCrix(1)·CrixTrade(2)·CrixOrderbook(3)·CrixOrder(4,전용)·ShortRecentCrix(5)·CrixEvent(6)·CrixAsset(8,전용). CrixOrder/CrixAsset은 `accessKeys` 필요(인증, 두 번째 호스트).

### 상장/상폐에 직결되는 enum 2개
- **`CrixMarketState`: `PREVIEW=0, ACTIVE=1, UNAVAILABLE=2, PREDELISTING=3, DELISTED=4`** — REST `crix_master` JSON엔 ACTIVE/DELISTED/PREDELISTING 문자열 3종만 보였는데 실시간 모델엔 **`PREVIEW`(상장 직전 미리보기)** 상태가 따로 있다. 다만 조사 결과(§25) 이 PREVIEW 값을 **공지 전에 공개로 채워주는 엔드포인트는 현재 없다**(그릇만 존재). 앱의 `/preview/v1`은 프리뷰 모드 인증일 뿐, 별도 상장예정 데이터 피드가 아니다.
- **`MarketEventType`**: MARKET_WARNING, TRADING_SUSPENDED, PRICE_FLUCTUATIONS, TRADING_VOLUME_SOARING, DEPOSIT_AMOUNT_SOARING, GLOBAL_PRICE_DIFFERENCES, CONCENTRATION_OF_SMALL_ACCOUNTS, TRADE_FEE_STATE, MEME, MARKET_STATE. `CrixEvent`에 `warningLevel` 포함 → 앱은 유의/경보를 공지 폴링이 아니라 이 실시간 이벤트로 즉시 받는다.

`RecentCrix`는 `delistingDate`/`delistingDateTime`은 담지만 `listingDate`는 없다(개시시각은 REST 마스터에서만). 가격·호가·체결 스키마는 공개 API와 동일.

## 25. 공지 "전" 공개 선행신호 탐색 — 결과 (2026-12-25, 에이전트 병렬조사)

§19가 "공지가 가장 먼저"임을 보였고, 공지 **게시 전**에 이벤트를 드러내는 공개 소스가 있는지 호스트군을 나눠 전수 조사했다. **하나 찾았다: 입출금 지갑 상태(`status/*`).** 나머지 후보는 모두 기각.

### ✅ 찾은 것 — 지갑 상태 API가 공지에 앞선다

**신규상장 — 지갑 config 선행생성 (과거증명 확정):**
```
GET https://ccx.upbit.com/api/v1/status/network/histories?currency=<코인>&net_type=<망>&page=1&per=50
```
상장 코인은 거래지원 공지 **수주~수개월 전**에 `paused` 지갑 config가 생성되고, 그 행은 지금도 공개로 조회된다. 실측(가장 오래된 행):

| 코인 | 망 | config 최초생성(paused) | 거래지원 공지 | 선행 |
|---|---|---|---|---|
| DIA | ETH | **2026-10-16 19:17:42** | 12-23 15:50 | **~68일** |
| BNB | BNB | 2026-10-16 19:17:41 | 12-15 11:23 | ~60일 |
| EIGEN | ETH | 2026-10-16 19:17:42 | 11-19 | ~34일 |

2026-10-16 19:17:4x 에 여러 코인 config가 1.4초 내 **벌크 생성**됨 → 상장 대기열. 이후 순차 상장으로 소진. **전수 확인**: 이 단일 배치의 23개 코인이 2026-10-19(CT)~12-23(DIA) 약 10주에 걸쳐 순차 상장됨(공지 34~68일 선행). 전체 150개 상장코인 표: `report/listing-config-signal.md`.
- **한계(라이브 선점 제약)**: 어떤 티커가 배치에 있는지 **열거하는 공개 경로가 없다**. `network/histories`는 `currency`+`net_type`이 필수, `status/wallet`은 활성 지갑 421개만 노출(상장전 paused config는 안 보임). 즉 **티커를 이미 알아야** 선행 config를 확인 가능. 우회: 티커 유니버스를 `network/histories`로 전수 스윕해 "최초행 paused + working 이력 없음" 서명을 찾으면 차기 상장 후보(142개 샘플에선 미발견, 대상 확대 필요). `deposit_only`(입금개시)·`coin_master.created_at`은 전부 공지 **후** → 지연지표.

**상폐/유의 — 지갑 메시지는 공지와 동시(선행 아님, 정정):**
```
GET https://ccx.upbit.com/api/v1/status/wallet   # 421개 통화 스냅샷, message 포함
```
message에 `**유의종목 지정` / `**거래지원 종료(예정)` 문구가 실린다(현재 라이브 9종: 0G·AHT·APE·CVC·DNT·HBD·KAVA·REI·WAVES). **그러나 전수 실측 결과 이 상태변화는 공지를 앞서지 않는다** — 유의 지정 공지 대비 지갑은 3~20초 **뒤**(WAVES+20s·DNT+8s·CVC+8s·HBD+9s·REI+8s·0G+3s). 이전 보고의 'XCN +13분'은 XCN의 두 번째 공지(유의)만 이긴 것이고 첫 공지(입출금 중단)와는 동시였다. 즉 **지갑은 공지의 실시간 미러이지 선점 수단이 아니다.** 상세: `report/delisting-wallet-signal.md`.

### ❌ 기각한 후보 (증거와 함께)
- **로고·국문백서 CDN**(`static.upbit.com/logos/`, `/whitepaper/ko/`): 전부 공지 **7~37분 후** 업로드. 선행 아님.
- **공지 ID 순차**(`announcements/{id+1}`): 미발행 ID는 404.
- **crix_master / market/all**: PREVIEW·미래 listingDate·선행 코드 0개. 등록은 공지보다 33초~5시간 뒤. 공개 웹소켓은 모르는 코드 구독 불가.
- **광고**(`ads/v1/ads`): 미래 startedAt 0개, 상장 배너 자체 없음.
- **공시**(`cms-disclosure`): 상장 사전예고 0건(사전공시는 전부 기존 상장코인 이벤트).
- **coin-report / news**: 피드 노후화(2025-10 이후 신규 없음).
- **coin_info/pub**(`api-manager`): "not published yet" 게이팅은 있으나 BONK가 9월부터 PUB·미거래 → 상장과 느슨, body에 타임스탬프 없음. 깨끗한 신호 아님.
- **popup_groups / banner_groups / KV / graphql**: 상장 관련 선행 엔트리 없음.

### 결론
공개 신호 중 **공지에 앞서 존재하는 데이터는 "상장 지갑 config"가 유일**하다(DIA 68일 전, 확정). 단 열거 경로가 없어 라이브 선점은 티커 사전지정 또는 유니버스 스윕이 필요하다. **상폐/유의 지갑 메시지는 공지와 동시(수초 뒤)라 선점이 아니라 실시간 미러 수준이다.** 신규상장 개시 자체의 "모르는 코인 선발견"은 여전히 열거 경로(미발견) 확보가 관건이다.
