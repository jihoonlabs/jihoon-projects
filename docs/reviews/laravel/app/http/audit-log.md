---
## app/Http/Controllers/Attendance/AttendanceController.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: needs-policy-check
- Summary:
  `Asia/Tokyo` 기준 출퇴근 API(today, index, clockIn, clockOut).
  동시성 방어(`lockForUpdate`, `UniqueConstraintViolationException`, 조건부 `UPDATE`)는
  기본기 이상으로 잘 들어가 있음.

- Findings (꼼꼼 체크 포인트):
  1. [Policy / Logic] `today()` vs `clockIn()` 미퇴근 판정 불일치
     - `today()`는 날짜와 무관하게 미퇴근(`clock_out_at IS NULL`) 기록을 `working`으로 잡음.
     - `clockIn()`은 미퇴근 존재 시 `already_clocked_in`으로 409 반환.
     - 확인 필요: 야간·연장 근무 및 전날 미퇴근 방치 케이스를 막을지, 별도 코드(`open_attendance_exists`)로 분리할지.
  2. [Query / Index] `whereDate('work_date', $date)` 사용
     - `work_date`가 `DATE` 타입이면 `where('work_date', $date)`가 더 명확하고 DB별 캐스팅 차이를 피할 수 있음.
     - `DATETIME`이라면 함수 래핑으로 인덱스를 못 탈 수 있으니 스키마 확인 필요.
  3. [Time / Consistency] 시각 기준 및 자정 경계
     - `clockIn()`은 `UTC`로 `now`를 찍고 `Asia/Tokyo`로 변환한 `work_date`를 사용.
     - `today()`는 `CarbonImmutable::now(self::TIMEZONE)`로 날짜를 계산하므로 테스트 모킹/자정 직전후 일관성 점검 필요.
     - `clockOut()` 이후 `refresh()`된 레코드가 `AttendanceRecordResource`에서 기대한 포맷/타임존으로 직렬화되는지 확인.
  4. [API Contract] 응답 구조 및 상태코드 일관성
     - `clockIn()`은 201 Resource 응답, `clockOut()`은 기본 200 Resource 응답, `today()`는 `{ data: { ..., record } }`, `conflict()`는 `{ message, code }`.
     - 프론트엔드 에러/데이터 파싱 계약과 어긋나지 않는지 확인.
  5. [Maintainability] `TIMEZONE` 상수 및 트랜잭션 위치
     - 당장 문제는 없으나 멀티 타임존/설정화 여지가 있다면 config로 분리 검토.
     - 추후 테스트/재사용성을 높일 때 `AttendanceService` 또는 Action으로 이동 고려.
  6. [Pagination] `index()`의 `paginate(30)`
     - `per_page` 파라미터가 없어 폭탄 위험은 낮으나 정렬(`work_date DESC, id DESC`)과 페이지 정책 문서화 권장.

- Action Items:
  - [ ] 전날 미퇴근 시 `clockIn` 차단 정책 확정
  - [ ] `attendance_records` 유니크 제약 및 `work_date` 컬럼 타입/인덱스 확인
  - [ ] Feature 테스트 추가(중복 출근 409, 미퇴근 퇴근 409, 자정 경계)

  ---
## app/Http/Controllers/Auth/EmailVerificationController.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: minor-notes (verify route middleware & FrontendUrl)
- Summary:
  서명된 URL 기반 이메일 인증 완료 컨트롤러(`__invoke`).
  `hash_equals` 검증과 `Verified` 이벤트 중복 방지 분기(`! $user->hasVerifiedEmail()`)가 깔끔함.

