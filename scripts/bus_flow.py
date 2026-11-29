"""Agent Bus 흐름: 요청 올리기와 상한 판정, 배정 루프 (설계 6.2, 6.3, 7.1~7.6)."""
import datetime
import json
import shutil
import stat
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import bus_core

REPO = Path(__file__).resolve().parent.parent
AGENTS_DIR = REPO / ".claude" / "agents"
_SCHEMA = json.loads((REPO / "schemas" / "agent-result.schema.json").read_text(encoding="utf-8"))
RESULT_REQUIRED = _SCHEMA["required"]
RESULT_STATUS = set(_SCHEMA["properties"]["status"]["enum"])
LIMIT_QUESTION = {"왕복 3회 초과": "왕복 3회 초과, 충돌 우선순위로 판단 필요", "깊이 초과": "깊이 초과, 사용자 판단"}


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


# ---- 실행기 (Launcher = Callable[[Path, dict, str], Popen]) ----

def claude_launcher(project, req, message) -> subprocess.Popen:
    exe = shutil.which("claude") or "claude"  # Windows: claude.cmd는 전체 경로로 줘야 CreateProcess가 찾는다
    if req["resumes"] == 0 and not req.get("answers"):
        head = ["--agent", _owner(bus_core.load_registry(), req["topic"]), "--session-id", req["session_id"]]
    else:
        head = ["--resume", req["session_id"]]
    cmd = [exe, "-p", *head, "--output-format", "json", "--permission-mode", "acceptEdits", message]
    return subprocess.Popen(cmd, cwd=REPO, stdout=subprocess.PIPE)


def fake_launcher(project, req, message) -> subprocess.Popen:
    with open(bus_core.bus_dir(project) / "fake_messages.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"req_id": req["req_id"], "task_id": req["task_id"], "message": message},
                           ensure_ascii=False) + "\n")
    cmd = [sys.executable, str(Path(__file__).resolve().parent / "fake_agent.py"),
           str(project), req["req_id"], req["task_id"]]
    return subprocess.Popen(cmd, stdout=subprocess.PIPE)


def _log(project, msg) -> None:
    at = datetime.datetime.now().isoformat(timespec="seconds")
    with open(bus_core.bus_dir(project) / "bus.log", "a", encoding="utf-8") as f:
        f.write(f"{at} {msg}\n")


def _start_reader(proc) -> None:
    """stdout을 읽지 않으면 파이프가 차서 자식이 멈춘다. 끝날 때까지 따로 읽어 proc.bus_out에 둔다."""
    proc.bus_out = b""
    if getattr(proc, "stdout", None) is not None:
        def read():
            with proc.stdout:
                proc.bus_out = proc.stdout.read()
        proc.bus_reader = threading.Thread(target=read, daemon=True)
        proc.bus_reader.start()


def _cost(proc):
    t = getattr(proc, "bus_reader", None)
    if t:
        t.join(5)
    try:
        return float(json.loads(getattr(proc, "bus_out", b"") or b"{}").get("total_cost_usd"))
    except (ValueError, TypeError, AttributeError):
        return None


# ---- 결과 판정 (설계 7.1, 7.5) ----

def _is_str(x):
    return isinstance(x, str)


def _request_ok(x):
    return (isinstance(x, dict) and _is_str(x.get("topic")) and _is_str(x.get("goal"))
            and isinstance(x.get("inputs"), list)
            and all(isinstance(i, dict) and _is_str(i.get("kind")) and _is_str(i.get("path")) for i in x["inputs"]))


