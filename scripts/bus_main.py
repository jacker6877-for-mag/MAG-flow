"""메인 감독 에이전트용 게시판 보조: 계획 읽기, 안 본 사건, 깨우기. 설계 6.2"""
import json
from pathlib import Path

import yaml

import bus_core
import bus_flow

PLAN = "98-Bus/main/plan.yaml"
CLOSED = ("done", "failed", "blocked", "cancelled")


def load_plan(project):
    """메인 장부. 없거나 깨졌거나 맵이 아니면 None (깨졌으면 bus.log에 한 줄)."""
    path = Path(project) / PLAN
    try:
        plan = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, yaml.YAMLError) as e:  # 메인이 쓰는 도중일 수 있다: 이번 tick만 건너뛴다
        bus_flow._log(project, f"plan.yaml 읽기 실패, 깨우기 건너뜀: {e!r}")
        return None
    return plan if isinstance(plan, dict) else None


def pending(project, plan):
    """(events.jsonl 전체 줄 수, events_done 뒤의 줄 중 메인이 볼 사건)."""
    path = bus_core.bus_dir(project) / "events.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    reqs = {r["req_id"]: r for r in bus_core.list_requests(project)}
    out = []
    for line in lines[int(plan.get("events_done") or 0):]:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        root = reqs.get(e.get("root"))
        if not root or root.get("from") != "main" or root["topic"].startswith(("main.", "watch.")):
            continue
        if e["req_id"] == e["root"] and e["to_status"] in CLOSED:
            kind = "closed"
        elif (e["to_status"] == "needs_approval" and e["from_status"] == "running"
              and (reqs.get(e["req_id"], {}).get("card") or {}).get("kind") == "limit"):
            kind = "limit"
        elif root["topic"].startswith("gate.") and e["agent"] == "user":
            kind = "gate"
        else:
            continue
        out.append({**e, "kind": kind})
    return len(lines), out


def wake(project, reg, agents=None, agents_dir=bus_flow.AGENTS_DIR):
    """안 본 사건이 있고 메인이 일하는 중이 아니면 main.step 하나를 올린다. 호출자가 state_lock을 잡고 있어야 한다."""
    plan = load_plan(project)
    if not plan or plan.get("status") not in ("active", "paused"):
        return None
    if any(r["topic"] in ("main.start", "main.step") and not bus_core.is_closed(r)
           for r in bus_core.list_requests(project)):
        return None
    _, events = pending(project, plan)
    if not events:
        return None
    goal = f"계획: {PLAN} | 사건 {len(events)}건: " + "; ".join(f"{e['req_id']} {e['topic']} {e['kind']}" for e in events[:10])
    if len(events) > 10:
        goal += f" 외 {len(events) - 10}건"
    steps = [r for r in bus_core.list_requests(project) if r["topic"] == "main.step"]
    last = max(steps, key=lambda r: (r["created"], r["req_id"]), default=None)
    if last and last["goal"] == goal:  # 같은 사건으로 끝난 step을 tick마다 다시 올리지 않게 (사건이 바뀌면 goal이 달라진다)
        return None
    req, _ = bus_flow._post(project, reg, "main.step", "bus", [], goal,
                            agents=agents, agents_dir=agents_dir)
    return req