- Findings (꼼꼼 체크 포인트):
  1. [Security / Route] `signed` 미들웨어 적용 여부 확인
     - 컨트롤러 단독 코드만 보면 서명/만료 검증이 라우트 미들웨어에 위임되어 있으므로 라우트 정의 대조 필요.
  2. [Redirect / URL] `FrontendUrl::forClient()` 트레일링 슬래시 확인
     - `.../login?verified=1` 결합 시 이중 슬래시(`//login`)가 생기지 않는지 `FrontendUrl` 구현 확인.
  3. [Concurrency / Event] `Verified` 이벤트 중복 발행 가능성
     - 동시 클릭 시 `hasVerifiedEmail()` 체크가 원자적이지 않으므로, 리스너에 부작용이 있다면 멱등성 확인.
  4. [Input] `string $id` 조회
     - 잘못된 ID 형식 방어 및 404/403 응답 일관성 확인.
  5. [Style] DocBlock 앞부분 `-` 기호 정리.

- Action Items:
  - [ ] routes/api.php 또는 web.php에서 `signed` 미들웨어 확인
  - [ ] `App\Support\FrontendUrl` 슬래시 정규화 여부 확인
  - [ ] `Verified` 이벤트 리스너 부작용/멱등성 점검

  ---
## app/Http/Controllers/Auth/EmailVerificationNotificationController.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: minor-notes (check throttle & email normalization)
- Summary:
  미인증 사용자 인증 메일 재전송 엔드포인트(`__invoke`).
  계정 존재 여부·인증 여부를 응답에 드러내지 않고 고정 메시지를 반환하는 열거 방지 설계가 양호함.

- Findings (꼼꼼 체크 포인트):
  1. [Security / Route] `throttle` 미들웨어 적용 여부 확인
     - 재전송 남용 방지를 위해 라우트 레벨 레이트 리밋 설정 대조 필요.
  2. [Input / Query] `email` 정규화(소문자·trim) 여부 확인
     - `User::where('email', ...)` 조회 시 대소문자/공백 불일치로 재전송이 누락될 여지 점검.
  3. [Reliability] `sendEmailVerificationNotification()` 큐/예외 동작 확인
     - 메일 발송 실패 시 사용자 응답 및 로그/큐 재시도 정책 확인.
  4. [Consistency] `email` 검증 규칙 통일 여부
     - 다른 Auth 엔드포인트와 동일한 validation 기준을 쓰는지 확인.
  5. [Style] DocBlock 앞부분 `-` 기호 정리.

- Action Items:
  - [ ] routes/api.php 또는 web.php에서 인증 메일 재전송 `throttle` 확인
  - [ ] `email` 정규화 규칙(FormRequest/전처리) 일치 여부 확인
  - [ ] 메일 발송 큐·실패 로그 동작 점검

  ---
## app/Http/Controllers/Auth/PasswordResetLinkController.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: minor-notes (check email normalization, status constant & policy)
- Summary:
  비밀번호 재설정 링크 발송 컨트롤러(`__invoke`).
  계정 존재/활성/인증 여부를 응답에 노출하지 않는 열거 방지 처리와
  `email_verified_at`·`status` 필터링이 깔끔함.

- Findings (꼼꼼 체크 포인트):
  1. [Input / Query] `email` 정규화(소문자·trim) 여부 확인
     - `EmailVerificationNotificationController`와 마찬가지로 대소문자/공백 불일치 여지 점검.
  2. [Domain / Policy] `whereNotNull('password')` 및 `status = 'active'` 조건 확인
     - 소셜 가입 계정 차단 의도인지, 상태 값을 Enum/상수로 뺄지 확인.
  3. [Security / Config] `throttle` 미들웨어 및 `passwords` 브로커 설정 점검
     - `config/auth.php`의 만료·재발송 제한 및 멀티 브로커 필요 여부 확인.
  4. [Reliability] 토큰 생성·메일 발송 예외/큐 동작 확인.

- Action Items:
  - [ ] `email` 정규화(FormRequest/전처리) 일치 여부 확인
  - [ ] `status` 상수화 및 `password` null 계정 정책 대조
  - [ ] 라우트 `throttle` 및 `config/auth.php` 브로커 설정 확인

  ---
## app/Http/Controllers/Auth/ResetPasswordController.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: minor-notes (check session driver, tx & email normalization)
- Summary:
  비밀번호 재설정 실행 컨트롤러(`__invoke`).
  실패 응답 422 통일, `remember_token` 갱신, 기존 `sessions` 레코드 정리,
  `PasswordReset` 이벤트 발행까지 챙긴 구성.

