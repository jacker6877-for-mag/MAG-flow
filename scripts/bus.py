"""Agent Bus CLI. 사용: python scripts/bus.py <명령> --project <이름> ... (명령 설명: shared/bus/bus.md)"""
import argparse
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

import bus_core
import bus_datasheet
import bus_flow
import bus_main
import bus_pipeline

REPO = Path(__file__).resolve().parent.parent
TICK_SECS = 5


def _agents(s):
    return [x.strip() for x in s.split(",") if x.strip()] or None if s else None


def loop(project, reg, launcher, agents, agents_dir, tick=bus_flow.tick, sleep=time.sleep, max_iter=None):
    """tick 하나가 실패해도 게시판은 계속 돈다. KeyboardInterrupt는 호출자가 처리한다."""
    procs, n = {}, 0
    while max_iter is None or n < max_iter:
        n += 1
        try:
            procs = tick(project, reg, launcher, agents, procs, agents_dir)
        except Exception as e:
            print(f"오류: {e!r}", file=sys.stderr)
        sleep(TICK_SECS)


def cmd_post(a, project, reg):
    inputs = []
    for item in a.input:
        kind, sep, path = item.partition("=")
        if not sep or not kind or not path:
            raise ValueError(f"--input은 kind=path 형식: {item}")
        inputs.append({"kind": kind, "path": path})
    req, why = bus_flow.post(project, reg, a.topic, a.frm, inputs, a.goal, agents_dir=a.agents_dir)
    if why:
        raise ValueError(f"요청 거절: {why}")
    print(f"{req['req_id']} ({req['status']})")


def cmd_run(a, project, reg):
    if not bus_core.acquire_run_lock(project):
        print("이미 실행 중입니다 (bus.lock)")
        return 1
    try:
        launcher = bus_flow.fake_launcher if a.fake else bus_flow.claude_launcher
        agents = _agents(a.agents)
        n = bus_flow.recover(project)
        if n:
            print(f"복구한 요청 {n}개")
        if a.once:
            # 실제 claude 실행은 수십 분 걸릴 수 있다. 가짜 실행기는 기본 60초
            bus_flow.run_until_idle(project, reg, launcher, agents, a.agents_dir, **({} if a.fake else {"timeout": 3600}))
        else:
            print(f"실행 중 ({TICK_SECS}초마다 확인, 종료는 Ctrl+C)")
            try:
                loop(project, reg, launcher, agents, a.agents_dir)
            except KeyboardInterrupt:
                print("종료합니다")
    finally:
        bus_core.release_run_lock(project)
    return 0


def cmd_status(a, project, reg):
    reqs = bus_core.list_requests(project)
    live = [r for r in reqs if not bus_core.is_closed(r)]
    print("[멈춤: 사용자 답 필요]")
    cards = [r for r in reqs if (r["status"] in ("needs_approval", "unhandled") and not bus_core.is_closed(r))
             or (r.get("card") or {}).get("kind") == "closed"]  # 사용자가 올린 요청의 blocked/failed (설계 7.1)
    for r in cards:
        card = r.get("card") or {}
        qs = card.get("questions")
        if qs:
            print(f"  {r['req_id']}  질문 {len(qs)}개 — 답: 질문마다 번호를 / 로 나눔 (예: 1/2,3)")
            for n, q in enumerate(qs, 1):
                print(f"    Q{n}. {q['question']}{' (여러 개 선택)' if q.get('multi') else ''}")
                for i, o in enumerate(q["options"], 1):
                    print(f"      {i}. {o}")
            continue
        print(f"  {r['req_id']}  {card.get('question', r['topic'])}{' (여러 개 선택)' if card.get('multi') else ''}")
        for i, o in enumerate(card.get("options", []), 1):
            print(f"    {i}. {o}")
    if not cards:
        print("  없음")
    for title, sts in (("실행 중", ("claimed", "running")), ("대기", ("open", "waiting"))):
        print(f"[{title}]")
        rows = [r for r in live if r["status"] in sts]
        for r in rows:
            print(f"  {r['req_id']}  {r['topic']}  {r['status']}")
        if not rows:
            print("  없음")
    print("[root별 실행 횟수]")
    roots = {}
    for r in reqs:
        t = roots.setdefault(r.get("root") or r["req_id"], [0, 0])
        t[0] += r.get("runs", 0)
        t[1] += r.get("resumes", 0)
    for root, (runs, resumes) in sorted(roots.items()):
        print(f"  {root}  실행 {runs}회 / 재개 {resumes}회")
    if not roots:
        print("  없음")
    print("[재검토 필요 단계]")
    review = bus_pipeline.load_state(project)["review"]
    for stage, why in review.items():
        print(f"  {stage}: {why}")
    if not review:
        print("  없음")
    print("[데이터시트 없음]")
    miss = bus_datasheet.missing(project)
    for m in miss:
        print(f"  {m}")
    if not miss:
        print("  없음")


