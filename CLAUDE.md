# HW Agent — AI 하드웨어 개발 에이전트 하네스

이 저장소는 하드웨어 개발(기구·회로·PCB·부품·BOM·펌웨어)을 자동화하는 멀티 에이전트 하네스다.
처음 세션을 시작하면 `docs/HANDOFF.md`를 먼저 읽고 현재 단계와 다음 할 일을 확인한다.
작업 하나를 마칠 때마다 `docs/HANDOFF.md`에 한 일과 다음 할 일을 적어, 다른 세션이 그 문서만 읽고 이어서 시작할 수 있게 한다 (사용자 규칙 2026-12-15).

## 문서
- `docs/HANDOFF.md` — 지금까지의 논의 요약, 현재 단계, 다음 할 일 (먼저 읽기)
- `docs/architecture.md` — 아키텍처 v0.5 (결정 사항, 파이프라인, 규칙 체계, 출력 형식)
- `shared/contracts/spec.md` — 요구사항 → 메인 전달 계약 (필드별 누락 시 동작). 검사: `python scripts/check_spec_contract.py <spec.yaml>`
- `docs/harness-questions-answered.md` — 사용자의 원본 요구사항 답변과 아키텍처 초안

## 구조
- 요구사항 에이전트 → 메인 감독 에이전트 → 서브에이전트(기구 / 회로·PCB / 부품 검증·시뮬레이션 / BOM / 펌웨어)
- 서브에이전트는 게시판(`projects/<p>/98-Bus/`, `scripts/bus.py`, 설명 `shared/bus/bus.md`)으로 요청을 주고받는다. 메인은 최초 분할·감시·종합만 한다. 메인은 게시판 에이전트 `main`이다: `bus.py post --topic main.start --from user --input spec=00-Spec/spec.yaml --goal …` 뒤 `bus.py run --agents main,parts,mech,sch,sch-verify,pcb,pcb-verify` (운영법 `shared/bus/bus.md` "메인 감독").
- 감시: `scripts/watch.py run`(모델 없는 루프, 프로젝트 전부)이 진행률·지연을 계산해 대시보드·휴대폰에 알리고 지연이면 `main` 에이전트에 진단을 올린다. 운영법 `shared/bus/bus.md` "감시·개입".
- 실행 환경: Claude Code CLI (로컬 Windows PC). Claude Agent SDK는 쓰지 않는다.
- 대시보드(`dashboard/`, 사용법 `dashboard/README.md`): 로컬 웹 서버가 게시판·결과 JSON·git을 읽어 표시하는 읽기 전용 화면. 외부 접속은 포트 8443 하나, HTTPS(자체 서명) + 로그인 (사용자 결정 2026-12-17).

## 규칙 우선순위 (반드시 지킴)
1. **L1 Hard** — DFM(JLCPCB 공정 능력), 데이터시트 절대 최대 정격, ERC/DRC. 위반 시 수정 필수.
2. **L2 Soft** — 사용자의 개발 관점 규칙(`rules/*.md`, ID 부여: `MECH-S04`, `PCB-S06` 등).
   위반 가능하나 규칙 ID와 사유를 반드시 기록한다. 사용자 피드백으로 계속 수정된다.

## 작업 원칙
- 수치·부품번호·핀 정보에는 출처(데이터시트 URL과 페이지, 조회 결과와 조회일)를 남긴다. 추측으로 채우지 않는다.
- 에이전트 개발은 에이전트별 브랜치에서 커밋한다: `mech-core`, `sch-pcb-core`처럼 `<에이전트>-core`. 다른 에이전트의 브랜치에 커밋하거나 병합하지 않는다. 끝나면 사용자 확인 뒤 `master`에 병합한다 (사용자 규칙 2026-12-15).
- 기존 파일을 수정하기 전에 백업(브랜치 또는 복사본)한다. 파일 삭제는 하지 않고 `_trash/`로 이동한다.
- 외부 주문·결제는 절대 하지 않는다.
- 되돌릴 수 없는 작업, 최종 결과물 폴더의 확정 파일 수정, 부품 변경, 삭제·덮어쓰기는 사용자 승인을 받는다. 작업 폴더(`_temp/`)와 `docs/HANDOFF.md` 수정은 승인 없이 한다.
- 사용자에게 묻는 질문은 가능하면 선택형(AskUserQuestion, 복수 선택 허용)으로 한다.
- 실패하면 원인과 해결 방법을 짧게 정리해 사용자에게 보고한다.
- 사용자와의 대화와 문서는 한국어로 작성한다.
- 작업을 시작하기 전에 `rules/`와 `docs/harness-questions-answered.md`에서 그 작업에 해당하는 규칙을 먼저 읽고, 적용한 규칙 ID를 결과에 적는다 (사용자 지적 2026-12-10·11·15).
- 기구·회로의 변경이나 이슈를 보고할 때는 해당 부분을 표시한 이미지(배치도, 단면도, 조립도, 회로도)를 함께 보여준다. 말로만 설명하지 않는다 (사용자 규칙 2026-12-12).
- 보고서와 비교표는 결론을 맨 위에 쓰고, 표에는 핵심 수치만 넣고, 근거는 해당 행 바로 아래에 둔다 (사용자 지적 2026-12-03·17).
- 브랜치를 `master`에 병합한 뒤에는 주 체크아웃을 `master`로 돌리고, 병합 사실을 `docs/HANDOFF.md`에 적는다 (사용자 지적 2026-12-15·17).
- Fusion 360·KiCad 파일이 열려 있어 작업이 막히면 직접 닫아도 되는지 한 번 묻고, 승인받으면 직접 닫고 이어서 진행한다.
- 분석·설계 결론은 Codex와 교차 검증하고, 불일치 항목을 표로 보고한다.

