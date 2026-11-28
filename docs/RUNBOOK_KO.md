# 시험 실행·발행 실패 확인·복구

## 매일의 정상 흐름

| 한국 시간 | 동작 | 확인 결과 |
|---|---|---|
| 07:00 | Publish daily briefing 시작 요청 | 시험 기록 확인 → 수집·요약 → 날짜별 저장소 → 허브 → Pages |
| 발행 직후 | 최대 12회, 20초 간격으로 공개 검증 | 최신 날짜·본문·내용 해시·아카이브·별도 저장소 대조 |
| 07:30 | Verify daily publication 시작 요청 | 오늘 호가 없거나 내용이 다르면 Issue 생성 및 워크플로 실패 |

07:00은 GitHub Actions의 시작 요청 시각입니다. 큐 지연과 수집·배포 시간이 있으므로 그 시각에 화면이 즉시 바뀐다고 보장하지 않습니다. 두 예약 작업 모두 GitHub에 의존합니다. 외부 가용성 보장이 필요하면 별도 외부 모니터를 두어야 합니다.

## 최초 시험 순서

1. `Offline checks` 성공 확인.
2. `Manual rehearsal / fixture` 실행 후 아티팩트 `index.html` 확인.
3. Secret 5개 등록 후 `Manual rehearsal / live` 실행. `doctor`는 키 존재·허브 접근을 읽기 방식으로 확인하고, build는 실제 API와 RSS를 호출합니다. 새 저장소를 만들거나 Pages를 변경하지 않습니다.
4. `rehearsal-live` 아티팩트의 `report.json` 확인. 각 수치의 기준 기간·출처·단위, 환율 비교일, 국가별 기사 개수, 원문 링크, 언어를 표본 대조합니다. 슬롯이 비면 진단 코드를 확인합니다.
5. `Manual rehearsal / failure-drill` 실행. 출처 없는 수치를 넣었을 때 검증기가 거부했음을 성공 결과로 확인합니다.
6. `Verify daily publication / simulate_failure=true` 실행. **빨간색 실행과 `monitor-test` Issue 생성이 기대 결과**입니다. 이 시험으로 알림 권한과 Issue 생성 경로를 확인합니다. 실제 데이터·키를 수정하지 않습니다.
7. Variables에서 `PUBLISH_ENABLED=true` 설정 후 07:00 이후 수동 발행.
8. Pages 주소와 날짜별 저장소를 확인한 뒤 시험 Issue를 닫습니다.

소스를 변경하면 `live`와 `failure-drill`을 새 main SHA에서 다시 통과해야 합니다. 시험 결과는 GitHub의 workflow run 메타데이터에서 확인합니다. 오래된 실행 기록을 삭제하면 재시험이 필요할 수 있습니다.

## 어떤 실패를 감지하나

| 문제 | 결과 |
|---|---|
| Secret 누락·잘못된 키 | 실제 시험의 provider readiness 실패, 보고서에 진단 코드 |
| RSS 차단·삭제·게시 시각 없음·너무 오래된 기사 | 해당 후보 제외, 부족 슬롯 빈칸 |
| 국내 언론사 중복 | 선택 단계에서 제외, 검증 단계에서도 거부 |
| 전망·투자의견·근거 없는 요약 | 사전 필터·요약 검증에서 제외; 완벽한 자동 분류를 보장하지 않음 |
| 모든 지표·기사가 비어 있음 | 발행 중단, 기존 허브 유지, publish 실패 Issue |
| 일부 데이터 부족 | 빈칸으로 발행, `quality=degraded`, quality Issue |
| 조직 저장소 생성 불가 | publish 단계 실패. 계정 권한·PAT owner·승인·조직 정책 확인 |
| 같은 날짜 저장소 이미 존재 | 관리 주체가 일치하면 재사용; 무관한 기존 저장소면 덮어쓰지 않음 |
| Git ref 동시 갱신 충돌 | 새 상태를 다시 읽고 최대 3회 시도, 강제 푸시 없음 |
| 날짜별 저장소 커밋 후 허브 실패 | daily 저장소는 남을 수 있음. 같은 날 재실행으로 허브 복구 |
| Pages 반영 지연·오류 | 공개 검증 실패 및 Issue; 07:30 추가 확인 |
| 오늘 최신호 없음·HTML과 JSON 불일치 | 공개 검증 실패 및 monitor Issue |
| Issue 쓰기 권한 차단 | 알림 단계 자체도 실패. Actions 화면에서 직접 확인 필요 |

## GitHub에서 확인할 위치