def _pick(options, numbers):
    try:
        if any(int(n) < 1 for n in numbers.split(",")):
            raise IndexError
        return [options[int(n) - 1] for n in numbers.split(",")]
    except (ValueError, IndexError):
        raise ValueError(f"번호가 선택지 밖입니다: {numbers} (선택지 {len(options)}개)")


def cmd_answer(a, project, reg):
    card = bus_core.load(project, a.req_id).get("card") or {}
    qs = card.get("questions")
    if qs:  # 질문이 여럿: "1/2,3" = Q1에 1번, Q2에 2·3번
        parts = a.numbers.split("/")
        if len(parts) != len(qs):
            raise ValueError(f"질문 {len(qs)}개마다 번호를 / 로 나눠 주세요 (예: {'/'.join(['1'] * len(qs))}): {a.numbers}")
        picks = [_pick(q["options"], n) for q, n in zip(qs, parts)]
        shown = " / ".join(", ".join(p) for p in picks)
    else:
        picks = _pick(card.get("options", []), a.numbers)
        shown = ", ".join(picks)
    got = bus_flow.answer(project, a.req_id, picks, a.file, a.note,
                         by="main" if os.environ.get("BUS_AGENT") == "main" else "user")
    print(f"{a.req_id}: {shown} -> {got['status']}")


def cmd_revise(a, project, reg):
    got = bus_flow.revise(project, a.req_id, a.note)
    print(f"{a.req_id}: 수정 요청 -> {got['status']}")


def cmd_retry(a, project, reg):
    got = bus_flow.retry(project, a.req_id, a.note)
    print(f"{a.req_id}: 재시도 -> {got['status']}")


def cmd_note(a, project, reg):
    bus_flow.note(project, a.req_id, a.note)
    print(f"{a.req_id}: 메모 저장 (다음 재개 지시문에 들어감)")


def cmd_provide(a, project, reg):
    bus_pipeline.provide(project, reg, a.kind, a.path)
    print(f"{a.kind} = {a.path}")


def cmd_next(a, project, reg):
    for st in bus_pipeline.ready_stages(project, reg):
        print(st)


def cmd_start(a, project, reg):
    req = bus_pipeline.start_stage(project, reg, a.stage, _agents(a.agents), a.agents_dir,
                                   frm=a.frm, goal=a.goal)
    print(f"{req['req_id']} ({req['status']})")


def cmd_cancel(a, project, reg):
    print(f"취소한 요청 {bus_flow.cancel_root(project, a.root)}개")


def cmd_inbox(a, project, reg):
    plan = bus_main.load_plan(project) or {}
    upto, events = bus_main.pending(project, plan)
    out = {"upto": upto, "events": events}
    if bus_main.plan_error(project):  # 깨진 plan은 events_done 0으로 읽힌다: 메인이 알아채게 알린다
        out["error"] = bus_main.plan_error(project)
    print(json.dumps(out, ensure_ascii=False))


def cmd_cost(a, project, reg):
    plan, since, error = bus_main.load_plan(project) or {}, None, bus_main.plan_error(project)
    budget = plan.get("budget")
    if isinstance(budget, dict):
        since = str(budget["approved_at"]) if budget.get("approved_at") else None
    elif "budget" in plan:  # 메인(LLM)이 쓴 값이라 틀릴 수 있다: 죽지 않고 전체 누계와 오류를 낸다
        error = f"budget이 맵이 아님: {budget!r}"
    if since:
        try:
            bus_main._when(since)
        except ValueError as e:
            since, error = None, f"budget.approved_at 형식 오류: {e}"
    costs = bus_main.stage_costs(Path(project).resolve().parent, reg)
    stages = {st: {"n": len(costs.get(st, [])), "median_usd": statistics.median(costs[st]) if costs.get(st) else None}
              for st, s in reg["stages"].items() if "gate" not in s}
    out = {"spent_usd": bus_main.spent(project, since), "since": since, "stages": stages}
    if error:
        out["error"] = error
    print(json.dumps(out, ensure_ascii=False))


def cmd_stage(a):
    """진행 단계 보고. 감시용이라 어떤 경우에도 0을 돌려준다."""
    try:
        stages = bus_core.load_registry()["topic_stages"].get(os.environ.get("BUS_TOPIC"))
    except Exception:  # 등록부를 못 읽어도 단계 줄은 기록한다 (단계 id 검사만 건너뜀)
        stages = None
    if a.list:  # 이 요청 주제의 단계 id 목록. 아무것도 쓰지 않는다
        for s in stages or []:
            print(f"{s['id']}  {s['name']}")
        if not stages:
            print("이 주제는 보고할 단계가 없다")
        return 0
    unknown = False
    if not a.stage:
        print("경고: 단계 id 없음", file=sys.stderr)
        return 0
    if stages is not None and a.stage not in [s["id"] for s in stages]:
        unknown = True
    if not bus_core.report(stage=a.stage, note=a.note, unknown=unknown):
        print("경고: 진행 보고를 쓰지 못함 (BUS_PROJECT_DIR 없음 등)", file=sys.stderr)
    return 0