## 데이터시트 읽기 (모든 에이전트)
- 값은 PDF 쪽을 통째로 읽지 말고 스크립트가 뽑은 표로 읽는다. 시험 결과와 한계: `docs/evaluations/2026-12-15_ds-tables-trial.md`.
- ① 부품 폴더에 `<P>/02-PCB/05-Datasheet/<부품 폴더>/<PDF 이름에서 .pdf를 뺀 것>.tables.yaml`이 있으면 그것을 읽는다. 파일에 PDF의 sha256이 있으니 PDF가 바뀌었으면 ②로 다시 만든다.
- ② 없으면 `python scripts/ds_figure.py extract <pdf> <위 경로>`로 만들고 읽는다.
- ③ 필요한 표가 없으면 `python scripts/ds_figure.py find <pdf> "<문구>"`로 쪽을 찾고 `python scripts/ds_figure.py tables <pdf> <쪽>`. "표 없음"이면 `python scripts/ds_figure.py text <pdf> <쪽>`.
- ④ 그림(전형 회로·핀 배치·그래프)만 `page`/`crop`으로 그림을 만들어 Read. PDF를 Read(pages)로 읽는 것은 ①~③이 모두 안 될 때 마지막 수단.
- 한계: 칸 글자는 그대로 옮기지만 열 배치는 추정이다. `unreliable: true`(명령 출력에서는 `# 주의` 줄)가 붙은 표는 그 쪽을 `page`·`crop` 그림으로 열을 확인한 뒤 쓴다(`text`는 열을 보여 주지 않는다). Maxim형 표(머리 칸에 MIN·TYP·MAX가 함께)는 항상 여기에 해당한다.
- 표시가 없어도 판정·정격에 쓰는 값(절대 최대, 문턱, 한계)은 그 쪽의 `text` 출력에 같은 숫자와 단위가 있는지 한 번 대조한다. 근거에는 쪽 번호를 적는다.
- `extract` 결과는 `pages`(쪽마다 표)와 `sections`(절 제목 → 쪽 번호)다. 절 제목은 쪽 단위 추정이고, 기호·조건 글자는 아래첨자 때문에 흐트러질 수 있다.
- 표준 절 제목에 안 맞는 표(예: "ESD Ratings—JEDEC", "Pin Functions TPD4E05U06")는 `extract`가 놓치니 ③으로 읽는다.

## 출력 형식
- 각 에이전트의 Task 결과는 `schemas/agent-result.schema.json` 형식의 JSON으로
  `projects/<프로젝트>/99-Agent/<task_id>.json`에 저장한다 (대시보드가 읽음).
- 사람이 읽을 문서는 필요할 때만 만든다.

## 프로젝트 폴더 트리
- 개별 하드웨어 프로젝트는 `projects/<프로젝트명>/` 아래에 만든다. 최상위 폴더명이 프로젝트명이며, 요구사항 에이전트에서 사용자가 지정한다.
- 신규 프로젝트는 `python scripts/init_project.py <프로젝트명>`으로 아래 트리를 만든다.
  이미 진행된 프로젝트도 이 트리에 맞춰 작업한다 (같은 명령으로 빠진 폴더만 추가된다).
- 모든 폴더명은 `두자리숫자-이름` 형식, 오름차순이다. 하위 폴더 번호는 다시 01부터 시작한다.
- `_`로 시작하는 폴더(`_temp`, `_archive`, `_trash`)는 관리용이라 번호를 붙이지 않는다.