- Findings (꼼꼼 체크 포인트):
  1. [Input / Query] `email` 정규화(소문자·trim) 여부 확인
     - `PasswordResetLinkController`와 동일한 대소문자/공백 불일치 여지 점검.
  2. [Session / Reliability] `sessions` 테이블 삭제 및 트랜잭션 경계 확인
     - `SESSION_DRIVER=database` 전제 확인 및 `save()` / `sessions` 삭제 / `event()` 원자성 검토.
  3. [Domain / Reuse] `status = 'active'` 및 활성 계정 조회 조건 중복
     - `PasswordResetLinkController`와 동일 조건이므로 추후 공통화 검토.
  4. [API Contract] `422` 에러 응답의 프론트 처리 방식 확인.

- Action Items:
  - [ ] `email` 정규화(FormRequest/전처리) 일치 여부 확인
  - [ ] `config/session.php` 드라이버 및 재설정 콜백 트랜잭션 필요성 확인
  - [ ] `status` 상수화 및 비밀번호 재설정 Feature 테스트 추가

  ---
## app/Http/Controllers/Projects/ProjectController.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: minor-notes (check retry matching, search escaping & policy extraction)
- Summary:
  프로젝트 CRUD·아카이브·복원·감사 로그(`project_audit_events`) 컨트롤러.
  `lockForUpdate`, `409` 상태 방어, `project_key`/`color` 충돌 재시도 등 동시성·도메인 가드가 탄탄함.

- Findings (꼼꼼 체크 포인트):
  1. [Concurrency / Error] `store()` 재시도 조건의 예외 메시지 의존
     - `getMessage()` 문자열(`project_key`, `color`) 매칭은 DB 드라이버/제약명 변경 시 깨질 수 있음.
  2. [Query / Security] `index()` 검색어 `LIKE` 이스케이프 및 페이지네이션 검토
     - `%`, `_` 입력 시 의도치 않은 와일드카드 동작 가능; 데이터 증가 시 `paginate()` 전환 고려.
  3. [Auth / Structure] `role === 'admin'` 반복 및 권한 메서드 위치
     - `authorizeRead`/`Manage`/`Admin` 및 `index()` 필터를 Policy/상수로 모을 여지 있음.
  4. [Audit / DB] `recordAudit()`의 JSON 직렬화 및 스키마 호환성 확인
     - `snapshot` 컬럼 타입 및 트랜잭션 커밋 시점(`refresh()`) 정합성 점검.

- Action Items:
  - [ ] 대상 DB 드라이버 기준 `UniqueConstraintViolationException` 재시도 판별 검증
  - [ ] `search` 입력 이스케이프 및 목록 페이징 필요성 확인
  - [ ] `admin` 역할 상수화 및 Policy 이관 여부 검토

  ---
## app/Http/Controllers/Projects/ProjectMemberController.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: minor-notes (check attach conflict, duplicate query & policy reuse)
- Summary:
  프로젝트 멤버 CRUD 및 리더 위임 컨트롤러.
  `lockActiveProject()`로 잠금·아카이브 가드를 통일하고, `transferLeader()`로
  리더십 변경을 직렬화한 도메인 방어가 탄탄함.

- Findings (꼼꼼 체크 포인트):
  1. [Concurrency / Error] `store()`의 `attach()` 유니크 충돌 처리 누락
     - 동시 추가 시 `UniqueConstraintViolationException`을 `409`로 변환하는 가드 검토.
  2. [Query] `update()` 내 동일 멤버 `exists()` + `firstOrFail()` 중복 조회
     - 단일 조회로 줄여 쿼리 수 축소 가능.
  3. [API Contract] `update()`의 `422`/`409` 분리 및 `transferLeader()` 무변경 응답 확인
     - 프론트엔드 에러/성공 계약과 일치하는지 점검.
  4. [Auth / Reuse] `authorizeRead()`·`authorizeManage()` 및 `'admin'` 중복
     - `ProjectController`와 동일 규칙이므로 Policy/공통 헬퍼로 통합 검토.
  5. [Domain / Validation] `exists:users,email` 기준 비활성·정지 계정 초대 정책 확인.

