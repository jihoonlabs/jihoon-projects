---
## app/Http/Middleware/EnsureUserIsActive.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: minor-notes (check middleware ordering & 403 response contract)
- Summary:
  활성 상태(`active`)가 아닌 사용자의 세션 무효화 및 `403` 차단 미들웨어.
  `hasSession()` 분기와 `regenerateToken()` 처리가 깔끔함.

- Findings (꼼꼼 체크 포인트):
  1. [Middleware / Order] `auth` 미들웨어와의 실행 순서 확인
     - `$request->user()`가 `null`일 때도 `403` 경로를 타므로 라우트 그룹 배치 확인 필요.
  2. [API Contract] `abort(403)` 응답 형식 통일 여부
     - JSON API 엔드포인트에서 `code`/`message` 구조를 기대하는지 확인.
  3. [Maintainability] `'active'` 상태 값 상수/Enum화
     - Auth 컨트롤러군과 동일한 문자열 의존 정리 대상.

- Action Items:
  - [ ] 라우트/미들웨어 스택에서 `auth` 이후 배치 여부 확인
  - [ ] API 403 응답 포맷 계약 점검
  - [ ] 유저 상태 상수/Enum 통일 시 함께 반영

  ---
## app/Http/Middleware/RestrictPublicDemo.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: minor-notes (check route prefix, trailing slash & demo config)
- Summary:
  공개 데모 모드(`demo.enabled`)에서 가입·비밀번호 재설정·메일 인증·소셜 인증
  경로를 `403 JSON`으로 차단하는 미들웨어.

- Findings (꼼꼼 체크 포인트):
  1. [Routing / Prefix] `api/auth/...` 패턴 및 하위 경로 매칭 확인
     - 프리픽스/버전 변경이나 슬래시 유무에 따른 누락 여부 대조 필요.
  2. [API Contract] `403` 응답의 `code` 필드 유무 및 `EnsureUserIsActive`와 차이 점검.
  3. [Config / Safety] `config('demo.enabled')` 기본값(`false`) 및 `config:cache` 동작 확인.
  4. [HTTP Method] `GET` 소셜 진입 경로 등 메서드별 프론트 처리 확인.

- Action Items:
  - [ ] 실제 라우트 목록(`php artisan route:list`)과 차단 패턴 대조
  - [ ] `config/demo.php` 기본값 및 환경별 설정 검증
  - [ ] 데모 모드 활성화/비활성화 Feature 테스트 추가
  