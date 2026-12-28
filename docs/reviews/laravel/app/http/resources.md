
---
## app/Http/Resources/Attendance/AttendanceRecordResource.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: minor-notes (check work_date cast & truncation policy)
- Summary:
  출퇴근 기록 JSON 리소스. `work_date` 문자열화, `clock_in_at`/`clock_out_at`
  UTC ISO-8601 변환, `duration_minutes` 절삭 계산을 담당.

- Findings (꼼꼼 체크 포인트):
  1. [Model / Cast] `work_date` 날짜 캐스트 전제 확인
     - `date` 캐스트가 아니거나 타임존이 어긋나면 `toDateString()` 날짜 시프트 가능.
  2. [Domain / Rounding] `duration_minutes` 절삭(`intdiv`) 정책 확인
     - 근태/정산 기준이 버림인지, 역전 시각(`clock_out_at < clock_in_at`)을 0으로 숨길지 검토.
  3. [Null Safety] `clock_in_at` null 방어 여부
     - 비정상/부분 로드 레코드에서 `toImmutable()` 예외 가능성 확인.

- Action Items:
  - [ ] `AttendanceRecord` 모델의 `work_date`·`clock_in_at`·`clock_out_at` 캐스트 확인
  - [ ] `duration_minutes` 절삭 및 역전 시각 처리 기준 문서화

  ---
## app/Http/Resources/Projects/ProjectMemberResource.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: minor-notes (check pivot null safety & id string contract)
- Summary:
  프로젝트 멤버 응답 JSON 리소스. `User` 기본 필드와 `pivot`의
  `role`, `permission`을 조합하며 `id`를 문자열로 변환.

- Findings (꼼꼼 체크 포인트):
  1. [Null Safety] `$this->pivot` 존재 전제
     - 피벗이 없는 `User` 인스턴스가 전달될 경우 예외 가능성 확인.
  2. [API Contract] `id` 문자열 캐스팅(`(string)`) 통일 여부
     - 다른 리소스들과 ID 타입 규격이 맞는지 프론트엔드 계약 대조.
  3. [Style] DocBlock 앞부분 `-` 기호 정리.

- Action Items:
  - [ ] `ProjectMemberResource` 호출부가 항상 피벗을 포함하는지 확인
  - [ ] 리소스 간 `id` 타입(string vs int) 계약 일치 여부 점검

  ---
## app/Http/Resources/Projects/ProjectResource.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: minor-notes (check archived_at cast & MissingValue contract)
- Summary:
  프로젝트 응답 JSON 리소스. `id`/`created_by` 문자열화, `board_version` 정수 고정,
  `whenLoaded('members')` 기반 `ProjectMemberResource` 컬렉션 조합.

- Findings (꼼꼼 체크 포인트):
  1. [API Contract] `MissingValue` 키 생략 및 ID 문자열화 일관성
     - `ProjectMemberResource`와는 일치; 다른 리소스군과 ID 타입 규격 대조 필요.
  2. [Model / Cast] `archived_at` `datetime` 캐스트 및 타임존 표기 확인
     - `toIso8601String()` 출력이 프론트 기대 포맷과 맞는지 점검.
  3. [Style] DocBlock 앞부분 `-` 기호 정리.

- Action Items:
  - [ ] `Project` 모델의 `archived_at` 캐스트 확인
  - [ ] `members` 미로드 시 키 생략 응답을 프론트/테스트와 대조

  ---
## app/Http/Resources/Tickets/TicketCommentResource.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: minor-notes (check MissingValue contract & UserSummaryResource)
- Summary:
  티켓 댓글 JSON 리소스. `id` 문자열화, `whenLoaded('user')` 기반
  `author`(`UserSummaryResource`) 조합, 타임스탬프 ISO-8601 직렬화.

- Findings (꼼꼼 체크 포인트):
  1. [API Contract] `user` 미로드 시 `author` 키 생략 동작 확인
     - `ProjectResource`와 동일 패턴; 프론트 파싱 계약 대조 필요.
  2. [Consistency] `toISOString()` vs `toIso8601String()` 표기 통일
     - 다른 리소스들과 직렬화 메서드·포맷 일관성 점검.
  3. [Relation / Safety] `UserSummaryResource`의 탈퇴/누락 사용자 대응 확인.

- Action Items:
  - [ ] `UserSummaryResource`와 함께 댓글 응답 스펙 확인
  - [ ] 리소스 간 날짜 직렬화 메서드 통일 여부 검토

  ---
## app/Http/Resources/Tickets/TicketResource.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: minor-notes (check UserSummaryResource null safety & move version contract)
- Summary:
  티켓 응답 JSON 리소스. `id`/`project_id` 문자열화, `position`/`version` 정수 고정,
  `whenLoaded('assignee')` 기반 `UserSummaryResource` 조합.

- Findings (꼼꼼 체크 포인트):
  1. [Relation / Null Safety] `assignee` 미할당(`null`) 및 미로드(`MissingValue`) 처리 확인
     - `UserSummaryResource(null)` 안전성 및 키 생략 동작을 프론트 계약과 대조.
  2. [Concurrency / Contract] `version` 정수 직렬화 및 `TicketController::move()` 증가 폭 점검.
  3. [Style] DocBlock 앞부분 `-` 기호 정리.

- Action Items:
  - [ ] `UserSummaryResource`의 null/미로드 응답 테스트 확인
  - [ ] `TicketController::move()` 이후 반환 `version`과 `expected_version` 흐름 대조

---
## app/Http/Resources/Users/UserSummaryResource.php
- Date: 2026-12-28
- Branch: chore/codebase-audit-2027
- Status: minor-notes (check id type consistency & null/avatar handling)
- Summary:
  티켓/댓글용 사용자 요약 리소스. `id`, `name`, `avatar_url`만 노출해
  이메일·역할 등 민감/불필요 필드를 배제한 구성.

- Findings (꼼꼼 체크 포인트):
  1. [API Contract] `id` 타입 불일치
     - `TicketResource`·`TicketCommentResource`·`ProjectResource` 계열은 `(string)` 캐스팅을 쓰므로
       프론트엔드 `assignee.id`/`author.id` 기대 타입과 대조 필요.
  2. [Null Safety] `assignee`/`author` 미할당·관계 누락 시 응답 계약 확인
     - `whenLoaded()`로 키가 생략되는지, `null`로 내려가는지 확인.
  3. [Data / Style] 빈 문자열 `avatar_url` 정규화 여부 및 DocBlock 앞 `-` 기호 정리.

- Action Items:
  - [ ] `id` 문자열화 여부(`(string) $this->id`)를 프론트/테스트 계약과 확인
  - [ ] `assignee` null 케이스 Feature 테스트로 `TicketResource`·`TicketCommentResource` 검증