def _check_result(project, reg, req, owner):
    """반환: (결과 dict, None) 또는 (None, 실패 사유)."""
    path = Path(project) / "99-Agent" / f"{req['task_id']}.json"
    if not path.exists():
        return None, "결과 JSON 없음"
    try:
        res = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:  # JSON 깨짐, UTF-8 아님
        return None, f"결과 JSON 오류: {e}"
    except OSError as e:
        return None, f"결과 JSON 오류: 읽기 실패 ({e})"
    if not isinstance(res, dict):
        return None, "결과 JSON 오류: 객체 아님"
    lack = [k for k in RESULT_REQUIRED if k not in res]
    if lack:
        return None, f"결과 JSON 오류: 필수 필드 없음 ({', '.join(lack)})"
    st = res["status"]
    if not _is_str(st) or st not in RESULT_STATUS or st == "running":  # 끝난 실행이 running이면 미완성이다
        return None, f"결과 JSON 오류: status {st!r}"
    arts = res.get("artifacts", [])
    if not isinstance(arts, list) or not all(isinstance(a, dict) and _is_str(a.get("path")) for a in arts):
        return None, "결과 JSON 오류: artifacts 형식"
    for a in arts:
        writer = reg["artifacts"].get(Path(a["path"]).name, {}).get("writer")
        if writer and writer != owner:
            return None, f"쓰기 담당 아님: {a['path']}"
    rq = res.get("requests", [])
    if not isinstance(rq, list) or not all(_request_ok(x) for x in rq):
        return None, "결과 JSON 오류: requests 형식"
    if st == "waiting" and not rq:
        return None, "결과 JSON 오류: waiting인데 requests 없음"
    if st == "needs_approval":
        ap = res.get("approvals")
        first = ap[0] if isinstance(ap, list) and ap else None
        if not (isinstance(first, dict) and _is_str(first.get("question")) and isinstance(first.get("options"), list)
                and all(_is_str(o) for o in first["options"])):
            return None, "결과 JSON 오류: approvals 형식"
    return res, None


def _reopen(project, req, detail, cost=None):
    req["attempt"] = req.get("attempt", 0) + 1
    if not req.get("resumes") and not req.get("answers"):
        req["session_id"] = None  # 첫 실행 세션을 다시 --session-id로 쓰면 이미 있는 id라 실패한다. 새로 시작한다
    bus_core.transition(project, req, "open", "bus", detail, cost)


def _fail(project, reg, req, detail, cost=None):
    req["detail"] = detail
    if req.get("attempt", 0) < reg["limits"]["attempt"] - 1:
        _reopen(project, req, f"재시도: {detail}", cost)
    else:
        bus_core.transition(project, req, "failed", "bus", detail, cost)


def _finish(project, reg, rid, cost, agents, agents_dir):
    """호출자가 state_lock을 잡고 있어야 한다."""
    req = bus_core.load(project, rid)
    if req["status"] != "running":  # 실행 중 취소됨
        return
    owner = _owner(reg, req["topic"])
    res, err = _check_result(project, reg, req, owner)
    if err or res["status"] == "failed":
        return _fail(project, reg, req, err or res.get("summary") or "실패", cost)
    st = res["status"]
    req["result"] = f"99-Agent/{req['task_id']}.json"
    req["detail"] = res.get("summary") or ""
    if st == "blocked":
        req["missing"] = res.get("missing") if isinstance(res.get("missing"), list) else []
    elif st == "needs_approval":
        a = res["approvals"][0]
        req["card"] = {"question": a["question"], "options": a["options"]}
    elif st == "waiting":
        req["waiting_on"], ancestors, r = [], set(), req
        while r:
            ancestors.add(r["req_id"])
            r = bus_core.load(project, r["parent"]) if r.get("parent") else None
        for item in res["requests"]:
            child, why = _post(project, reg, item["topic"], owner, item["inputs"], item["goal"],
                               parent=req, agents=agents, agents_dir=agents_dir)
            if child is not None and child["req_id"] in ancestors:  # 자신·상위 요청을 기다리면 영영 안 끝난다
                child, why = None, f"순환: 상위 요청 {child['req_id']}을 다시 요청함, 사용자 판단 필요"
            if child is None:
                req["card"] = {"question": LIMIT_QUESTION.get(why, why), "options": ["계속", "취소"], "kind": "limit"}
                return bus_core.transition(project, req, "needs_approval", "bus", why, cost)
            if child["req_id"] not in req["waiting_on"]:
                req["waiting_on"].append(child["req_id"])
    bus_core.transition(project, req, st, owner, req["detail"], cost)


# ---- 배정 루프 ----

def _handle_finished(project, reg, procs, agents, agents_dir):
    for rid, proc in list(procs.items()):
        if proc.poll() is None:
            continue
        cost = _cost(proc)
        try:
            with bus_core.state_lock(project):
                _finish(project, reg, rid, cost, agents, agents_dir)
            del procs[rid]
            continue
        except Exception as e:  # 요청 하나의 오류로 루프가 죽으면 안 된다
            _log(project, f"{rid} 결과 처리 오류: {e!r}")
            err = e
        try:
            with bus_core.state_lock(project):
                req = bus_core.load(project, rid)
                if req["status"] == "running":
                    _fail(project, reg, req, f"결과 처리 오류: {err}", cost)
            del procs[rid]
        except Exception as e:  # 기록도 못 하면 procs에 남겨 다음 tick에 다시 처리한다
            _log(project, f"{rid} 실패 기록도 못 함, 다음 tick에 다시: {e!r}")


