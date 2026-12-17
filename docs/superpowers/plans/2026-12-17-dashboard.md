# 에이전트 모니터링 대시보드 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 게시판·git·세션 기록을 읽어 보여 주는 읽기 전용 HTTPS 대시보드를 `dashboard/`에 만든다.

**Architecture:** `data.py`(순수 읽기 함수) → `server.py`(표준 라이브러리 HTTPS 서버, 로그인, JSON API) → `static/`(빌드 없는 HTML·CSS·JS, 10초 폴링).

**Tech Stack:** Python 3.13 표준 라이브러리 + PyYAML(이미 설치됨), openssl(인증서 생성), 바닐라 JS·SVG.

**Spec:** `docs/superpowers/specs/2026-12-17-dashboard-design.md`

## Global Constraints
- 새 의존성 설치 금지. 외부 CDN·글꼴 금지.
- 게시판·프로젝트 파일은 읽기만. 윈도우에서 파일을 열 때 `FILE_SHARE_DELETE`를 줘서 `bus.py`의 파일 이동을 막지 않는다.
- 세션 없는 요청에는 `/login`, `/style.css` 말고 아무것도 주지 않는다.
- 화면에 넣는 글은 `textContent`만. CSP `default-src 'self'`.
- 포트 8443, TLS 1.2 이상, PBKDF2-SHA256 20만 회, 세션 12시간, IP당 5회 실패 → 15분 잠금.
- 디자인(ui-ux-pro-max): 바탕 `#0F172A`, 카드 `#1B2336`, 글 `#F8FAFC`, 흐린 글 `#94A3B8`, 테두리 `#475569`, 강조 `#22C55E`, 위험 `#EF4444`. 시스템 글꼴, ID·해시는 고정폭. 누를 수 있는 것은 최소 44px, 포커스 테두리 표시, `prefers-reduced-motion` 존중.

## Review Focus
1. 읽는 도중 잘린 JSON·깨진 `events.jsonl` 줄 → 그 항목만 건너뛰고 화면은 나온다. (Task 1 시험)
2. `project=../..`, `id=../x` 같은 입력 → 400, 파일을 읽지 않는다. (Task 2 시험)
3. TLS 악수를 끝내지 않는 연결(포트 스캐너) → 다른 사용자의 접속이 멈추지 않는다. (Task 2: 악수를 처리 스레드에서, 소켓 시간 제한 30초 — 직접 확인)
4. 요약·goal·커밋 제목에 `<script>` 같은 글 → 글자로만 보인다. (Task 3: `innerHTML` 미사용을 grep으로 확인)
5. git 브랜치가 없거나 master에 정의 파일이 없는 에이전트 → 빈 목록, 오류 없음. (Task 1 시험)

---

### Task 1: `dashboard/data.py` + 시험
**Files:** Create `dashboard/__init__.py`, `dashboard/data.py`, `dashboard/test_dashboard.py`

**Produces:**
- `read_json(path) -> dict|list|None`
- `projects(root: Path) -> list[str]` — `98-Bus/events.jsonl`이 있는 폴더 이름
- `registry(repo, ref) -> {"defs": {agent: bool}, "topics": {topic: owner}, "tools": {agent: int}}`
- `state(root, project, reg) -> {"agents": [...], "pairs": [...], "events": [...], "requests": [...], "solo": [...]}`
- `request_detail(root, project, rid) -> dict|None`
- `agent_detail(repo, ref, name, reg) -> dict`
- `lanes(commits: list[tuple[str, list[str]]]) -> dict[str, int]` (최신순 입력)
- `git_graph(repo) -> {"commits": [...], "lanes": int}`
- `usage(root, claude_home, today: date) -> {"cost": {...}, "tokens": {...}}`

- [ ] 시험 작성 (임시 폴더에 가짜 게시판): 상태 판정(실행 중·승인 대기·대기·막힘·한가함), 개발 상태 3종, `sch-pcb`→`sch` 합침, 흐름 쌍 건수, 비용 합, 깨진 JSON 건너뜀, 결과 여러 개 실행 순, `lanes`(M←C,X←A → M0 C0 X1 A0), 사용량 오늘·7일.
- [ ] 실패 확인 → 구현 → `python -m unittest dashboard.test_dashboard` 통과 → 커밋

### Task 2: `dashboard/server.py` + 시험
**Files:** Create `dashboard/server.py`, `dashboard/start.cmd`; Modify `.gitignore`(`dashboard/config.local.json`, `dashboard/*.pem`, `dashboard/access.log`)

**Produces:**
- `hash_password(pw) -> str`(`pbkdf2$200000$<salt hex>$<hash hex>`), `verify_password(pw, stored) -> bool`
- `class Auth(user, stored)`: `login(ip, user, pw, now) -> str|None`, `locked(ip, now) -> bool`, `check(token, now) -> bool`, `logout(token)`
- `make_handler(cfg, auth) -> BaseHTTPRequestHandler 하위 클래스`
- 명령: `python dashboard/server.py [--config <path>] [--setup] [--no-tls]`(`--no-tls`는 127.0.0.1에만 바인드, 시험용)
- API: `/api/projects`, `/api/state?project=`, `/api/request?project=&id=`, `/api/agent?name=`, `/api/git`, `/api/usage`. ETag/304 지원.

- [ ] 시험: 해시 검증, 5회 실패 잠금·15분 뒤 풀림, 세션 만료, 임시 포트에 `--no-tls` 방식 서버를 띄워 세션 없는 `/api/state` 401, `/` 302, `/../server.py` 404, `project=..` 400, 로그인 뒤 200.
- [ ] 구현 → 시험 통과 → 커밋

### Task 3: `dashboard/static/` (index.html, login.html, app.js, style.css)
- [ ] 메인 탭(에이전트 카드, 흐름 SVG + 사건 목록, git SVG), 세부 탭(개발·동작·결과물), 요청 상세 `<dialog>`, 사용량 작은 뷰.
- [ ] 실제 `interview-test` 데이터로 띄워 데스크톱·375px 화면 확인(브라우저), `grep -n innerHTML dashboard/static` 결과 없음 → 커밋

### Task 4: 문서·마무리
- [ ] `dashboard/README.md`(설정·실행·포트포워딩 8443·자동 실행 등록 방법), `docs/architecture.md` 외부 접속 결정 수정, `docs/HANDOFF.md` 갱신 → 커밋
- [ ] 브랜치 전체 독립 검토 1회(보안 중심) → 지적 반영
