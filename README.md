# Upbit Android 앱 분석

업비트 안드로이드 앱(`com.dunamu.exchange` **v1.39.0 / 3123**)을 역분석해, 앱이 실제로 쓰는 API·웹소켓 프로토콜을 복원하고 **신규 상장 정보를 얼마나 빨리 잡을 수 있는가**(정보 우위)를 실측한 기록이다.

- 대상 APK SHA-256: `d943a00359351add0d55caae6af3c4c614f0993c1efff99dcd2a11a9ff44a6f6`
- 최종 갱신: **2026-12-25**
- 📄 **전체 리포트: [`report/UPBIT.md`](report/UPBIT.md)** (섹션 1~22, 이 README는 그 요약·색인이다)

> ⚠️ 모든 수집 대상은 **공개 엔드포인트의 공개 데이터**다. 개인 키·JWT·Open API 시크릿은 포함돼 있지 않다. 비공개 저장소로 유지한다.

---

## 📁 디렉터리 구조

| 경로 | 내용 |
|---|---|
| **`report/`** | 분석 리포트 본문 ([`UPBIT.md`](report/UPBIT.md)) + 전수표/분석 [`listing-config-signal.md`](report/listing-config-signal.md)·[`delisting-wallet-signal.md`](report/delisting-wallet-signal.md)·[`microstructure-edges.md`](report/microstructure-edges.md)·[`orderbook-identity.md`](report/orderbook-identity.md)·[`listing-5min-backtest.md`](report/listing-5min-backtest.md)·[`listing-timing-patterns.md`](report/listing-timing-patterns.md)·[`domestic-crosslisting.md`](report/domestic-crosslisting.md)·[`bithumb-app-analysis.md`](report/bithumb-app-analysis.md)·[`cross-exchange-microstructure.md`](report/cross-exchange-microstructure.md)·[`viable-long-play.md`](report/viable-long-play.md) |
| **`data/`** | **자료** — 정적 분석으로 앱에서 추출·복호화한 산출물 |
| `data/strings/` | 복호화 문자열 (`decrypted_strings_bulk.tsv` 9,603행 등), URL 표, 커버리지 |
| `data/endpoints/` | **API 지도** (`endpoints.tsv` 432행), 요청 클래스 맵, 호스트 목록, 콜사이트 덤프(`callsites/`) |
| `data/resources/` | `AndroidManifest.xml`, `strings.xml`, 웹소켓 `realtime.proto`, 리소스 내장 키 |
| **`measurements/`** | **실측 자료** — PC에서 공개 엔드포인트를 실제 호출/측정한 결과 |
| `measurements/samples/` | 실제 응답 샘플 26종 (공지·마스터·뉴스·공시·광고·KV 등) |
| `measurements/probes/` | HTTP 호출 로그(`httpprobe3/4.log`), 폴링 지연 측정(`poll_measure.*`) |
| **`tools/`** | **스크립트** (기능별) |
| `tools/monitor/` | 🤖 `upbit_monitor.py` — 공지·마스터·뉴스·공시 감시 봇 / `wallet_signal.py` — **지갑상태 선행신호** 감시 |
| `tools/http/` | 공개 엔드포인트 프로브·폴링 지연 측정 |
| `tools/decrypt/` | 문자열 복호화(표준·새 형식), 상수 추출, Java 평가기 |
| `tools/endpoints/` | API 지도 생성, 콜사이트 추출, 소스 검색 |
| `tools/ws/` | 웹소켓 프로토콜 프로브·protobuf 덤프 |
| `tools/frida/` | 대량 복호화 에이전트, 헤드리스 기동 스크립트 (41개) |
| **`logs/`** | 원시 로그·중간 산출물 (frida 크롤 로그 280개, http2 캡처 등) — 재현·감사용 |

---

## 🔑 핵심 발견 (요약)

1. **문자열 복호화** — DexGuard 보호를 Frida로 우회해 고유 문자열 **9,603개**(2,525 클래스) 복원. → [`data/strings/`](data/strings/), 리포트 §1·§15
2. **API 지도** — 앱이 쓰는 REST 엔드포인트 **432개**를 "메서드+호스트+경로+쿼리+인증여부"로 표화(GET 294·POST 112), 그중 **인증 불필요 74개**를 PC에서 실제 호출 검증. → [`data/endpoints/endpoints.tsv`](data/endpoints/endpoints.tsv), 리포트 §16·§17
3. **웹소켓 프로토콜** — 앱 전용 이진 피드(JSON 명령 배열 + protobuf 프레임) 역설계. 단 PC 클라이언트에는 첫 호스트가 데이터를 안 줌. → 리포트 §18, [`data/resources/realtime.proto`](data/resources/realtime.proto)
4. **정보 우위** — 아래 별도 정리.