```
<프로젝트명>/
├─ 00-Spec/            요구사항 에이전트: spec.yaml, spec.md
│  ├─ 01-Concept/      기구 콘셉트 3안 이미지 (요구사항 단계, 확정 형상 아님)
│  └─ 02-Input/        사용자가 준 기존 기구 설계·PCB 부품 배치 파일 (있을 때만)
├─ 01-Case/            기구 설계 에이전트 (Fusion 360 작업 공간)
│  ├─ 01-Backup/       수정 전 백업. YYMMDD_Case.zip 형식, Zip으로만 저장
│  ├─ 02-STEP/         생성되는 STEP 파일 전부
│  ├─ 03-PCB/          PCB STEP, PCB 외곽 DXF, 부품 배치 DXF, PCB에 쓰인 부품(USB, ESP32 등).
│  │                   PCB는 실장 부품을 포함한 Assembly 파일로 관리
│  │                   └ parts/   주요 부품 STEP·DXF·dims.yaml (공용 라이브러리 shared/mech/parts/에서 복사)
│  ├─ 04-Components/   기구를 제외한 나머지 기구 부품 (볼트, 너트 등)
│  └─ 05-Assembly/     제작할 기구 파일, 최종 Assembly 파일 (조립도·조립 순서 그림 포함)
├─ 02-PCB/             회로·PCB 설계 에이전트 (KiCad 작업 공간)
│  ├─ 01-Backup/       수정 전 백업. YYMMDD_PCB.zip 형식, Zip으로만 저장
│  ├─ 02-견적/          사용자 전용 — 에이전트는 쓰지 않음
│  ├─ 03-BOM/          KiCad에서 추출한 BOM
│  ├─ 04-Project/      KiCad 프로젝트
│  ├─ 05-Datasheet/    수집한 데이터시트 전부
│  ├─ 06-JLCPCB 전달자료/ 사용자 전용 — 에이전트는 쓰지 않음
│  └─ 07-Reference/    사용자 전용 — 에이전트는 쓰지 않음
├─ 03-Firmware/        펌웨어 에이전트 (VS Code 작업 공간), 하위 트리 미정
├─ 04-Application/     하위 트리 미정
├─ 98-Bus/             에이전트 간 요청 게시판 (bus.py가 관리)
└─ 99-Agent/           에이전트 결과 JSON (<task_id>.json, 대시보드가 읽음)
```

## 작업 파일 관리
- 에이전트가 작업 중 만든 모든 프로그램, 스크립트, md, 이미지 등은 결과물과 함께 보관한다.
- 순서:
  1. 작업 시작 전 해당 작업 폴더 안에 임시 폴더 `_temp/<task_id>/`를 만든다 (예: `02-PCB/_temp/T-012/`).
  2. 중간 피드백·최종 확인 전까지는 임시 폴더에서만 작업한다.
  3. 중간 피드백을 받으면 임시 폴더 안을 파일 종류·역할별 폴더로 정리한다.
     정리된 상태에는 최종 결과물이 있고, 나머지 자료는 폴더별로 나뉘어 있어야 한다.
  4. 최종 확인을 받으면 최종 결과물을 트리의 정해진 폴더에 두고,
     임시 폴더 전체를 `<작업 폴더>/_archive/YYMMDD_<task_id>.zip` 하나로 압축한다.
     압축이 확인되면 임시 폴더는 `_trash/`로 옮긴다.

## 스킬
- `/requirements-interview` — 요구사항 인터뷰 → 기능 명세서(spec.yaml) 생성. 1단계 구현 대상.
- `/mech-design-rules` — 기구 설계·검토 시 사용자 설계 원칙(MECH-S01~S46, 상세 `rules/mech-rules.md`) 적용. 사용자가 열어 둔 모델 검토는 `scripts/fusion/model_review.py`(읽기 전용).

## 도구 (로컬 PC)
- `scripts/ds_figure.py` — 데이터시트 표·글자·그림 읽기(`extract`·`tables`·`text`·`find`·`page`·`crop`), 모든 에이전트 사용
- KiCad 10.0 + MCP 서버 2개(`kicad`, `kicad-mcp-pro`) — 기능이 겹친다. 게시판 에이전트에는 `shared/bus/agents.yaml`의 `mcp_config`로 필요한 것만 노출한다 (sch는 `kicad` 하나)
- Fusion 360 (STEP만 출력, 요청 시에만 구속 없는 히스토리 모델), ESP-IDF, VS Code, Codex(교차 검증)

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

Rules:
- When graphify-out/graph.json exists, run `graphify query "<question>"` before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. Read raw files only for lines the graph or an earlier read already located. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. When the answer is under a Markdown heading, `graphify section "<heading>"` prints that section's text, so the .md need not be opened. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- Do not run `graphify update .` in a worktree: `GRAPHIFY_OUT` points every worktree at the main checkout's graph, and an update there would overwrite it with branch code. The git hooks rebuild the graph on `master` after each commit and merge. In the main checkout, run it only after code changes you have not committed.
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.