def _handle_cancelled(project, procs):
    """잠금 없이 한다: taskkill을 기다리는 동안 state_lock을 잡지 않는다."""
    for rid, proc in list(procs.items()):
        try:
            if bus_core.load(project, rid)["status"] != "cancelled":
                continue
            if proc.poll() is None:  # 그 사이 끝나 "찾을 수 없음"이 나와도 무시한다 (check 안 함)
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
            del procs[rid]
        except Exception as e:
            _log(project, f"{rid} 취소 처리 오류: {e!r}")


def _resume_parents(project):
    """호출자가 state_lock을 잡고 있어야 한다."""
    by_id = {r["req_id"]: r for r in bus_core.list_requests(project)}
    for req in by_id.values():
        if req["status"] != "waiting":  # cancelled 부모는 여기서 걸러진다
            continue
        if all(c in by_id and bus_core.is_closed(by_id[c]) for c in req.get("waiting_on", [])):
            try:
                req["resumes"] = req.get("resumes", 0) + 1
                bus_core.transition(project, req, "open", "bus", "하위 요청 완료")
            except Exception as e:
                _log(project, f"{req['req_id']} 재개 오류: {e!r}")


def _message(project, req):
    rid, tid = req["req_id"], req["task_id"]
    if not req.get("answers") and not req.get("resumes"):
        return (f"요청 파일: 98-Bus/02-Claimed/{rid}.json\ntask_id: {tid}\n"
                f"결과를 99-Agent/{tid}.json 에 schemas/agent-result.schema.json 형식으로 쓴다. "
                "다른 담당의 값이 필요하면 requests[]에 적고 status: waiting 으로 끝낸다.")
    if req.get("answers"):
        msg = f"사용자 답: {', '.join(req['answers'])}"
    else:
        lines = []
        for c in req.get("waiting_on", []):
            ch = bus_core.load(project, c)
            lines.append(f"{c} {ch['topic']} {ch['status']} {ch.get('result') or '-'}")
        msg = "하위 요청 결과:\n" + "\n".join(lines)
    return msg + f"\ntask_id: {tid}\n결과를 99-Agent/{tid}.json 에 쓴다."  # 재개마다 task_id가 바뀌므로 알려 준다


def _input_problem(project, req):
    """반환: (missing 목록, detail) 또는 None."""
    missing, changed = [], False
    for i in req.get("inputs", []):
        if i.get("sha256") is None:
            continue
        try:
            changed |= bus_core.sha256_file(Path(project) / i["path"]) != i["sha256"]
        except FileNotFoundError:
            missing.append({"kind": i["kind"], "path": i["path"], "why": "파일 없음"})
        except OSError:
            missing.append({"kind": i["kind"], "path": i["path"], "why": "읽기 실패"})
    if missing:
        return missing, ", ".join(f"{m['path']}: {m['why']}" for m in missing)
    return ([], "입력이 바뀜, 다시 요청 필요") if changed else None


def _launch_one(project, reg, launcher, req, procs):
    """호출자가 state_lock을 잡고 있어야 한다. 실행했으면 True."""
    rid = req["req_id"]
    bad = _input_problem(project, req)
    if bad:
        req["missing"], req["detail"] = bad
        bus_core.transition(project, req, "blocked", "bus", req["detail"])
        return False
    if not bus_core.claim(project, rid):
        return False
    req = bus_core.load(project, rid)
    req["session_id"] = req.get("session_id") or str(uuid.uuid4())
    req["runs"] = req.get("runs", 0) + 1
    req["task_id"] = f"{rid}.{req['runs']}"
    msg = _message(project, req)
    bus_core.transition(project, req, "running", "bus")
    try:
        proc = launcher(project, req, msg)
    except Exception as e:
        _fail(project, reg, req, f"실행 실패: {e}")
        return False
    _start_reader(proc)
    procs[rid] = proc
    if req.get("answers"):
        req["answers"] = None
        bus_core.save(project, req)
    return True


