# 에이전트 모니터링 웹 대시보드 — 설계

> 2026-12-17, 브랜치 `dashboard-core`. 사용자 요청과 인터뷰 답을 정리한 문서. "내 판단"이라고 적은 것은 사용자가 정한 것이 아니라 설계자가 고른 것이다.

## 1. 목적
사용자가 밖에서도(휴대폰 포함) 에이전트 하네스의 상태를 한 화면에서 본다.
- 에이전트별 **개발 진행 상황**(아직 만드는 중인 에이전트)과 **동작 진행 상황**(이미 만든 에이전트가 게시판에서 처리하는 요청).
- 에이전트별 결과물 **요약**은 메인 탭에, **세부**는 에이전트를 누르면.
- 게시판으로 오가는 **데이터 흐름**.
- **git 흐름**을 가로줄 그래프로.
- **Claude Code 사용량**을 작은 뷰로.

## 2. 목표 / 하지 않는 것
목표
- `https://jacker1418.iptime.org:8443`으로 접속, 로그인 뒤 열람. (사용자: DDNS 보유, 포트포워딩은 사용자가 직접 연다)
- 읽기 전용. 게시판·프로젝트·git의 기존 파일만 읽는다. 에이전트 쪽 코드는 바꾸지 않는다.
- 가독성 좋은 UI (구현 단계에서 `ui-ux-pro-max` 스킬로 색·글자·배치 결정. 사용자 지시).

하지 않는 것 (내 판단)
- 승인 카드에 답하기, 에이전트 실행·중지, 자유 입력 명령창. (아키텍처 v0.4의 "명령창 없음"을 유지)
- 산출물 파일 내려받기·미리보기. 경로와 종류만 보여 준다. (파일 제공은 공격 면이 커진다. 필요하면 나중에)
- 다중 사용자·권한 등급. 계정은 하나.
- 요금제 한도(5시간·주간 %) 표시. 로컬에서 읽을 공식 경로가 없다.
- 윈도우 시작 시 자동 실행 등록. 실행 파일(`start.cmd`)만 주고 등록 방법은 README에 적는다.

실패로 보는 것
- 로그인 없이 어떤 데이터든 읽힌다. 비밀번호가 평문으로 저장되거나 git에 들어간다.
- 대시보드가 게시판 파일을 쓰거나 잠가서 `bus.py run`을 방해한다.

## 3. 기존 결정 변경
아키텍처 v0.4 "포트 직접 개방 금지, VPN 경유"를 **"대시보드 포트 1개만 개방, HTTPS + 로그인"**으로 바꾼다(사용자 2026-12-17). `docs/architecture.md` 결정 표와 `docs/HANDOFF.md` 2장을 같이 고친다.

## 4. 접근 방식 (검토한 것)
| 안 | 내용 | 판단 |
|---|---|---|
| A. Python 표준 라이브러리 서버 + HTML 한 벌 (선택) | `http.server` + `ssl`, 프런트는 빌드 없는 HTML·CSS·JS, 10초마다 다시 읽기 | 설치할 것이 없다(Flask·FastAPI 미설치). 읽기 전용·사용자 1명에 충분 |
| B. FastAPI + React | 실시간 푸시, 컴포넌트 구조 | 의존성·빌드가 생긴다. 지금 요구에 과함 |
| C. 정적 HTML을 주기적으로 생성해 올림 | 서버 없음 | 로그인을 붙일 수 없다 |

사용자는 방식을 맡겼으므로 A는 내 판단이다. HTTPS는 사용자가 **자체 서명 인증서**를 골랐다(첫 접속 때 브라우저 경고 1회, 포트 1개만 포워딩).

