# AI 스무고개 프론트엔드

- 팀 API와 같은 주소에서 제공하려면 이 디렉터리에서 `flutter build web`을 실행합니다.
- 팀 API가 별도 주소에 있으면 빌드 시 `--dart-define=GAME_API_ORIGIN=https://api.example.com`을 지정합니다. API 서버에서 프론트 주소와 `Authorization`, `Idempotency-Key` 헤더를 허용해야 합니다.
- 백엔드 없이 화면을 확인하려면 `flutter run -d chrome --dart-define=DEMO_GAME_API=true`를 실행합니다.