def _launch_ready(project, reg, launcher, procs):
    """호출자가 state_lock을 잡고 있어야 한다. 에이전트별·도구 묶음별 동시 실행 1개."""
    reqs = bus_core.list_requests(project)
    busy = {_owner(reg, r["topic"]) for r in reqs if r["status"] in ("claimed", "running")}
    for req in sorted((r for r in reqs if r["status"] == "open"), key=lambda r: r["req_id"]):
        owner = _owner(reg, req["topic"])
        blocked = busy | {a for g in reg["groups"].values() if busy & set(g) for a in g}
        try:
            if owner in blocked:
                continue
            if _launch_one(project, reg, launcher, req, procs):
                busy.add(owner)
        except Exception as e:
            _log(project, f"{req['req_id']} 실행 준비 오류: {e!r}")


def tick(project, reg, launcher, agents=None, procs=None, agents_dir: Path = AGENTS_DIR) -> dict:
    """한 번 돈다: 끝난 실행 처리 → 취소 → 부모 재개 → 새 실행. state_lock은 기록하는 동안만 잡는다."""
    project = Path(project)
    procs = {} if procs is None else procs
    _handle_finished(project, reg, procs, agents, agents_dir)
    _handle_cancelled(project, procs)
    try:
        with bus_core.state_lock(project):
            _resume_parents(project)
            _launch_ready(project, reg, launcher, procs)
    except Exception as e:  # 잠금을 못 잡으면 다음 tick에 다시
        _log(project, f"tick 오류: {e!r}")
    return procs


def run_until_idle(project, reg, launcher, agents=None, agents_dir: Path = AGENTS_DIR, timeout=60) -> None:
    deadline = time.monotonic() + timeout
    procs = {}
    while True:
        procs = tick(project, reg, launcher, agents, procs, agents_dir)
        if not procs and not any(r["status"] == "open" for r in bus_core.list_requests(project)):
            return
        if time.monotonic() > deadline:
            raise TimeoutError(f"{timeout}초 안에 끝나지 않음: 실행 중 {sorted(procs)}")
        time.sleep(0.05)


# ---- 복구·취소·답 ----

def recover(project) -> int:
    """02-Claimed에 남은 claimed/running 요청(실행 프로세스 없음)을 open으로 되돌린다 (설계 7.4)."""
    with bus_core.state_lock(project):
        stuck = [r for r in bus_core.list_requests(project) if r["status"] in ("claimed", "running")]
        for req in stuck:
            _reopen(project, req, "재시작 복구")
    return len(stuck)


def cancel_root(project, root) -> int:
    with bus_core.state_lock(project):
        todo = [r for r in bus_core.list_requests(project)
                if (r.get("root") or r["req_id"]) == root and not bus_core.is_closed(r)]
        for req in todo:
            bus_core.transition(project, req, "cancelled", "user", "root 취소")
    return len(todo)


def answer(project, req_id, choices: list[str], file: str | None = None) -> dict:
    with bus_core.state_lock(project):
        req = bus_core.load(project, req_id)
        card = req.get("card") or {}
        if req["status"] not in ("needs_approval", "unhandled") or bus_core.is_closed(req):
            raise ValueError(f"답할 카드 없음: {req_id} ({req['status']})")
        if not choices or any(c not in card.get("options", []) for c in choices):
            raise ValueError(f"선택지에 없음: {choices} (선택지: {card.get('options')})")
        if req["topic"].startswith("gate."):
            if "통과" in choices:  # state 반영은 Task 5
                bus_core.transition(project, req, "done", "user", "통과")
        elif req["status"] == "unhandled":
            c = choices[0]
            if c == "파일을 직접 지정":
                if not file:
                    raise ValueError("파일을 직접 지정하려면 file이 필요합니다")
                req["result"] = file
                bus_core.transition(project, req, "done", "user", f"파일 지정: {file}")
            elif c == "취소":
                bus_core.transition(project, req, "cancelled", "user", "취소")
            else:
                req["resolution"] = "skip"
                bus_core.transition(project, req, "unhandled", "user", "이 값 없이 진행")
        elif card.get("kind") == "limit" and "취소" in choices:
            bus_core.transition(project, req, "cancelled", "user", "취소")
        else:
            req["answers"] = list(choices)
            bus_core.transition(project, req, "open", "user", f"사용자 답: {', '.join(choices)}")
        return req
