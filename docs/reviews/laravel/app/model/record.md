---
## app/Models/AttendanceRecord.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: aligned-with-resource (check DB unique/timezone)
- Summary:
  출퇴근 기록 모델. `work_date`를 `date:Y-m-d`, 출·퇴근 시각을
  `immutable_datetime`으로 캐스트하여 `AttendanceRecordResource`와 정합.

- Findings (洗い出し 체크 포인트):
  1. [Cast / Timezone] `date:Y-m-d` 캐스트와 DB 컬럼·앱 타임존 일치 확인.
  2. [DB Integrity] `(user_id, work_date)` 유니크 제약 여부 마이그레이션 대조.
  3. [Mass Assignment] `user_id` fillable 사용 시 컨트롤러 덮어쓰기/가드 확인.

- Action Items:
  - [ ] 출퇴근 마이그레이션의 유니크 인덱스 및 컬럼 타입 확인
  - [ ] `AttendanceRecordResource` 테스트에서 `work_date`·`clock_out_at` 경계 케이스 확인

  ---
## app/Models/Project.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: aligned-with-resource (check key race condition & exception mapping)
- Summary:
  프로젝트 모델. `archived_at` `datetime` 캐스트로 `ProjectResource`와 정합.
  `creating` 훅에서 `project_audit_events` 기반 키 영구 예약 및 3글자 키 순차 탐색 적용.

- Findings (洗い出し 체크 포인트):
  1. [Concurrency / DB] 동시 프로젝트 생성 시 `project_key` 경합 및 유니크 제약 확인.
  2. [Error Handling] `creating` 훅의 `InvalidArgumentException` / `RuntimeException` 매핑 점검.
  3. [Relations / Pivot] `project_members` 피벗(`role`, `permission`)과 실제 권한 가드 정합 확인.

- Action Items:
  - [ ] `projects.project_key` 유니크 인덱스 및 동시 생성 테스트 확인
  - [ ] 키 예약/소진 예외가 API 응답으로 어떻게 변환되는지 점검

  ---
## app/Models/SocialAccount.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: clean-minimal (check unique index & link policy)
- Summary:
  소셜 로그인 계정 연결 모델. `#[Fillable]`로 `user_id`, `provider`,
  `provider_user_id`, `provider_email`만 허용하며 토큰 저장을 배제.

- Findings (洗い出し 체크 포인트):
  1. [DB Integrity] `(provider, provider_user_id)` 유니크 인덱스 존재 여부 확인.
  2. [Auth / Linking] `provider_email` 변경·미검증 시 계정 병합 정책 대조.
  3. [Style] DocBlock 주석 앞부분 `-` 기호 정리.

- Action Items:
  - [ ] `social_accounts` 마이그레이션의 유니크 제약 및 `onDelete` 정책 확인
  - [ ] 소셜 로그인 컨트롤러/테스트에서 중복 연동 케이스 점검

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
## app/Models/Ticket.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: aligned-with-resource (check fillable scope & position cast)
- Summary:
  티켓 모델. `version` 기본값 1 및 `integer` 캐스트로 낙관적 잠금 전제를
  고정하고 `project`·`assignee`·`comments` 관계를 정의.

- Findings (洗い出し 체크 포인트):
  1. [Mass Assignment] `$fillable`의 `project_id`·`issue_key`가 컨트롤러에서 안전하게 덮어쓰여지는지 확인.
  2. [Cast Consistency] `position` 정수 캐스트 추가 여부 및 `TicketResource`와 정합 확인.
  3. [DB Integrity] `(project_id, issue_key)` 유니크 제약 및 `comments` 삭제 정책 대조.

- Action Items:
  - [ ] `TicketController::store()`에서 `project_id`/`issue_key` 할당 경로 확인
  - [ ] `tickets` 마이그레이션의 유니크 인덱스 및 외래키 정책 점검

  ---
## app/Models/TicketComment.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: clean-guarded (check FK cascade & eager-load relation name)
- Summary:
  티켓 댓글 모델. `$fillable`을 `body`로 제한해 `ticket_id`/`user_id` 대량 할당을
  차단하고 `ticket`·`user` 관계를 정의.

- Findings (洗い出し 체크 포인트):
  1. [Relation / Eager Load] 모델 `user()` 관계명과 `TicketCommentResource`의 `whenLoaded` 계약 대조.
  2. [DB Integrity] `ticket_id` cascade 및 `user_id` 외래키 삭제 정책(`nullOnDelete` 등) 확인.
  3. [Validation] `body` 공백·길이 제한이 요청 검증 계층에서 처리되는지 점검.

- Action Items:
  - [ ] `ticket_comments` 마이그레이션의 외래키/인덱스 확인
  - [ ] 댓글 생성·조회 Feature 테스트에서 작성자/미로드 관계 케이스 확인

  ---
## app/Models/User.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: clean-guarded (check verified middleware & passwordless social login)
- Summary:
  사용자 인증 모델. `status`/`role`을 `$fillable`에서 제외해 기본값(`active`, `user`)을
  보호하고 `password => 'hashed'`, `MustVerifyEmail`, Sanctum 토큰 및 주요 관계를 정의.

- Findings (洗い出し 체크 포인트):
  1. [Auth / Verification] `MustVerifyEmail` 구현에 따른 라우트 `verified` 미들웨어 적용 여부 확인.
  2. [Token / Session] 비활성(`status`) 전환 시 Sanctum 토큰·세션 무효화 연동 점검.
  3. [Social Auth] 비밀번호 없는 소셜 가입 계정의 `hashed` 캐스트 및 로그인/변경 경로 확인.
  4. [Style] DocBlock 주석 앞부분 `-` 기호 정리.

- Action Items:
  - [ ] 인증 라우트의 `verified` 미들웨어 및 소셜 로그인 Feature 테스트 확인
  - [ ] `users` 마이그레이션의 `email` 유니크 인덱스 및 `status` 컬럼 제약 점검