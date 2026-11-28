# 검증 기록

기준일: 2026-11-28

## 실행하여 확인한 것

| 항목 | 결과 |
|---|---|
| Python 표준 unittest | 36개 통과 |
| 오프라인 화면 생성 | 성공, 실제 수치·기사 없는 demo 모드 |
| 실패 주입 시험 | 출처 없는 수치를 거부하는 것 확인, 원격 쓰기 0회 |
| 워크플로 YAML | 4개 모두 구조 파싱 확인 |
| Python 코드 구문 | 전체 모듈 AST 파싱 통과 |
| 탭 JavaScript 구문 | `node --check web/tabs.js` 통과 |
| HTML | 파싱, 25개 기사 슬롯, 접근성 탭 속성, HTML escape 확인 |

주요 자동 시험은 한국 날짜 경계, 미래 기사 배제, 미확인 값 처리, 환율 직전 고시일 비교, 정확한 지수명·기준일 일치, CPI 전년동월비 계산, 국내 언론사 중복 배제, 국가별 언어 메타데이터, 다국어 정책 필터, 새 숫자·근거 없는 요약 배제, 모델의 별도 검증 거부, 미리보기 발행 차단, 같은 날짜 저장소 재사용, Git 충돌 재시도, 과거호 보존, 모든 자료 결측 시 기존 호 보존, 저장소 쓰기 실패 시 허브 미변경, 기존 다른 Pages 설정 보호, 공개 자료·아카이브·별도 저장소의 내용 해시 대조를 포함합니다.

## 아직 실행할 수 없었던 것

- 본인 ECOS·수출입은행·KRX 키를 이용한 실제 수집.
- OpenAI 프로젝트 키를 이용한 실제 번역·요약과 언어·정확성의 수동 평가.
- 모든 RSS의 현재 가용성과 날짜별 기사 수 확보.
- MorningBriefing 조직에 대한 실제 생성·커밋·Pages 배포.
- GitHub Actions에서 실행되는 실제 실패 알림 Issue 경로.
- 브라우저를 통한 데스크톱·모바일 표시 및 키보드 상호작용 시험. 이 세션에서는 사용 가능한 브라우저 검증 경로가 없었습니다.

이 항목들은 실제 사용자의 키·조직 설정이 필요한 단계입니다. `Manual rehearsal / live`와 `Verify daily publication / simulate_failure=true`로 확인하도록 절차를 제공했습니다. 단위시험의 합성 API 응답을 실제 공급자 연결 검증이라고 표현하지 않습니다.

## 검토한 공식 자료

- [GitHub 조직 저장소 생성 API](https://docs.github.com/en/rest/repos/repos#create-an-organization-repository)
- [GitHub PAT 발급](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)
- [GitHub Pages API](https://docs.github.com/en/rest/pages/pages)
- [GitHub Actions Secret 등록](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)
- [GitHub 예약 실행 제약](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
- [한국은행 ECOS](https://ecos.bok.or.kr/api/)
- [수출입은행 API 도메인 변경 안내](https://www.data.go.kr/data/3068846/openapi.do)
- [KRX KOSPI API](https://openapi.krx.co.kr/contents/OPP/USES/service/OPPUSES001_S2.cmd?BO_ID=EREKZauXnMmxyIlqzeDN)
- [한국경제 RSS 안내](https://www.hankyung.com/feed)
- [매일경제 RSS 안내](https://www.mk.co.kr/rss/)
- [뉴시스 RSS 안내](https://www.newsis.com/RSS/)
- [이투데이 RSS 안내](https://www.etoday.co.kr/rss/)
- [헤럴드경제 RSS 안내](https://biz.heraldcorp.com/rss)
- [OpenAI Chat API](https://developers.openai.com/api/reference/resources/chat)
- [기본 요약 모델](https://developers.openai.com/api/docs/models/gpt-4.1-mini)
