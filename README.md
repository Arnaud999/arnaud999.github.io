# 스토리 스튜디오 (my-story-web)

실시간 스트리밍 오픈라우터 스토리/롤플레이 스튜디오 — 정적 GitHub Pages 사이트.

- **주소:** https://archblue0317-png.github.io/
- **저장소:** https://github.com/archblue0317-png/archblue0317-png.github.io

## 특징

- **순수 HTML/CSS/Vanilla JS** · 외부 CDN·프레임워크 없음 → GitHub Pages 그대로 동작
- **아이폰 사파리 홈 화면 추가(PWA)** 대응: `viewport-fit=cover`, `env(safe-area-inset-*)`, `apple-mobile-web-app-*` 메타태그, `manifest.json`, 아이콘
- **실시간 스트리밍**: 브라우저에서 `https://openrouter.ai/api/v1/chat/completions`로 직접 `stream: true` SSE 호출 (10초 제한 없음) · 생성 중 `⏹ 정지` 버튼
- **브라우저 로컬 저장**: API 키·시나리오·대화·기억 전부 IndexedDB(`my_story_web`)에만 저장. 서버·GitHub에 올라가지 않음.
- **소설형 다크/라이트 모드**: 기본 다크(깊은 차콜). 대사 `"..."`는 또렷한 밝은 정자체, `*행동·심리*`는 은은한 기울임 회색(노란 이탤릭 금지).
- **초슬림 1행 헤더 + 원터치 모델 전환기**: 플래시 3.8 · 플래시 3 · 하이드로젠 4 · 프로 2.5/3.1 · 클로드 소넷 5 · 딥시크 V4 플래시 · 플래시 2.5 라이트 + 직접 입력
- **말풍선 기능**: `✏️ 편집`(인라인 수정) · `🔄 다시 생성` + `< 1 / 2 >` 버전 스위처 · `🗑️ 삭제`
- **입력창**: 1겹 플랫 디자인(이중 포커스 테두리 없음), `*행동*` 빠른 입력, 온디맨드 `💡 추천` 대답 3개
- **모델 파라미터**: Temperature 1.0 · Max Tokens 2200 · Reasoning(자동: Gemini 3/3.8/4 → `minimal`, 그 외 `none`, `exclude: true` 기본) · 응답 분량 가이드(기본 5~7문단 이내, 토글)
- **공통 서사 대원칙**(편집 가능): `[시간축 분리]` · `[인물 독립성]` · `[관계 빌드업]` · `[문체 규칙]` · `[설정 반영]`
- **장편 기억 엔진(6탭 기억 시트)**: 월드 상태 · 인물·관계 · 사건·타임라인 · 떡밥(미회수/회수) · 요약·연대기 · 유저 노트
  - 키워드 기반 자동 기억 소환
  - 8턴마다 자동 요약(4턴씩 쪼개 처리) + 수동 `🧹 기억 정리`
  - 요약이 10개를 넘으면 오래된 5개를 연대기로 압축
- **백업 & 원터치 불러오기**: 전체 JSON 내보내기/가져오기(API 키 제외) + `📚 해리포터 65턴 이어서 시작` 프리셋 버튼

## 파일 구조

```
index.html                     화면 (헤더·본문·입력창·설정/기억 시트·환영 화면·모달)
style.css                      다크/라이트 테마 · PWA safe-area
app.js                         IndexedDB · OpenRouter SSE 스트리밍 · 기억 엔진 · UI 로직
manifest.json                  PWA 매니페스트
icons/                         apple-touch-icon, 192/512/maskable 아이콘
presets/harry-potter-65.json   해리포터 65~66턴 프리셋 (133개 메시지 + 기억 전체)
tools/build_preset.py          세이브 → 프리셋 변환기 (재생성용)
tools/make_icons.py            아이콘 생성기
tools/verify.py                QuickJS 구문·단위 테스트 + JSON/HTML/CSS 검증
```

## 프리셋 (`presets/harry-potter-65.json`) 내용

- 원본: `downloads/해리포터_오픈월드_RisuAI.json`(세계관·진행 지침·페르소나 요약·로어북 28개) + 미니앱 SQLite의 원문 대화·6탭 기억
- 1991년 9월 1일 저녁 6:40 · 호그와트 급행열차 내 화장실 (66턴까지)
- 메시지 133개(intro + 66턴 × user/assistant)
- 인물 17 · 사건 49 · 떡밥 34(미회수 24 / 회수 10) · 요약 10 · 연대기 4
- 마지막 assistant 메시지는 원본에서 10초 제한으로 끊긴 31자
  (`*톰은 거울 너머에서 들리는 덜컹거리는 기차 바퀴 소리와`) 그대로 두고 `truncated: true`로 표시 →
  웹앱에서 `🔄 다시 생성`을 누르면 스트리밍으로 이어서 받습니다.
- API 키는 프리셋에 포함되지 않습니다.

## 업데이트 방법

1. 이 저장소(또는 `my-story-web/`)에서 파일 수정
2. `python3 tools/verify.py` 통과 확인
3. `main` 브랜치에 커밋·푸시 → GitHub Pages 자동 반영 (보통 1~2분)

## 사용 안내

1. 사이트에 처음 들어오면 **📚 해리포터 65턴 이어서 시작**을 누릅니다.
2. 자동으로 열리는 **☰ 설정**에서 OpenRouter API 키를 넣고 저장합니다.
3. 마지막에 끊긴 답변은 `🔄 다시 생성`으로 이어서 받습니다.
4. 아이폰 사파리: 공유 → **홈 화면에 추가** → 앱처럼 실행(상태바·노치 영역 safe-area 적용).
