# 매일 brief-YYYY-MM-DD 저장소 생성 활성화

현재 ECOS·수출입은행 두 키를 사용하는 수집 경로에 날짜별 저장소 보관 기능을 연결했습니다. 이 기능에는 추가로 GitHub 발행 토큰 한 개가 필요합니다. KRX나 기사 요약 키를 기다릴 필요는 없습니다.

## 1. GitHub 발행 토큰 만들기

GitHub 프로필 → Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token으로 이동합니다. [발급 화면](https://github.com/settings/personal-access-tokens)

| 항목 | 선택 |
|---|---|
| Token name | 예: MorningBriefing daily archive |
| Expiration | 조직 정책에 맞는 만료일 선택, 만료 전 교체 필요 |
| Resource owner | **MorningBriefing** |
| Repository access | **All repositories** |
| Repository permissions / Administration | **Read and write** |
| Repository permissions / Contents | **Read and write** |
| Metadata | **Read-only** — 보통 자동 포함 |

매일 생기는 새 저장소까지 접근해야 하므로 기존 저장소 하나만 지정하는 방식은 사용하지 않습니다. 위 Administration은 Repository permissions입니다. Organization permissions의 Administration을 추가로 켜라는 의미가 아닙니다.

GitHub는 생성 API에 `Repository creation: write` 대안도 제공합니다. 해당 권한을 사용할 수 있다면 Administration 대신 검토할 수 있지만, 이 안내는 기존에 설명한 Administration·Contents 조합을 기준으로 합니다. 날짜별 저장소 보관 기능에는 Pages 권한이 필요하지 않습니다. 전체 웹서비스 배포를 위해 토큰을 공용으로 사용할 경우 기존 전체 설치 안내의 Pages 권한도 확인하세요.

토큰 발급 계정 자체에도 조직에서 새 공개 저장소를 만들 권한이 있어야 합니다. 조직 승인 대기(Pending) 상태면 관리자가 승인해야 작동합니다. 토큰을 채팅에 보내지 않습니다.

## 2. Secret으로 등록

[허브 저장소 Secrets](https://github.com/MorningBriefing/morning-briefing/settings/secrets/actions)를 엽니다.

Settings → Secrets and variables → Actions → Secrets → New repository secret에서 다음처럼 등록합니다.

- **Name:** `GH_PUBLISH_TOKEN`
- **Secret:** 방금 발급받은 GitHub 토큰 값

기존 ECOS_API_KEY·EXIM_API_KEY는 조직 Secrets에서 계속 사용합니다. 키를 다시 등록하지 않아도 됩니다. 발행 토큰은 허브 저장소의 Secret 하나로 충분합니다.

## 3. 먼저 preview 시험

[Collect ECOS and EXIM](https://github.com/MorningBriefing/morning-briefing/actions/workflows/official-data.yml) → Run workflow → main → `daily_repository=preview`로 실행합니다.

실제 두 소스 수집과 오프라인 시험을 실행한 뒤, `Preview daily repository contents without writing` 단계에서 만들 예정인 `MorningBriefing/brief-오늘날짜`와 파일 목록을 표시합니다. preview는 새 저장소를 만들거나 기존 날짜별 저장소를 변경하지 않습니다. 기존 수집 결과의 허브 저장은 계속 수행합니다.

## 4. 전용 Variable 켜기

[허브 저장소 Variables](https://github.com/MorningBriefing/morning-briefing/settings/variables/actions) → New repository variable에서 다음처럼 입력합니다.

- **Name:** `DAILY_REPO_ENABLED`
- **Value:** `true`

Secret이 아닌 **Variable**입니다. 영문 대소문자를 그대로 사용합니다. 기존 `PUBLISH_ENABLED`는 전체 뉴스 브리핑의 스위치이므로 이번 설정에서는 변경하지 않습니다.

## 5. 최초 생성 시험

다시 Collect ECOS and EXIM → Run workflow → main → **`daily_repository=publish`**로 실행합니다.

성공하면 당일 `https://github.com/MorningBriefing/brief-YYYY-MM-DD`가 생성됩니다. 같은 날짜에 다시 publish로 실행하면 그 저장소를 재사용하고 결과를 갱신합니다. 다른 관리 주체의 같은 이름 저장소가 있으면 덮어쓰지 않고 실패합니다.

저장하는 내용은 분석 보고서 README, 원본 snapshot.json, HTML 보고서, 핵심통계·기준금리·CPI·환율 CSV입니다. 원격 커밋에 저장한 snapshot.json의 내용 해시까지 다시 읽어 대조합니다.

실패하면 해당 실행의 오류 코드와 `MorningBriefing official 날짜` Issue를 확인합니다. 토큰 값이나 키가 포함된 URL은 기록하지 않습니다.

## 6. 이후 정기 동작

매일 07:00 Asia/Seoul에 자료 수집을 시작하고, 성공한 당일 결과를 날짜별 저장소에 보관합니다. 날짜는 UTC가 아니라 한국 날짜입니다. GitHub의 예약 실행 지연과 수집 시간이 있으므로 정확히 07:00:00에 저장소가 생성되는 것을 보장하지 않습니다.

- 코드 변경에 따른 push 실행은 미리보기만 수행합니다.
- 수동 실행의 기본값은 preview입니다. 실제 생성을 원할 때 publish를 선택합니다.
- 정기 실행은 `DAILY_REPO_ENABLED=true`일 때 날짜별 저장소를 생성합니다.
- 중지하려면 이 Variable을 `false`로 바꿉니다. 두 소스 수집과 허브 저장은 계속됩니다.
- 향후 `PUBLISH_ENABLED=true`로 전체 브리핑을 운영하면 전체 발행 워크플로가 담당하고, 두 소스 전용 정기 실행은 중지됩니다.

## 검증 범위

날짜별 생성·재사용·내용 대조 로직과 미리보기는 자동 시험으로 확인했습니다. 실제 생성 API의 권한은 본인이 등록한 GH_PUBLISH_TOKEN으로 최초 publish가 성공해야 확인됩니다. 현재 안내만으로 새 저장소 생성이 이미 활성화되었다고 해석하지 않습니다.

## 공식 참고자료

- [토큰 발급·조직 승인](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)
- [조직 저장소 생성 API와 권한](https://docs.github.com/en/rest/repos/repos#create-an-organization-repository)
- [GitHub Actions Secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)
