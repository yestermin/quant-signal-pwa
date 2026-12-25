# 시그널 & 공포탐욕 — 안드로이드 PWA 설치 패키지

## 구성 파일
- `index.html` — 다크 네이비·골드 시그널 대시보드 (PWA 적용)
- `manifest.json` — 앱 이름·아이콘·standalone 설정
- `sw.js` — 오프라인 앱 셸 캐싱 서비스워커
- `icon-192.png`, `icon-512.png` — 홈 화면 앱 아이콘
- `app.py`, `api/index.py`, `requirements.txt`, `vercel.json` — Vercel 무료 서버리스 백엔드 (실시간 Yahoo Finance · 네이버 자동완성 · Alternative.me · CNN 공포탐욕 연동)

## 3분 설치 방법 (무료)
1. 이 폴더 압축을 풀고 GitHub 새 저장소에 업로드합니다.
2. [Vercel](https://vercel.com) 로그인 → **Add New Project** → 방금 올린 저장소 선택 → **Deploy** 클릭 (별도 환경변수 불필요).
3. 생성된 `https://xxxx.vercel.app` 주소를 안드로이드 **크롬**으로 열고, 화면 아래 **앱 설치** 버튼(또는 크롬 메뉴 `⋮` → **홈 화면에 추가 / 앱 설치**)을 누르면 단독 앱으로 설치됩니다.

## 참고
- 로컬 테스트: `pip install -r requirements.txt` 후 `flask --app app run --port 5000` → 브라우저에서 `http://localhost:5000` 접속.
- 본 대시보드는 공개 시세 기반 기술적 지표·심리 참고용이며 투자 권유가 아닙니다.
