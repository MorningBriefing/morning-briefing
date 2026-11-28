# 수정본 적용 안내

원격 기준: MorningBriefing/morning-briefing, main b73a1b393ba690885705bce7b8f146b2775802f5

연결 앱의 실제 저장 요청은 403 Resource not accessible by integration으로 거부되었습니다. 현재 원격에는 반영되지 않았으며 API 인증 성공이나 실제 수집 결과도 확인하지 못했습니다.

1. ChatGPT 설정 → 앱 → GitHub → 저장소 선택/Configure Repositories on GitHub를 엽니다.
2. MorningBriefing 조직에 연결 앱을 설치·승인하고 morning-briefing 저장소 접근을 허용합니다.
3. 앱의 Contents 및 Workflows 쓰기 요청이 표시되면 확인합니다. 키 값은 채팅에 보내지 않습니다.

수정본은 41개 오프라인 시험을 통과했습니다. 기존 원격 코드와의 패치 적용 검사도 통과했습니다.

## 본인이 직접 적용하는 경우

GitHub CLI 로그인 후 저장소를 clone합니다. 압축파일의 MorningBriefing_two_sources.patch를 clone 폴더의 상위에 놓고 아래를 순서대로 실행합니다.

```bash
gh repo clone MorningBriefing/morning-briefing
cd morning-briefing
git apply ../MorningBriefing_two_sources.patch
git add .
git commit -m "Restore workflows and collect ECOS and EXIM independently"
git push origin main
```

이미 clone한 저장소가 있다면 main 최신본에서 패치 적용부터 진행합니다. 원격 코드가 바뀌어 패치가 맞지 않으면 강제로 적용하지 말고 최신 코드를 확인합니다.

업로드 후 Collect ECOS and EXIM 실행이 시작됩니다. Actions 화면에서 두 공급자의 실제 자료 수신 여부를 확인합니다. 별도 PAT·KRX·요약 키 없이 두 API만 수집합니다. 결과는 data/official/latest/analysis.md와 실행별 아티팩트에 저장됩니다.

압축파일의 files/에는 변경 파일 원본도 들어 있습니다. 브라우저 업로드 시 .github/workflows를 누락하지 않도록 하세요.
