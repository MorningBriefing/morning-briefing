# MorningBriefing 설치 및 시크릿 설정 안내

작성 기준: 2026-11-28. 화면의 메뉴 명칭은 GitHub 및 각 제공기관의 개편에 따라 달라질 수 있습니다.

## 1. 먼저 구분할 것

ChatGPT의 GitHub 연결 권한과, 매일 GitHub Actions가 사용할 발행 토큰은 별개입니다. ChatGPT에 GitHub를 연결해도 Actions의 API 키나 발행 토큰은 자동으로 등록되지 않습니다.

2026-11-28 MorningBriefing 조직의 앱 설치와 코드 쓰기 권한을 확인했고, 누락된 워크플로를 복구했습니다. ECOS·EXIM 키는 조직 Secrets의 Public repositories 범위에서 실제 호출에 성공했습니다. 아래 전체 설치 절차 중 해당 두 키를 다시 등록할 필요는 없습니다. 토큰은 발급 계정이 가진 권한 이상을 부여하지 않습니다.

해야 할 일은 ① 코드 업로드, ② 데이터 API 키 3개와 요약 API 키 1개 발급, ③ GitHub 발행 토큰 1개 발급, ④ 저장소 Secrets 등록, ⑤ 수동 시험, ⑥ 자동 발행 활성화 순서입니다.

## 2. 허브 저장소 생성 및 코드 업로드

권장 저장소는 **MorningBriefing/morning-briefing**이며 공개 저장소로 사용합니다. 이미 같은 이름의 저장소가 있다면 기존 코드를 덮어쓰지 말고 내용을 확인한 뒤 통합해야 합니다.

