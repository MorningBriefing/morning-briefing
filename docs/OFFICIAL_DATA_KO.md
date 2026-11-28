# 두 공식자료를 먼저 수집하는 현재 운영 단계

현재 등록한 `ECOS_API_KEY`, `EXIM_API_KEY`만으로 수집·분석합니다. 이 단계에는 KRX·요약 API 키와 조직 저장소 생성 PAT가 필요하지 않습니다.

조직 Secrets에서 Visibility를 Public repositories로 설정했고 이 저장소가 public이면 사용할 수 있습니다. 시크릿을 중복하여 저장소 수준에 다시 등록할 필요는 없습니다. 실제 사용 가능 여부는 Actions의 수집 결과로 확인합니다. 키 값은 출력하거나 커밋하지 않습니다.

## 실행

`Actions → Collect ECOS and EXIM → Run workflow`에서 main을 선택합니다. 소스 수정 시에도 자동으로 실행하며, 전체 브리핑 발행이 켜지기 전까지 매일 07:00 KST에 두 소스 수집을 예약합니다.

초록색 완료는 두 API 모두 실제 자료를 반환했다는 뜻입니다. 한쪽만 성공하면 성공한 자료도 보고서에 남긴 뒤 마지막 상태 확인에서 실패로 표시합니다. 아티팩트와 저장소의 실행별 결과에서 어떤 소스가 실패했는지 확인할 수 있습니다.

수집이나 결과 저장이 실패하면 기본 GITHUB_TOKEN으로 `MorningBriefing official 날짜` Issue를 생성합니다. 같은 날짜의 열린 실패 Issue는 재사용합니다. 앱 접근 권한과 두 시크릿은 2026-11-28 실제 실행에서 확인했습니다.

## 결과

- `data/official/latest/analysis.md`: 가장 최근 유효한 수집의 설명·비교표.
- `data/official/latest/snapshot.json`: 출처별 인증키 전달 여부, 실제 수신 여부, 수집 시각, 관측치와 기술통계.
- `data/official/latest/ecos_catalog.csv`: ECOS 핵심통계 원자료.
- `data/official/latest/rate_history.csv`: 최근 약 1년 기준금리 관측치.
- `data/official/latest/cpi_history.csv`: 최근 약 3년 총지수 관측치.
- `data/official/latest/fx_history.csv`: 최근 45일 달력 구간에서 확인한 6개 통화 고시.
- `data/official/latest/macro.csv`, `fx.csv`: 주요 지표와 환율 비교.
- `data/official/latest/index.html`: 내려받아 볼 수 있는 독립 HTML 보고서.
- `data/official/runs/실행번호/`: 성공·실패를 포함한 실행별 결과 보존.

당일 11시 이후 수동 수집은 당일 고시도 조회합니다. 07:00 정기 수집은 전일 이전부터 조회합니다. 자료 기준일과 실제 수집 시각을 구분해 표시합니다. 전일 대비는 직전 확인 고시일 대비입니다. 시계열의 시작·끝·관측 개수·최솟값·최댓값·평균은 실제 수신한 자료로만 계산합니다. 보간·전망·매수매도 의견은 넣지 않습니다.

핵심통계와 단위가 맞지 않는 항목은 빈칸으로 남깁니다. ECOS의 CPI 지수 변화와 물가상승률은 서로 다른 통계이므로 구분합니다.

## 전체 브리핑과의 관계

이 단계는 기존 허브 내에 공식 관측치를 저장합니다. 날짜별 저장소에도 보관하려면 [날짜별 저장소 활성화 안내](DAILY_REPOSITORY_KO.md)에 따라 GH_PUBLISH_TOKEN과 DAILY_REPO_ENABLED를 설정합니다. 이 기능은 KRX·요약 키 없이 두 공식자료로 사용할 수 있습니다. `PUBLISH_ENABLED=true`이면 두 소스 전용 정기 실행은 중지하고 전체 발행 워크플로가 담당합니다.

데이터 결과 커밋은 main SHA를 바꾸므로, 전체 발행을 켜기 직전에 전용 정기 실행을 중지하고 최종 SHA에서 live·failure-drill 시험을 수행해야 합니다.