## 5. 구성
```
dashboard/
  server.py        HTTPS 서버, 로그인, API 라우팅, 설정 명령
  data.py          게시판·에이전트·git·사용량 읽기 (순수 함수, 시험 대상)
  static/          index.html, app.js, style.css, login.html
  test_dashboard.py
  start.cmd        python dashboard/server.py
  README.md        설치·포트포워딩·자동 실행 안내
  config.local.json   (git 제외) 포트, 데이터 루트, 사용자 이름, 비밀번호 해시
  cert.pem, key.pem   (git 제외)
```
- 데이터 루트: `projects/`는 git에서 빠져 있고 주 체크아웃에만 있다. 설정 `root`(기본값: `git rev-parse --git-common-dir`의 부모 = 주 체크아웃)에서 `projects/`를 읽는다. 나머지는 7장 "읽는 곳 두 군데".
- 최초 설정: `python dashboard/server.py --setup` → 사용자 이름·비밀번호를 터미널에서 입력받아 해시 저장, 인증서가 없으면 `openssl`로 10년짜리 자체 서명 인증서 생성(이 PC에 `/ucrt64/bin/openssl` 있음, CN = `jacker1418.iptime.org`).
- 포트: 내부·외부 모두 **8443/TCP**. `0.0.0.0`에 바인드.