Git과 [GitHub CLI](https://cli.github.com/)가 설치되어 있다면 ZIP을 풀고 그 안의 `morning-briefing` 폴더에서 다음을 차례대로 실행합니다. 이 방법에서는 웹에서 같은 저장소를 먼저 만들지 않습니다.

```bash
git init -b main
git add .
git commit -m "Build MorningBriefing economic briefing service"
gh auth login --hostname github.com --git-protocol https --web --scopes workflow
gh repo create MorningBriefing/morning-briefing --public --source=. --remote=origin --push
```

`gh auth login`에서 조직에 가입한 본인 계정을 사용합니다. 이때 브라우저에서 로그인하며 비밀번호나 토큰을 채팅에 보낼 필요가 없습니다. GitHub가 조직 SSO 승인을 요구하면 해당 조직에 승인합니다. 최초 업로드 인증은 매일 발행에 쓰는 `GH_PUBLISH_TOKEN`과 별개입니다. 워크플로 파일을 업로드하므로 최초 업로드용 인증에는 workflow 쓰기 권한이 필요할 수 있습니다.

웹 업로드를 선호하면 GitHub의 New repository에서 Owner를 `MorningBriefing`, 이름을 `morning-briefing`, 공개 범위를 `Public`으로 생성한 뒤 파일들을 업로드합니다. `.github/workflows` 폴더가 반드시 **저장소 최상위**에 있어야 합니다. `morning-briefing/morning-briefing/.github`처럼 한 단계 더 감싸면 실행되지 않습니다. 웹 업로드에서 숨은 폴더를 누락하기 쉬우므로 업로드 후 경로를 확인합니다.

기본 브랜치는 `main`이어야 합니다. 저장소 Actions 탭에서 `Offline checks`가 성공하는지 확인하세요. 이 단계는 API 키를 사용하지 않습니다.

## 3. ECOS_API_KEY — 한국은행 통계

1. [한국은행 ECOS Open API](https://ecos.bok.or.kr/api/)에 접속합니다.
2. `OPEN API 인증키 신청` 메뉴에서 약관 동의와 신청 정보를 입력합니다. 기관이 요구하는 가입·인증 절차를 마칩니다.
3. 발급된 **본인 인증키**를 복사합니다. 예제의 `sample`은 운영 키로 쓰지 않습니다.
4. 아래 7절 방법으로 `ECOS_API_KEY`라는 이름으로 등록합니다.

이 서비스는 ECOS의 `KeyStatisticList`에서 기준금리·물가상승률·성장률·실업률의 정확한 이름과 단위를 확인합니다. CPI 상승률이 직접 없으면 동일 총지수의 전년 동월 값으로 계산합니다. 다른 지표를 임의로 대체하지 않습니다.

## 4. EXIM_API_KEY — 한국수출입은행 환율

1. [한국수출입은행 현재환율 Open API 안내](https://www.koreaexim.go.kr/ir/HPHKIR020M01?apino=2&viewtype=C)에 접속합니다. 페이지가 이동하면 한국수출입은행 홈페이지에서 `Open API` 또는 `현재환율 API`를 검색합니다.
2. `인증키 발급신청` 메뉴에서 이용 목적 등을 입력하고 발급 절차를 마칩니다.
3. 받은 키를 `EXIM_API_KEY`로 등록합니다.
4. 실제 수집 시험에서 최신 확인 고시일이 표시되는지 확인합니다.

공공데이터포털의 일반 서비스키와 이 기관의 인증키를 혼동하지 마세요. [공식 공공데이터 안내](https://www.data.go.kr/data/3068846/openapi.do)에 따르면 기존 API 도메인은 2026-04-30 종료 예정이었으며 코드에는 새 도메인 `oapi.koreaexim.go.kr`을 사용했습니다.

07:00에 당일 환율이 이미 고시됐다고 가정하지 않습니다. 전일 이전의 실제 응답으로 최근 고시일과 그 직전 고시일을 확인해 비교합니다.

## 5. KRX_API_KEY — 한국거래소 지수

1. [KRX OPEN API](https://openapi.krx.co.kr/)에 가입하고 로그인합니다.
2. `마이페이지 → API 인증키 신청`에서 키를 신청하고 발급·승인 상태를 확인합니다.
3. `서비스 이용 → 지수`에서 다음 두 서비스를 각각 확인하고, 이용신청·승인 절차가 있으면 모두 완료합니다.
   - **KOSPI 시리즈 일별시세정보** (`kospi_dd_trd`)
   - **KOSDAQ 시리즈 일별시세정보** (`kosdaq_dd_trd`)
4. 본인 인증키를 `KRX_API_KEY`로 등록합니다.

키가 존재해도 개별 서비스 이용 권한이 없으면 호출이 실패할 수 있습니다. 공식 페이지의 `샘플 인증키`와 본인의 운영 키를 구분하세요. 이 코드는 HTTP 헤더 `AUTH_KEY`로 키를 전달합니다. 현재 제공 조건과 공개 웹서비스에서의 재이용 범위는 신청 시 제시되는 이용약관에서 확인하세요.

## 6. SUMMARIZER_API_KEY — 기사 번역·요약

이 구현은 **OpenAI API**를 사용합니다. 임의의 다른 회사 API 키를 같은 칸에 넣어도 동작하지 않습니다.

1. [OpenAI API 플랫폼](https://platform.openai.com/)에 로그인합니다.
2. 이 서비스에 사용할 프로젝트를 선택하거나 만듭니다.
3. 프로젝트의 `API keys`에서 새 비밀 키를 만듭니다. 가능하면 프로젝트 전용 서비스 계정을 사용합니다.
4. 해당 프로젝트에서 모델을 호출할 수 있는지, 결제·크레딧·사용 한도가 충분한지 확인합니다. ChatGPT 구독 상태만으로 이 프로그램의 API 호출 권한이나 잔액을 판단하지 마세요.
5. 키를 `SUMMARIZER_API_KEY`로 등록합니다.

기본 모델은 `gpt-4.1-mini`입니다. 계정에서 다른 Chat Completions 호환 모델을 사용할 경우 저장소 **Variable** `SUMMARY_MODEL`로 변경합니다. JSON 응답 모드와 지정 언어 출력을 지원해야 하며 `live` 시험으로 확인합니다. 모델별 사용 가능 여부와 과금은 [공식 문서](https://developers.openai.com/api/docs/quickstart)와 플랫폼에서 확인합니다.

국가별 후보 최대 18건, 전체 최대 90건을 검토합니다. 포함 후보는 별도 검증 호출을 한 번 더 하므로 상한은 최대 180회입니다. 보통은 각국 5건 확보 시 중단합니다. 실제 비용은 입력 길이·선택 모델·탈락률에 따라 달라집니다. 공급자 요금은 코드에 고정하지 않았습니다.

## 7. GH_PUBLISH_TOKEN — 조직 저장소 생성·갱신

이름은 **`GH_PUBLISH_TOKEN`**입니다. `GITHUB_TOKEN`이라는 Secret을 새로 만들지 않습니다. 기본 `GITHUB_TOKEN`은 이 워크플로에서 현재 저장소의 실행 조회와 실패 Issue 생성에만 사용합니다. 새 날짜별 조직 저장소 생성은 별도 토큰이 수행합니다.

### 발급 절차

1. GitHub 오른쪽 프로필 사진 → `Settings` → `Developer settings` → `Personal access tokens` → `Fine-grained tokens` → `Generate new token`으로 이동합니다. [발급 화면](https://github.com/settings/personal-access-tokens)
2. Token name: 예를 들어 `MorningBriefing publisher`.
3. Expiration: 조직 정책이 허용하는 기간으로 정하고 만료일을 별도로 기록합니다. 만료 전 새 키로 교체해야 합니다.
4. **Resource owner: `MorningBriefing`**을 선택합니다. 개인 계정 소유로 만들면 조직 운영용 설정이 아닙니다.
5. **Repository access: `All repositories`**를 선택합니다. 매일 새 저장소를 만들어야 하므로 이미 존재하는 한 저장소만 선택하는 방식은 적합하지 않습니다. 이 선택은 해당 조직의 저장소 전체에 지정한 권한을 주므로 조직 전용 자동화 계정 사용도 고려할 수 있습니다.
6. Repository permissions는 아래 표처럼 설정합니다.

| 권한 | 수준 | 이 구현에서 필요한 이유 |
|---|---|---|
| Administration | Read and write | 새 날짜별 조직 저장소 생성 |
| Contents | Read and write | 날짜별 저장소와 허브 `gh-pages`의 Git 데이터 읽기·쓰기 |
| Pages | Read and write | 허브 Pages 초기 설정 및 설정 확인 |
| Metadata | Read-only | 기본 저장소 정보 조회; 보통 자동 포함 |

GitHub의 최신 API는 저장소 생성에 `Repository creation: write` 대안도 안내합니다. 이 패키지는 앞서 요청한 Administration·Contents·Pages 조합으로 설명합니다. 권한 이름이 보이지 않거나 조직 보안 정책이 다르면 조직 관리자와 확인합니다.

7. 토큰을 생성해 한 번 표시되는 값을 복사하고 `GH_PUBLISH_TOKEN`으로 등록합니다.
8. `Pending` 상태라면 조직 관리자의 승인을 받아야 합니다. 조직 설정의 Personal access tokens 요청 목록에서 승인 상태를 확인합니다.

**Organization permissions의 Administration을 추가로 켜라는 뜻은 아닙니다.** 위 표는 Repository permissions입니다. 발급 계정 자체에도 조직에서 저장소를 만들 권한과 허브를 관리할 권한이 있어야 합니다. `MorningBriefing`이 Resource owner 목록에 없다면 조직 멤버십, 로그인 계정, 조직의 PAT 정책부터 확인합니다.

이 토큰에는 런타임용 `Workflows: write`, `Issues: write`, `Actions: write`가 필요하지 않습니다. `Actions: read`와 `Issues: write`는 워크플로 YAML이 기본 `GITHUB_TOKEN`에 부여합니다. 최초 코드 업로드 인증에서 workflow 권한을 요구하는 경우와 구분하세요.

## 8. GitHub에 Secret 5개 등록

아래는 **허브 저장소에 직접 등록하는 방법**입니다. 조직 Secrets에 저장하고 허브 저장소 접근을 허용하는 방법도 지원합니다. 현재 ECOS·EXIM 키는 조직 수준에 등록되어 정상 작동하므로 중복 등록할 필요가 없습니다.

1. `https://github.com/MorningBriefing/morning-briefing`을 엽니다.
2. `Settings → Secrets and variables → Actions → Secrets`를 엽니다.
3. `New repository secret`을 눌러 이름과 발급 값을 입력한 뒤 `Add secret`을 누릅니다.
4. 아래 5개를 각각 등록합니다. 대소문자와 밑줄을 그대로 사용합니다.

| Name | Secret에 붙여 넣는 값 |
|---|---|
| ECOS_API_KEY | 한국은행에서 발급한 본인 키 |
| EXIM_API_KEY | 한국수출입은행에서 발급한 본인 키 |
| KRX_API_KEY | 한국거래소에서 발급한 본인 키 |
| SUMMARIZER_API_KEY | OpenAI API 프로젝트 키 |
| GH_PUBLISH_TOKEN | MorningBriefing을 Resource owner로 발급한 GitHub 토큰 |

등록 후 값이 다시 보이지 않는 것은 정상입니다. 잘못 등록했다면 Update로 교체합니다. 키를 채팅, README, Issue, 스크린샷에 붙이지 마세요.

날짜별 저장소에는 Secret을 등록하지 않습니다. 모든 수집·발행 워크플로는 허브에서 실행됩니다.

## 9. Actions와 Pages 설정

- `Settings → Actions → General`에서 워크플로 실행을 허용합니다. 조직 정책으로 Actions가 차단되어 있으면 조직 관리자가 허용해야 합니다.
- 사용 Action은 `actions/checkout`, `actions/setup-python`, `actions/upload-artifact`입니다.
- Issues 기능을 활성화합니다. 토큰 정책이 워크플로의 `issues: write`를 막으면 실패 Issue 생성도 막히므로 다음 절의 실제 시험이 필요합니다.
- Pages는 최초 발행 시 `gh-pages` 브랜치 루트로 자동 설정합니다. **빈 상태에서 먼저 gh-pages를 선택하려고 할 필요가 없습니다.**
- 기존 Pages가 다른 소스를 쓰면 자동으로 덮어쓰지 않고 실패합니다. 확인 후 `Settings → Pages → Build and deployment → Deploy from a branch → gh-pages / (root)`로 맞추거나 별도 허브 이름을 선택합니다.
- `PUBLISH_ENABLED`는 이때 아직 만들지 않거나 `false`로 둡니다.

## 10. 실발행 전 수동 시험

저장소 `Actions → Manual rehearsal → Run workflow`에서 브랜치 `main`을 선택하고 아래를 각각 실행합니다.

| mode | 하는 일 | 통과 기준 |
|---|---|---|
| fixture | 외부 호출 없는 빈 화면 생성, 단위·통합 시험 | 초록색, 아티팩트의 index.html 열림 |
| live | Secret 존재·허브 접근 확인, 실제 데이터 수집·번역·요약 | 초록색, 각 공급자에서 최소 1개 지표 및 국가마다 최소 1건 기사 확보 |
| failure-drill | 출처 없는 수치를 넣어 검증기가 거부하는지 시험 | 거부를 정상 검출하고 초록색으로 종료 |

`live`는 수집만 하며 저장소 생성·페이지 발행을 하지 않습니다. 비용이 발생할 수 있는 요약 API를 호출합니다. `rehearsal-live` 아티팩트를 내려받아 `index.html`, `report.json`, `brief.json`을 확인하세요. `quality=degraded`면 일부 항목이 빈칸이라는 뜻입니다. 사용자는 최종 활성화 전에 그 빈칸이 수용 가능한지 검토해야 합니다.

이어서 `Actions → Verify daily publication → Run workflow → simulate_failure=true`를 실행합니다. 의도적으로 실행이 빨간색으로 끝나고, Issues에 `MorningBriefing monitor-test 날짜`가 생성되면 **실패 통보 경로**가 작동하는 것입니다. 시험 Issue를 확인 후 닫으세요. 이 시험은 API 키를 파괴하거나 실제 저장소를 삭제하지 않습니다.

## 11. 최초 발행 및 매일 발행 켜기

1. `Settings → Secrets and variables → Actions → Variables`를 엽니다.
2. `New repository variable`에서 Name `PUBLISH_ENABLED`, Value `true`를 저장합니다. Secret이 아닌 Variable입니다.
3. 한국 시간 07:00 이후에 `Actions → Publish daily briefing → Run workflow`를 실행합니다.
4. 당일 `brief-YYYY-MM-DD` 저장소 생성, 허브 `gh-pages`, 공개 URL 검증이 모두 통과하는지 확인합니다. Pages 최초 반영은 시간이 걸릴 수 있습니다.
5. **설정한 뒤 예상되는 주소:** https://morningbriefing.github.io/morning-briefing/
6. 다음 날부터 07:00 KST에 작업을 요청하고, 07:30 KST에 별도로 발행 여부를 확인합니다.

같은 소스 커밋의 `live rehearsal`·`failure-drill rehearsal` 성공 기록이 없으면 발행하지 않습니다. main 코드나 설정을 수정하면 새 SHA가 되므로 두 시험을 다시 실행해야 합니다. `gh-pages` 발행 커밋은 main SHA를 바꾸지 않아 매일 다시 시험할 필요는 없습니다.

중지하려면 `PUBLISH_ENABLED=false`로 바꿉니다. 기존 페이지와 과거호는 유지됩니다. 워크플로 자체를 Disable할 수도 있습니다.

GitHub Actions의 예약 실행은 지연·누락될 수 있고, 작업 시작 후 수집·요약·배포 시간이 필요하므로 **정확히 07:00:00 공개를 보장하지는 않습니다**. 장기간 비활동 공개 저장소의 스케줄 중단, 토큰 만료, 공급자 이용약관 변경을 운영 중 점검하세요.

## 공식 참고자료

- [GitHub PAT 발급과 조직 승인](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)
- [조직 저장소 생성 API와 권한](https://docs.github.com/en/rest/repos/repos#create-an-organization-repository)
- [GitHub Pages API](https://docs.github.com/en/rest/pages/pages)
- [Actions Secrets 등록](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)
- [예약 이벤트 제약](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
- [ECOS Open API](https://ecos.bok.or.kr/api/)
- [한국수출입은행 공식 데이터 안내](https://www.data.go.kr/data/3068846/openapi.do)
- [KRX KOSPI API](https://openapi.krx.co.kr/contents/OPP/USES/service/OPPUSES001_S2.cmd?BO_ID=EREKZauXnMmxyIlqzeDN)
- [OpenAI API 시작](https://developers.openai.com/api/docs/quickstart)