---

## 🎯 정보 우위: "공지보다 먼저" 잡을 수 있는가 → **지갑 상태 API가 유일한 선행 소스**

호스트군을 나눠 전수 조사한 결과(리포트 §25), 공지에 **앞서 존재하는 공개 데이터는 입출금 지갑 상태(`status/*`)가 유일**하다.

### ✅ 지갑 config 선행생성 (신규상장, 과거증명 확정)
```
GET https://ccx.upbit.com/api/v1/status/network/histories?currency=<코인>&net_type=<망>&page=1&per=50
```
상장 코인은 거래지원 공지 **수주~수개월 전**에 `paused` 지갑 config가 생기고 지금도 공개 조회된다 — **2026-10-16 단일 배치 23개 코인이 10-19~12-23(10주)에 걸쳐 순차 상장**(DIA +68일). 전수표: **[`report/listing-config-signal.md`](report/listing-config-signal.md)**. **한계**: 어떤 티커가 배치에 있는지 열거하는 공개 경로가 없어, 티커를 알거나 유니버스를 스윕해야 한다.

### ⚠️ 상폐/유의 지갑 메시지 (공지와 동시 — 선점 아님, 정정)
```
GET https://ccx.upbit.com/api/v1/status/wallet   # message에 '**유의종목 지정' / '**거래지원 종료'
```
전수 실측 결과 지갑 상태변화는 유의 공지보다 **3~20초 뒤**(앞서지 않음). 이전의 'XCN +13분'은 XCN의 둘째 공지만 이긴 것 → 지갑은 공지의 **실시간 미러**일 뿐. 상세·정정: **[`report/delisting-wallet-signal.md`](report/delisting-wallet-signal.md)**. 탐지기: [`tools/monitor/wallet_signal.py`](tools/monitor/wallet_signal.py)

### ❌ 나머지는 전부 공지 후행/무관 (기각)
| 신호원 | 공지 대비 |
|---|---|
| `announcements` API | **기준(공개 최전선, ~1.1초 내 감지)** |
| 로고·국문백서 CDN (`logos/`, `whitepaper/ko/`) | 7~37분 **뒤** |
| `crix_master`/`coin_master`, `market/all` | 33초~5시간 **뒤**, PREVIEW·선행코드 0 |
| 광고(`ads`)·공시(`cms-disclosure`)·coin_info/pub | 미래예약 0·상장예고 0·타임스탬프 없음 |
| 공지 ID 순차 / 푸시(FCM) | 미발행 404 / 전달지연 뒤 |

→ **신규상장**: 모르는 코인 선발견은 지갑 config 열거 경로(미발견) 확보가 관건. **상폐/유의**: 지갑 메시지 폴링으로 지금 바로 선점 가능.

## 🤖 바로 쓰기 — 감시 봇

```bash
python tools/monitor/upbit_monitor.py                    # 공지·마스터·뉴스·공시 (합계 ~1.6 req/s)
python tools/monitor/upbit_monitor.py --seconds 3600 --quiet   # 1시간만
python tools/monitor/wallet_signal.py --interval 10      # 상폐/유의 지갑 메시지 선행 감시
python tools/monitor/wallet_signal.py --sweep TICKERS.txt # 티커 스윕으로 상장대기(paused-only) 후보 탐색
```

| 대상 | 간격 | 알림 조건 |
|---|---|---|
| `announcements/latest` | 1초 | `listed_at` 변화 → 신규·수정 공지 |
| 뉴스 / 공시 | 2초 / 60초 | 새 기사·공시 |
| `crix_master` | 10초 | 신규 마켓, 상태·개시시각 변경 |
| `coin_master`·광고·KV | 5분 | 신규 코드·설정 변경 |

평일 낮(11~21시 KST) 상장 공지 시간대에 띄워두고, `ALERT` 시 신규 상장 초기 규칙(매수 5분 제한, 지정가 외 2시간 제한 — 리포트 §10)을 적용해 개시 시각에 대기.

---

## ⚠️ 한계 / 미해결

- 웹소켓 첫 호스트가 비(非)앱 클라이언트에 데이터를 주지 않는 이유 미확인 (§18)
- 인증 필요 API 358개는 토큰이 없어 미호출 (경로·파라미터는 `endpoints.tsv`에 있음)
- 푸시 도착 시각 실측(폴링과 정량 비교) 미완 (§22)
- 복호화 실패 4,496건은 인스턴스 상태·다른 인자가 필요한 복호기

> 리포트 본문의 파일 경로(`decompile\…`, `analysis\…`, `results\…`)는 **정리 이전 작업 환경 기준**이다. 현재 위치는 위 디렉터리 표를 참고.
