# Morning Mission

아침마다 오늘의 중요한 일정을 요약해 주는 `웹 + 안드로이드 푸시` 기반 MVP 프로젝트다.

현재 구현 범위는 아래와 같다.

- Google Calendar OAuth 연결 시작점
- 오늘 일정 조회 및 중요도 점수 계산
- 오늘의 브리핑 생성
- jQuery 기반 대시보드
- 안드로이드 FCM 토큰 등록 API
- FCM 기반 푸시 전송 구조

## 기술 선택

- 백엔드: `FastAPI`
- 프론트엔드: `jQuery + Jinja 템플릿`
- 저장소: `SQLite`
- 외부 연동: `Google Calendar API`, `Firebase Cloud Messaging`

## 구조

```text
app/
  config.py
  database.py
  repository.py
  main.py
  routers/
  services/
  templates/
  static/
docs/
env.example
tests/
```

## 빠른 실행

1. 의존성 설치

```bash
pip install -e .
```

2. `env.local` 파일 생성 후 환경 변수 설정

```env
APP_NAME=Morning Mission
APP_BASE_URL=http://localhost:8000
APP_DATABASE_PATH=data/morning_mission.db
APP_DEFAULT_TIMEZONE=Asia/Seoul
GOOGLE_CLIENT_ID=your-google-client-id
GOOGLE_CLIENT_SECRET=your-google-client-secret
GOOGLE_REDIRECT_URI=http://localhost:8000/auth/google/callback
FIREBASE_SERVICE_ACCOUNT_PATH=path/to/firebase-service-account.json
```

3. 서버 실행

```bash
uvicorn app.main:app --reload
```

4. 브라우저 접속

```text
http://localhost:8000
```

5. 테스트 실행

```bash
pytest
```

## 주요 흐름

1. 사용자가 웹에서 Google Calendar를 연결한다.
2. 서버가 오늘 일정을 읽고 중요도 규칙으로 점수를 계산한다.
3. 브리핑을 저장하고, 등록된 안드로이드 디바이스가 있으면 FCM 푸시를 보낸다.
4. 사용자는 웹 대시보드에서 브리핑과 규칙을 확인한다.

## 내부 잡 엔드포인트

- `POST /api/internal/jobs/run-morning-briefs`
- `POST /api/internal/jobs/run-morning-briefs?force=true`

외부 스케줄러나 크론에서 위 엔드포인트를 호출하면 아침 브리핑 자동화를 붙일 수 있다.

## 현재 제한 사항

- 서비스 자체 사용자 인증은 아직 단일 관리자형 MVP 기준이다.
- 안드로이드 앱은 아직 포함되지 않았고, 현재는 FCM 디바이스 토큰 등록 API만 제공한다.
- Google Calendar 웹훅 동기화 대신 수동 새로고침/배치 기반 구조를 먼저 잡았다.

## 다음 단계 후보

- 안드로이드 앱 추가 후 FCM 토큰 자동 등록
- Google Calendar 증분 동기화와 webhook 도입
- 사용자 계정 분리 및 다중 사용자 지원
- 중요도 규칙 고도화와 AI 브리핑 추가