- 저장소 `Actions`: 실패한 실행을 열고 빨간 단계의 통제된 오류 코드를 확인합니다.
- 실행의 `Artifacts`: `report.json`의 `missing_metrics`, `articles`, `diagnostics`를 확인합니다.
- 저장소 `Issues`: `MorningBriefing publish 날짜`, `MorningBriefing monitor 날짜`, `MorningBriefing quality 날짜`.
- 같은 종류·같은 날짜에 열린 Issue가 이미 있으면 재사용하며 중복 생성하지 않습니다. 복구 시 자동으로 닫지는 않으므로 검증 후 수동으로 닫습니다.
- 이메일 수신을 원하면 GitHub 저장소의 Watch/알림 설정을 본인 환경에 맞춥니다. Issue 생성 자체가 이메일 전달을 보장하지는 않습니다.

## 오류 코드별 조치

| 오류 또는 진단 | 확인 사항 |
|---|---|
| `missing_secrets:...` | Secret 이름·대소문자, 저장 위치가 허브인지 |
| `remote_error_401`, `request_failed_or_not_approved` | 키 값·만료·개별 API 승인 상태 |
| `remote_error_403` | 조직 PAT 승인, Resource owner, 레포지토리 범위, 조직 정책, Actions 허용 여부 |
| `series_not_unambiguously_identified` | ECOS에서 통계 명칭 변경 여부. 로컬 `ecos-catalog`로 정확한 이름을 조회하고, 동일 개념·단위를 확인한 후 settings의 alias 수정 |
| `unit_or_period_mismatch` | 성장률과 지수 등 서로 다른 통계 개념을 혼동하지 않았는지 |
| `cpi_yoy_unavailable` | 901Y009 총지수의 항목 코드·기간·단위 확인. 임의 값으로 대체 금지 |
| `feed_unavailable_or_invalid` | 언론사 RSS 서비스 안내에서 새 주소 확인 후 sources 수정 |
| `summarizer / request_failed` | OpenAI 프로젝트 키·잔액·요청 제한·모델 접근 권한 |
| `successful_live_and_failure_drill_rehearsals_required_for_this_commit` | main에서 두 mode를 다시 실행 |
| `existing_daily_repository_has_different_owner_marker` | 기존 날짜별 저장소 내용과 관리 주체 확인. 표식을 무작정 바꾸지 않음 |
| `existing_pages_branch_has_different_owner_marker` | gh-pages에 기존 다른 사이트가 있는지 확인 |
| `existing_pages_configuration_differs` | Pages 소스가 gh-pages / root인지, 기존 사이트와 충돌하는지 |
| `latest_issue_missing_or_stale` | 발행 실행 여부, Pages 빌드 상태, CDN 반영 여부 |
| `public_content_digest_mismatch`, `homepage_does_not_match_latest_issue` | Pages 전파 중일 수 있음. 잠시 후 검증 재실행; 지속되면 허브 커밋 확인 |
| `daily_repository_mismatch` | 아카이브가 가리키는 날짜별 저장소 커밋과 brief.json 내용 대조 |

원격 API의 오류 본문·키가 포함된 URL을 로그에 출력하지 않습니다. 따라서 키 오류와 네트워크 차단이 같은 진단 코드로 나타날 수 있습니다. 기관의 콘솔과 실제 시험으로 구분합니다.

## 복구 및 같은 날 재발행

1. 원인을 고칩니다. Secret만 교체했다면 main 코드는 바뀌지 않습니다.
2. 코드·설정을 바꿨다면 새 SHA에서 실제 시험과 실패 감지 시험을 다시 실행합니다.
3. `Publish daily briefing → Run workflow`를 실행합니다.
4. 당일 `brief-YYYY-MM-DD`를 재사용하고 아카이브의 같은 날짜 항목을 대체합니다. 새 날짜를 덧붙이거나 아카이브를 통째로 초기화하지 않습니다.
5. `Verify daily publication`을 `simulate_failure=false`로 실행해 정상 결과를 확인합니다.
6. 실패 Issue에 본인이 복구 결과를 기록하고 닫습니다.

이 패키지는 과거 날짜를 지정한 새로운 실수집·재발행을 막습니다. 최신값 API를 과거 날짜 데이터처럼 보이게 만드는 것을 피하기 위해서입니다. 과거호 정정이 필요하면 당시 저장한 원본과 수정 사유를 근거로 별도의 명시적인 정정 절차를 설계해야 합니다.

## 중지·키 교체·지속 운영

- `PUBLISH_ENABLED=false`: 새 자동 발행·예약 점검 중지. 기존 페이지 유지.
- 키 교체: Secrets에서 Update → live 시험 재실행 → 필요하면 수동 발행.
- 키 유출: 해당 기관에서 폐기·재발급 후 Secret 교체. 공개 저장소에 적었다면 파일 삭제만으로 Git 이력에서 없어지지 않습니다.
- 소스 제공 조건·RSS 주소·모델 가용성은 바뀔 수 있으므로 품질 Issue를 읽고 업데이트합니다.
- 공개 저장소의 예약 작업은 비활동 시 중단될 수 있습니다. main을 직접 수정하지 않는 발행 구조이므로 Actions의 스케줄 활성 상태를 주기적으로 확인합니다.