- Action Items:
  - [ ] 동시 `store()` 시 피벗 유니크 위반 처리 여부 확인
  - [ ] `update()` 멤버 조회 중복 제거 및 `422`/`409` 계약 확인
  - [ ] `ProjectController`와 권한 체크 통합 여부 검토

  ---
## app/Http/Controllers/Tickets/TicketController.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: minor-notes (check move version bump, board_version & duplicate auth)
- Summary:
  칸반 티켓 CRUD·상태 변경·이동(`board_version` + `version` 낙관적 잠금) 및
  `Project` 행 잠금 기반 권한 재검증 컨트롤러.

- Findings (꼼꼼 체크 포인트):
  1. [Concurrency / Version] `move()`에서 이동 티켓 `version` 이중 증가 가능성
     - `updateVersioned()` 이후 `writePositions()`에서도 `version + 1`이 실행될 수 있어
       프론트의 `expected_version` 갱신 계약과 대조 필요.
  2. [Cache / Contract] `board_version` 증가 조건 및 `index()` `orderBy('status')`
     - `updateStatus()`는 상태 변경 시에만 `board_version` 증가; `status` 정렬은 알파벳순.
  3. [DB / Integrity] `store()` 채번(`next_ticket_number`) 유니크 제약 확인
     - `lockForUpdate` 외에 DB 레벨 유니크 제약 및 충돌 예외 처리 여부 확인.
  4. [Auth / Reuse] `authorizeProjectRead`/`Write` 및 `'admin'` 반복
     - Projects 컨트롤러군과 동일하게 Policy/공통 헬퍼 통합 검토.
  5. [Style] `writePositions()` DocBlock 앞부분 `-` 기호 정리.

- Action Items:
  - [ ] `move()` 응답 `version`과 다음 `updateStatus`의 `expected_version` 흐름 테스트
  - [ ] `tickets` 테이블 `(project_id, issue_key)` 유니크 제약 확인
  - [ ] `role === 'admin'` 및 멤버십 권한 헬퍼 공통화 검토

  ---
## app/Http/Controllers/AuthController.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: minor-notes (check email normalization, URL slash & social user null guard)
- Summary:
  SPA 세션 로그인/가입/로그아웃 및 소셜 로그인(Google/LINE) 컨트롤러.
  미인증 로그인 시 세션 무효화, 이메일 기준 자동 계정 병합 금지,
  `pull()` 기반 일회성 리다이렉트 키 처리 등 보안 가드가 양호함.

- Findings (꼼꼼 체크 포인트):
  1. [Input / Consistency] `login()`·`register()`의 `email` 정규화(소문자·trim) 누락
     - Auth 컨트롤러군 전반에서 동일하게 점검할 항목.
  2. [Social / Safety] `socialCallback()`의 `user` null 방어 및 URL 슬래시 결합
     - 고아 `SocialAccount` 방어(`optional`/`whereHas`), `with('user')` 로드,
       `$frontendUrl` 트레일링 슬래시 정규화 확인.
  3. [Concurrency / Model] `register()` 동시 가입 예외 및 `password` 해싱 캐스트 확인
     - `unique:users` 외에 DB 제약 위반 처리 및 `User` 모델 해싱 설정 대조.
  4. [API Contract] `formatUser()`의 `UserResource` 이관 검토 및 `login()`/`socialCallback()` 비활성 계정 응답 차이 확인.
  5. [Style] DocBlock 앞부분 `-` 기호 정리.

- Action Items:
  - [ ] `email` 정규화 규칙을 Auth 전 구간에 통일
  - [ ] `FrontendUrl` 슬래시 정규화 및 `socialCallback` `user` null 케이스 확인
  - [ ] `User` 모델 `password` 해싱 및 `formatUser()` → `UserResource` 전환 검토