WRITE_CMDS = {"post", "run", "answer", "revise", "retry", "note", "provide", "start", "cancel"}  # stage는 자기 진행 보고라 뺀다


def build_parser():
    ap = argparse.ArgumentParser(prog="bus.py", description="Agent Bus CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, *pos):
        p = sub.add_parser(name)
        for x in pos:
            p.add_argument(x)
        g = p.add_mutually_exclusive_group(required=True)
        g.add_argument("--project")
        g.add_argument("--project-dir")
        p.add_argument("--agents-dir", type=Path, default=bus_flow.AGENTS_DIR)
        p.set_defaults(fn=fn)
        return p

    p = add("post", cmd_post)
    p.add_argument("--topic", required=True)
    p.add_argument("--from", dest="frm", required=True)
    p.add_argument("--input", action="append", default=[])
    p.add_argument("--goal", required=True)
    p = add("run", cmd_run)
    p.add_argument("--agents")
    p.add_argument("--fake", action="store_true")
    p.add_argument("--once", action="store_true")
    add("status", cmd_status)
    p = add("answer", cmd_answer, "req_id", "numbers")
    p.add_argument("--file")
    p.add_argument("--note", help="사용자 메모 (부품 승인 용도 등): 재개 지시문에 그대로 전달")
    p = add("revise", cmd_revise, "req_id")
    p.add_argument("--note", required=True, help="사용자 수정 요청 (승인 카드 대신): 같은 세션이 재개돼 문서를 고친다")
    p = add("retry", cmd_retry, "req_id")
    p.add_argument("--note", help="새 지시: 있으면 '사용자 수정 요청'으로 재개 (없으면 같은 결과를 다시 내라는 재시도)")
    p.description = "failed·blocked 요청을 같은 세션으로 다시 시작 (Fusion 멈춤·권한 막힘 해소 후)"
    p = add("note", cmd_note, "req_id")
    p.add_argument("--note", required=True, help="기다리는 요청에 사용자 메모: 다음 재개 지시문에 '사용자 메모'로 들어간다")
    add("provide", cmd_provide, "kind", "path")
    add("next", cmd_next)
    p = add("start", cmd_start, "stage")
    p.add_argument("--agents")
    p.add_argument("--from", dest="frm", default="user", help="요청자 (메인이 시작할 때 main)")
    p.add_argument("--goal", help="요청 지시문 (기본: 단계 <이름>)")
    add("cancel", cmd_cancel, "root")
    add("inbox", cmd_inbox)
    add("cost", cmd_cost)
    p = sub.add_parser("stage", description="진행 단계 보고 (BUS_* 환경 변수 사용, 항상 종료 코드 0)")
    p.add_argument("stage", nargs="?")
    p.add_argument("--list", action="store_true", help="이 요청 주제의 단계 id 목록을 출력")
    p.add_argument("--note")
    p.set_defaults(fn=cmd_stage, project_free=True)
    return ap


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    topic = os.environ.get("BUS_TOPIC") or ""
    if topic.startswith("watch.") and a.cmd in WRITE_CMDS:  # 감시 세션은 남의 기록을 읽는다: 주입이 통해도 게시판을 못 바꾸게 (I2)
        print(f"오류: 감시 세션({topic})에서는 게시판 상태를 바꾸는 명령을 쓸 수 없음: {a.cmd}", file=sys.stderr)
        return 2
    if getattr(a, "project_free", False):  # stage는 프로젝트를 환경 변수에서 얻는다
        try:
            return a.fn(a)
        except Exception as e:
            print(f"경고: {e}", file=sys.stderr)
            return 0
    try:
        if a.project_dir:
            project = Path(a.project_dir)
        else:
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", a.project):
                raise ValueError(f"프로젝트명은 영문 소문자·숫자·하이픈만: {a.project!r}")
            project = (REPO / "projects" / a.project).resolve()
            if not project.is_relative_to(REPO / "projects"):
                raise ValueError(f"projects/ 밖의 경로: {a.project!r}")
        if not project.is_dir():
            raise ValueError(f"프로젝트 폴더 없음: {project}")
        return a.fn(a, project, bus_core.load_registry()) or 0
    except (ValueError, OSError, KeyError) as e:  # JSONDecodeError는 ValueError
        print(f"오류: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    sys.exit(main())
