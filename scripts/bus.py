"""Agent Bus CLI. 사용: python scripts/bus.py <명령> --project <이름> ... (명령 설명: shared/bus/bus.md)"""
import argparse
import sys
import time
from pathlib import Path

import bus_core
import bus_flow
import bus_pipeline

REPO = Path(__file__).resolve().parent.parent
TICK_SECS = 5


def _agents(s):
    return s.split(",") if s else None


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
            bus_flow.run_until_idle(project, reg, launcher, agents, a.agents_dir)
        else:
            procs = {}
            print(f"실행 중 ({TICK_SECS}초마다 확인, 종료는 Ctrl+C)")
            try:
                while True:
                    procs = bus_flow.tick(project, reg, launcher, agents, procs, a.agents_dir)
                    time.sleep(TICK_SECS)
            except KeyboardInterrupt:
                print("종료합니다")
    finally:
        bus_core.release_run_lock(project)
    return 0


def cmd_status(a, project, reg):
    reqs = bus_core.list_requests(project)
    live = [r for r in reqs if not bus_core.is_closed(r)]
    print("[멈춤: 사용자 답 필요]")
    cards = [r for r in live if r["status"] in ("needs_approval", "unhandled")]
    for r in cards:
        card = r.get("card") or {}
        print(f"  {r['req_id']}  {card.get('question', r['topic'])}")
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


def cmd_answer(a, project, reg):
    req = bus_core.load(project, a.req_id)
    options = (req.get("card") or {}).get("options", [])
    try:
        picks = [options[int(n) - 1] for n in a.numbers.split(",")]
        if any(int(n) < 1 for n in a.numbers.split(",")):
            raise IndexError
    except (ValueError, IndexError):
        raise ValueError(f"번호가 선택지 밖입니다: {a.numbers} (선택지 {len(options)}개)")
    got = bus_flow.answer(project, a.req_id, picks, a.file)
    print(f"{a.req_id}: {', '.join(picks)} -> {got['status']}")


def cmd_provide(a, project, reg):
    bus_pipeline.provide(project, reg, a.kind, a.path)
    print(f"{a.kind} = {a.path}")


def cmd_next(a, project, reg):
    for st in bus_pipeline.ready_stages(project, reg):
        print(st)


def cmd_start(a, project, reg):
    req = bus_pipeline.start_stage(project, reg, a.stage, _agents(a.agents), a.agents_dir)
    print(f"{req['req_id']} ({req['status']})")


def cmd_cancel(a, project, reg):
    print(f"취소한 요청 {bus_flow.cancel_root(project, a.root)}개")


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
    add("provide", cmd_provide, "kind", "path")
    add("next", cmd_next)
    p = add("start", cmd_start, "stage")
    p.add_argument("--agents")
    add("cancel", cmd_cancel, "root")
    return ap


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    project = Path(a.project_dir) if a.project_dir else REPO / "projects" / a.project
    try:
        if not project.is_dir():
            raise ValueError(f"프로젝트 폴더 없음: {project}")
        return a.fn(a, project, bus_core.load_registry()) or 0
    except (ValueError, FileNotFoundError, TimeoutError) as e:
        print(f"오류: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    sys.exit(main())