## 6. 보안
- 비밀번호: PBKDF2-SHA256(20만 회, 무작위 salt), `hmac.compare_digest`로 비교.
- 세션: `secrets.token_urlsafe(32)`를 서버 메모리에 보관, 쿠키 `HttpOnly; Secure; SameSite=Strict`, 12시간 뒤 만료. 서버를 다시 켜면 다시 로그인.
- 로그인 시도 제한: IP마다 5회 실패 → 15분 잠금. 전체 실패가 분당 20회를 넘으면 모든 로그인 1분 지연. 실패는 `dashboard/access.log`(git 제외)에 기록.
- 로그인 전에는 `login.html`과 그 CSS만 준다. 그 밖의 모든 경로·API는 세션이 없으면 302/401.
- 요청은 `GET`과 `POST /login`, `POST /logout`뿐. 로그인 POST는 `Origin` 머리글이 자기 주소인지 확인.
- 입력 검증: `project`는 `projects/` 폴더 목록에 있는 이름만, 요청 ID는 `^[RT]-[A-Za-z0-9.\-]+$`. 경로를 사용자 입력으로 조립하지 않는다. 정적 파일은 `static/` 안의 고정 목록만.
- 응답 머리글: `Content-Security-Policy: default-src 'self'`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store`(API). 외부 CDN·글꼴을 쓰지 않는다.
- 화면에 넣는 글(요약·goal·커밋 제목)은 전부 `textContent`로 넣는다(`innerHTML` 금지).
- TLS 1.2 이상.

## 7. 데이터 (모두 읽기만)
| 화면 | 원본 | 뽑는 것 |
|---|---|---|
| 에이전트 목록·개발 상태 | `.claude/agents/*.md`, `.claude/skills/requirements-interview/`, `shared/bus/agents.yaml`, `topics.yaml` | 고정 순서: 요구사항·메인·부품·기구·회로·회로 검증·PCB·PCB 검증·BOM·펌웨어 (+codex는 흐름에만). 상태 = **미개발**(정의 파일 없음) / **개발 중**(정의는 있으나 완료된 요청 없음) / **실사용**(done 요청 있음) — 자동 판정 |
| 개발 이력 | `git log <에이전트>-core`(없으면 master에서 해당 정의 파일의 이력), `docs/HANDOFF.md` | 최근 커밋 20개, HANDOFF에서 그 에이전트 이름·주제가 들어간 항목 |
| 동작 상태 | `98-Bus/01-Open`~`04-Closed/*.json`, `events.jsonl` | 요청마다 주제·보낸 쪽·담당·상태·시작·끝·비용·실행 횟수. 에이전트 카드의 현재 상태 = 실행 중 / 승인 대기 / 대기 / 한가함 |
| 결과 요약·세부 | `99-Agent/<요청 ID>.<실행 번호>.json`(agent-result 형식) | `summary`, `checks`(hard/soft·결과), `artifacts`(종류·경로), `approvals`, `usage`. 없으면 events의 마지막 `detail` |
| 데이터 흐름 | 요청의 `from` → 주제 담당(`topics.yaml` owner), `parent`/`root` | 에이전트 쌍마다 요청 수·주제·열린 요청 수. 최근 사건 50개 시간순 |
| git 흐름 | `git log --all --date-order -n 300`(해시·부모·ref·시각·제목) | 브랜치별 가로줄, 분기·병합 선 |
| 사용량 | 모든 프로젝트 `events.jsonl`의 `cost_usd`, `~/.claude/projects/**/*.jsonl`의 `usage` | 게시판 비용: 오늘·7일·누계, 에이전트별. 토큰: 오늘·7일 입력/출력/캐시 합 |

독립 검토 뒤 실제 데이터로 확정한 것 (내 판단)
- **읽는 곳 두 군데**: 주 체크아웃은 다른 브랜치(지금 `mech-core`, master보다 뒤)일 수 있다. 그래서 `projects/`만 주 체크아웃 폴더에서 읽고, 에이전트 정의·`shared/bus/*.yaml`·`docs/HANDOFF.md`는 `git show <ref>:<경로>`(설정 `ref`, 기본 `origin/master` — PR 병합이 GitHub에서 이뤄져 로컬 master가 뒤처지기 때문)로 읽는다.
- **카드 키와 표시 이름**: `requirements`(요구사항, 정의 = `.claude/skills/requirements-interview/SKILL.md`) · `main`(메인, 정의 없음) · `parts`(부품) · `mech`(기구) · `sch`(회로) · `sch-verify`(회로 검증) · `pcb`(PCB) · `pcb-verify`(PCB 검증) · `bom` · `fw`(펌웨어). 옛 이름 `sch-pcb`는 `sch`로 합쳐 센다. `codex`·`user`·`main`은 흐름 그림의 마디로 나온다. 사건의 `agent: bus`는 실행기라 마디가 아니다.
- **개발 상태**: done 요청(또는 요구사항은 `99-Agent`의 `agent: requirements` 결과)이 하나라도 있으면 **실사용**, 없고 정의 파일이 있으면 **개발 중**, 둘 다 없으면 **미개발**. 실적이 정의 파일보다 우선.
- **동작 상태**(그 에이전트가 담당인 요청 중 가장 급한 것 하나): `running`·`claimed` → 실행 중 / `needs_approval` → 승인 대기 / `waiting`(하위 요청 기다림)·`open` → 대기 / 가장 최근에 닫힌 요청이 `blocked`·`failed`·`unhandled` → 막힘(경고 표시) / 그 밖 → 한가함. 지금 상태는 요청 파일이 놓인 폴더와 파일의 `status`로 본다.
- **흐름 화살표**: 요청 파일의 `from`(요청을 올린 에이전트, 예: `mech`가 올린 `parts.select`) → 주제 담당. 요청 사이의 부모·자식은 `parent`·`root`.
- **결과 JSON**: 파일 이름은 `<요청 ID>.<실행 번호>.json`이고 한 요청에 여러 개다. 요약에는 요청 파일의 `result`가 가리키는 마지막 것을, 요청 상세에는 `<요청 ID>.*.json` 전부를 실행 순으로 보여 준다. 요청에 속하지 않는 결과(`T-REQ-001.json` 등)는 그 `agent`의 결과로 붙인다.
- **비용**: 사건의 `cost_usd`는 그 실행 한 번의 값이다(`bus_flow._run_cost`가 세션 누적값에서 뺀다). 그대로 더한다. `running →` 전이에만 값이 있다.
- **토큰**: `~/.claude/projects` 아래에서 이 저장소 경로로 시작하는 폴더(`C--Users-Jacker-Desk-Desktop-Project-00--Claude-Agents*`)만 센다.
- **프로젝트 목록**: `98-Bus/events.jsonl`이 있는 프로젝트만. 게시판이 없는 프로젝트(`modular-power`)는 나오지 않는다.

- 읽는 중에 파일이 바뀌어 JSON이 깨져 있으면 그 파일은 건너뛰고 다음 갱신 때 다시 읽는다. 잠금 파일(`bus.lock`)은 건드리지 않는다.
- `~/.claude/projects` 훑기는 무거울 수 있어 수정 시각이 7일 안인 파일만, 결과는 60초 캐시. 다른 API는 5초 캐시.

API (모두 로그인 필요, JSON)
- `GET /api/projects` — 프로젝트 이름 목록(게시판이 있는 것만)
- `GET /api/state?project=<p>` — 에이전트 카드, 흐름(쌍·최근 사건), 요청 목록(goal 앞 200자)
- `GET /api/agent?name=<a>` — 개발 이력(요청 목록은 `state`에 이미 있어 화면에서 거른다)
- `GET /api/request?project=<p>&id=<req>` — 요청 전문, 사건 이력, 결과 JSON
- `GET /api/git` — 커밋·브랜치
- `GET /api/usage`

## 8. 화면
상단 띠: 프로젝트 선택(기본 = 가장 최근 사건이 있는 프로젝트), 마지막 갱신 시각, **사용량 작은 뷰**(오늘 비용 · 7일 비용, 누르면 에이전트별·토큰 펼침), 로그아웃.

메인 탭 (위에서 아래로)
```
┌ 요구사항 ┐ ┌ 부품 ───┐ ┌ 기구 ───┐ ┌ 회로 ───┐ ┌ 회로검증 ┐ ┌ PCB ──┐ …
│ 실사용   │ │ 실사용   │ │ 실사용   │ │ 실사용   │ │ 실사용   │ │ 미개발 │
│ ● 한가함 │ │ ● 실행중 │ │ ● 대기   │ │ ● 승인대기│ │ ● 한가함 │ │        │
│ 최근 요약 2줄 · 요청 n건 · $x                                    │
└─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘ └───────┘
데이터 흐름:  에이전트 = 마디, 요청 = 화살표(굵기 = 건수, 색 = 열린 요청 유무, 글 = 주제)
              아래에 최근 사건 목록(시각 · 요청 ID · 주제 · 상태 전이 · 요약 한 줄)
git 흐름:     master ──●────●─────────●──
              sch-pcb-core   └─●─●─●──┘        (브랜치 = 가로줄, 왼쪽이 과거, 가로 스크롤)
```
- 에이전트 카드를 누르면 세부 탭으로 간다.
- 흐름의 화살표나 사건을 누르면 그 요청 상세(옆 서랍)가 열린다.
- git 점에 올리면(휴대폰은 누르면) 해시·제목·시각.

세부 탭 (에이전트 하나)
- 개발: 상태, 정의 파일·허용 도구 수, 브랜치와 최근 커밋, HANDOFF의 관련 항목.
- 동작: 요청 표(ID · 주제 · 보낸 쪽 · 상태 · 시작 · 걸린 시간 · 비용), 상태로 거르기.
- 결과물: 요청을 누르면 요약 전문, 검사 결과(hard 실패는 빨강, soft 경고는 규칙 ID와 사유), 산출물 경로 목록, 승인 대기 질문(읽기만), 사건 이력.

상태는 색만으로 구분하지 않고 글자·모양을 함께 쓴다. 휴대폰 폭(375px)에서 카드는 한 줄 가로 스크롤 또는 2열.

## 9. 시험
`python -m unittest dashboard.test_dashboard` (임시 폴더에 가짜 게시판을 만들어 돌린다)
- 비밀번호 해시·검증, 5회 실패 잠금, 만료된 세션 거부.
- 세션 없는 `/api/*`는 401, 정적 파일 목록 밖 경로는 404, 잘못된 `project`·`id`는 400.
- `state`: 사건 기록에서 에이전트 상태·흐름 쌍·비용 합이 기대값과 같다. 깨진 JSON 파일은 건너뛴다.
- git 가로줄 배치: 병합 한 번이 있는 작은 이력에서 줄 번호가 기대값과 같다.
마지막에 실제 `interview-test` 데이터로 띄워 화면을 직접 확인한다(데스크톱·375px).

## 10. 만드는 사람에게 맡기는 것
- 색·글꼴·간격 등 시각 설계(`ui-ux-pro-max`), 흐름 그림과 git 그래프의 SVG 배치 계산 방식.
- HANDOFF에서 에이전트 관련 항목을 고르는 낱말 목록.
- 캐시 구현, 파일 훑기 최적화.
