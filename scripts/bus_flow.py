"""Agent Bus 흐름: 요청 올리기와 상한 판정 (설계 6.2, 7.2, 7.3)."""
import stat
from pathlib import Path

import bus_core

AGENTS_DIR = Path(__file__).resolve().parent.parent / ".claude" / "agents"


def owner_available(reg, owner, agents=None, agents_dir: Path = AGENTS_DIR) -> bool:
    if owner == "user":
        return True
    return (Path(agents_dir) / f"{owner}.md").exists() and (agents is None or owner in agents)


def _owner(reg, topic):
    return reg["topics"].get(topic, {}).get("owner")


def post(project, reg, topic, frm, inputs, goal, parent=None, agents=None, agents_dir: Path = AGENTS_DIR):
    with bus_core.state_lock(project):
        return _post(project, reg, topic, frm, inputs, goal, parent, agents, agents_dir)


def _post(project, reg, topic, frm, inputs, goal, parent=None, agents=None, agents_dir: Path = AGENTS_DIR):
    """잠금 없는 본체. 호출자가 state_lock을 잡고 있어야 한다. 반환: (요청 또는 기존 요청, 거절 사유)."""
    project = Path(project)
    depth = parent["depth"] + 1 if parent else 0
    if depth > reg["limits"]["depth"]:
        return None, "깊이 초과"

    ins, missing = [], []
    base = project.resolve()
    for i in inputs:
        sha, why = None, None
        try:  # 에이전트가 준 경로: NUL, 너무 긴 경로, 링크 순환, 접근 제한이 예외를 낼 수 있다
            f = (base / i["path"]).resolve()
            if Path(i["path"]).is_absolute() or not f.is_relative_to(base):  # 프로젝트 밖(절대 경로, ..)은 받지 않는다
                why = "프로젝트 밖 경로"
            elif not stat.S_ISREG(f.stat().st_mode):  # is_file()은 NUL 등 오류를 False로 삼켜 "파일 없음"과 구분이 안 된다
                why = "파일 없음"
        except FileNotFoundError:
            why = "파일 없음"
        except (ValueError, RuntimeError, OSError):
            why = "경로 오류"
        if not why:
            try:
                sha = bus_core.sha256_file(f)
            except OSError:  # is_file 뒤에 지워졌거나 잠김
                why = "읽기 실패"
        ins.append({"kind": i["kind"], "path": i["path"], "sha256": sha})
        if why:
            missing.append({"kind": i["kind"], "path": i["path"], "why": why})

    root = parent["root"] if parent else None
    if parent:
        same_root = [r for r in bus_core.list_requests(project) if r.get("root") == root]
        pair = frozenset({_owner(reg, parent["topic"]), _owner(reg, topic)})
        if pair in reg["pairs"]:
            by_id = {r["req_id"]: r for r in same_root}

            def requester(r):  # 요청자 담당 = 부모 요청 주제의 담당
                p = by_id.get(r.get("parent"))
                return _owner(reg, p["topic"]) if p else r.get("from")
            n = sum(1 for r in same_root if frozenset({requester(r), _owner(reg, r["topic"])}) == pair)
            if n >= reg["limits"]["round_trips"]:
                return None, "왕복 3회 초과"
        key = {(i["kind"], i["sha256"]) for i in ins}
        for r in same_root:
            if (r["topic"] == topic and not bus_core.is_closed(r)
                    and {(i["kind"], i["sha256"]) for i in r.get("inputs", [])} == key):
                return r, None

    req_id = bus_core.new_req_id(project)
    req = {"req_id": req_id, "topic": topic, "from": frm, "parent": parent["req_id"] if parent else None,
           "root": root or req_id, "depth": depth, "goal": goal, "inputs": ins, "needed_by": None,
           "status": None, "attempt": 0, "runs": 0, "resumes": 0, "session_id": None, "task_id": None,
           "waiting_on": [], "answers": None, "result": None, "card": None, "resolution": None,
           "detail": "", "missing": [], "created": bus_core._now(), "history": []}

    t = reg["topics"].get(topic)
    have = {i["kind"] for i in inputs}
    missing = [{"kind": k, "why": "필수 입력 없음"} for k in (t or {}).get("needs", []) if k not in have] + missing
    if missing:
        status = "blocked"
        req["missing"] = missing
        req["detail"] = ", ".join(f"{m.get('path') or m['kind']}: {m['why']}" for m in missing)
    elif t is None or not owner_available(reg, t["owner"], agents, agents_dir):
        status = "unhandled"
        req["detail"] = "받을 에이전트 없음"
        req["card"] = {"question": f"`{topic}` 요청을 받을 에이전트가 없습니다",
                       "options": ["파일을 직접 지정", "이 값 없이 진행(해당 항목 보류)", "취소"]}
    elif topic.startswith("gate."):
        status = "needs_approval"
        req["card"] = {"question": f"{topic[len('gate.'):]} 통과?", "options": ["통과", "보류"]}
    else:
        status = "open"
    bus_core.transition(project, req, status, frm, req["detail"])
    return req, None
