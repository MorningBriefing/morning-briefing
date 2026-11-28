# MorningBriefing

**현재는 ECOS·수출입은행 두 API부터 수집·분석할 수 있습니다.** [두 소스 실행 안내](docs/OFFICIAL_DATA_KO.md) · [최신 수집·분석 결과](data/official/latest/analysis.md) · [실행 기록](https://github.com/MorningBriefing/morning-briefing/actions/workflows/official-data.yml)

**매일 날짜별 저장소 생성:** [활성화 안내](docs/DAILY_REPOSITORY_KO.md). 현재 두 소스 결과만으로도 보관할 수 있습니다. `GH_PUBLISH_TOKEN`을 Secret으로 등록하고 `DAILY_REPO_ENABLED=true`를 Variable로 설정한 뒤 수동 publish 시험을 진행합니다.

매일 한국 시간 07:00에 국내·글로벌 경제 브리핑을 만드는 Python 표준 라이브러리 기반 서비스입니다.

**현재 운영 상태(2026-11-28):** 조직 앱 접근과 코드 쓰기 권한을 확인했고, ECOS·수출입은행 두 키를 사용한 실제 수집과 저장에 성공했습니다. 두 소스 전용 수집은 매일 07:00 KST에 예약되어 있습니다. 날짜별 저장소 보관 기능은 전용 토큰·스위치·시험 후 활성화합니다. 전체 뉴스 브리핑은 나머지 데이터·요약 키가 필요합니다. `preview/`는 실제 수치가 없는 초기 화면 예시입니다.

## 시작하기

1. [설치·시크릿 설정 안내](docs/SETUP_KO.md)에 따라 `MorningBriefing/morning-briefing`을 생성하고 코드를 업로드합니다.
2. GitHub Actions에 API 키 4개와 발행 토큰 1개를 등록합니다.
3. `Manual rehearsal`의 `fixture`, `live`, `failure-drill`을 실행합니다.
4. `Verify daily publication`의 `simulate_failure=true`를 실행해 실패 Issue가 생성되는지 확인합니다. 이 시험 실행이 빨간색인 것은 정상입니다.
5. 시험이 끝나면 저장소 변수 `PUBLISH_ENABLED=true`를 설정하고 `Publish daily briefing`을 수동 실행합니다.
6. 공개 페이지 검증까지 통과하면 다음 날부터 예약 발행합니다.

예정 고정 주소: **https://morningbriefing.github.io/morning-briefing/**

위 주소는 전체 브리핑의 예정 주소이며 아직 공개 배포를 확인한 주소가 아닙니다. 현재 수집 결과는 [최신 분석 보고서](data/official/latest/analysis.md)에서 확인합니다.

## 수록 내용

| 구분 | 내용 |
|---|---|
| 국내 지표 | 기준금리, 소비자물가 상승률(전년동월비), 실질 GDP 성장률(계절조정 전기비), 실업률 |
| 환율 | USD, EUR, 100 JPY, CNH, GBP, AUD의 원화 매매기준율 및 직전 확인 고시일 대비 |
| 주식시장 | 코스피·코스닥 최근 확인 거래일 종가와 직전 확인 거래일 대비 |
| 국내 기사 | 서로 다른 국내 언론사 5개 슬롯, 한국어 제목·요약 |
| 글로벌 기사 | 미국·영국·프랑스·호주 각 5개 슬롯, 한국어 제목 |
| 글로벌 요약 언어 | 미국·영국·호주: 영어 / 프랑스: 프랑스어 |
| 모든 기사 | 언론사, 대상 국가, 게시 시각(KST), 원문 URL, RSS 발췌문에 근거한 짧은 요약 |

미확인 수치는 JSON의 `null`, 화면의 빈칸입니다. 적합한 기사를 찾지 못하면 빈 기사 슬롯을 남깁니다. 수치를 추정하거나 전망·투자의견 기사로 개수를 채우지 않습니다. AI 요약과 별도 검증 단계는 오류를 줄이는 장치이며 사실 검증을 보장하지는 않습니다.

## 발행 구조

- `main`: 수집·검증 코드와 워크플로. 일간 발행으로 수정하지 않습니다.
- `gh-pages`: 최신호 화면, `latest.json`, `health.json`, `archive.json`, `issues/YYYY-MM-DD/`.
- `MorningBriefing/brief-YYYY-MM-DD`: 당일 `brief.json`, `index.html`, 검증 보고서. 같은 날 재실행하면 재사용합니다.
- 날짜별 저장소 생성 후 허브를 갱신합니다. 두 저장소 간 트랜잭션은 불가능하므로 중간 실패는 재실행으로 복구하며, 실패 Issue에 기록합니다.
- 허브 내 최신호·아카이브·본문 갱신은 한 Git 커밋입니다. 충돌하면 다시 읽어 병합하고 강제 푸시하지 않습니다. Pages의 CDN 반영까지 원자적이라는 뜻은 아니며 공개 URL을 별도 검증합니다.
- 데이터가 모두 비면 발행을 중단하고 기존 최신호를 유지합니다. 일부 결측은 빈칸으로 발행하고 품질 알림 Issue를 만듭니다.
- 국내외 경제 뉴스는 최근 48시간 중 07:00 이전 게시 기사에서 고릅니다. 월요일·휴일에도 기사 개수를 맞추기 위해 기간을 임의로 늘리지 않습니다.
- 환율·지수는 어제부터 최대 20일을 역순 조회해 실제 응답을 확인합니다. 휴장일을 평일로 추정하지 않습니다.
- 최신 공표 통계 API는 과거 공표 시각의 빈티지를 제공하지 않으므로 과거 날짜의 새로운 수집·발행은 지원하지 않습니다. 과거호는 당시 저장한 결과를 보여 줍니다.
- 뉴스의 기준 시각은 07:00, 경제지표는 실제 수집 시각에 확인된 공식 공표치입니다. 지연 실행 시 수집 완료 시각을 표시합니다.

## 로컬 시험

Python 3.11 이상. 별도 패키지나 모델 SDK 설치가 필요하지 않습니다. 저장소 루트에서 실행합니다.

```bash
export PYTHONPATH=src
python -m unittest discover -s tests -v
python -m briefing build --demo --out out
python -m briefing failure-drill
```

Windows PowerShell에서는 첫 줄을 `$env:PYTHONPATH = "src"`로 바꿉니다. `out/index.html`을 브라우저로 열 수 있습니다. 서버 없이 탭이 작동하며, JavaScript가 꺼져 있으면 두 섹션을 모두 보여 줍니다.

실제 키는 환경변수로 등록한 뒤 다음을 실행합니다. 키 값을 명령 기록이나 파일에 적지 않는 것이 좋습니다.

```bash
python -m briefing doctor
python -m briefing build --require-live-ready --out out
python -m briefing validate out/brief.json
```

로컬 수집은 발행하지 않습니다. 운영 발행은 같은 소스 SHA의 성공한 `live`·`failure-drill` 시험을 확인하는 GitHub Actions 경로를 사용합니다.

## 운영 문서

- [설치 및 시크릿 발급](docs/SETUP_KO.md)
- [시험·실패 확인·재발행](docs/RUNBOOK_KO.md)
- [데이터·기사 정책과 확인 한계](docs/DATA_POLICY_KO.md)
- [검증 기록](docs/VALIDATION_KO.md)

GitHub Actions의 예약 시각은 실행 보장 시각이 아닙니다. `0 22 * * *`는 KST 07:00 실행을 요청하며, 수집·요약·Pages 반영 시간이 더해집니다. 07:30 별도 점검으로 미발행을 확인합니다. 예약 워크플로 자체가 누락되면 같은 플랫폼의 점검도 영향을 받을 수 있습니다.
