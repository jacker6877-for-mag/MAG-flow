"""메인 감독 에이전트용 게시판 보조: 계획 읽기, 안 본 사건, 깨우기. 설계 6.2"""
import datetime
import json
import statistics
from pathlib import Path

import yaml

import bus_core
import bus_flow

PLAN = "98-Bus/main/plan.yaml"
CLOSED = ("done", "failed", "blocked", "cancelled")
# 단계 비용에 넣을 root 주제: stage.<단계>는 언제나 포함하고 과거 기록이 절차 주제로 올라온 것을 더한다
STAGE_TOPICS = {"parts_1": ["parts.select"], "interface": ["mech.interface"], "schematic": ["sch.netlist"],
                "mech_detail": ["mech.detail"], "parts_2": ["parts.verify"], "pcb": ["pcb.place"],
                "mech_fit": ["mech.fit"]}


_LOGGED = set()


def load_plan(project):
    """메인 장부. 없거나 깨졌거나 맵이 아니면 None (깨졌으면 bus.log에 한 줄)."""
    path = Path(project) / PLAN
    try:
        plan = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, yaml.YAMLError) as e:  # 메인이 쓰는 도중일 수 있다: 이번 tick만 건너뛴다
        key = (str(path), path.stat().st_mtime_ns if path.exists() else 0)
        if key not in _LOGGED:  # 같은 파일 상태로는 한 번만 (tick마다 찍으면 bus.log가 덮인다)
            _LOGGED.add(key)
            bus_flow._log(project, f"plan.yaml 읽기 실패, 깨우기 건너뜀: {e}")
        return None
    return plan if isinstance(plan, dict) else None


def plan_error(project):
    """plan.yaml이 있는데 YAML로 읽히지 않거나 맵이 아니면 그 까닭(한 줄), 아니면 None. 메인이 쓴 뒤 스스로 확인하는 데 쓴다."""
    path = Path(project) / PLAN
    try:
        plan = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, yaml.YAMLError) as e:
        return "plan.yaml을 읽을 수 없음: " + " ".join(str(e).split())
    return None if isinstance(plan, dict) else "plan.yaml이 맵이 아님"


def pending(project, plan):
    """(events.jsonl의 완성된 줄 수, events_done 뒤의 줄 중 메인이 볼 사건). 사건의 line = 1부터 센 줄 번호."""
    path = bus_core.bus_dir(project) / "events.jsonl"
    # 개행으로 끝난 줄만 센다: 실행기가 쓰는 도중인 마지막 줄을 upto에 넣으면 그 사건을 영영 못 본다
    lines = path.read_text(encoding="utf-8").split("\n")[:-1] if path.exists() else []
    reqs = {r["req_id"]: r for r in bus_core.list_requests(project)}
    out = []
    start = int(plan.get("events_done") or 0)
    for n, line in enumerate(lines[start:], start + 1):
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
              and bus_flow.main_may_continue(reqs.get(e["req_id"], {}).get("card"), root)):
            kind = "limit"
        elif root["topic"].startswith("gate.") and e["agent"] == "user":
            kind = "gate"
        else:
            continue
        out.append({**e, "kind": kind, "line": n})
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
    goal = f"계획: {PLAN} | 사건 {len(events)}건: " + "; ".join(f"{e['req_id']}#{e['line']} {e['topic']} {e['kind']}" for e in events[:10])
    if len(events) > 10:
        goal += f" 외 {len(events) - 10}건"
    steps = [r for r in bus_core.list_requests(project) if r["topic"] == "main.step"]
    last = max(steps, key=lambda r: (r["created"], r["req_id"]), default=None)
    if last and last["goal"] == goal:  # 같은 사건으로 끝난 step을 tick마다 다시 올리지 않게 (줄 번호가 있어 같은 root의 새 사건이면 goal이 달라진다)
        return None
    req, _ = bus_flow._post(project, reg, "main.step", "bus", [], goal,
                            agents=agents, agents_dir=agents_dir)
    return req


def _events(project):
    """events.jsonl의 읽을 수 있는 줄. 파일이 없거나 깨진 줄은 건너뛴다."""
    path = bus_core.bus_dir(project) / "events.jsonl"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict):
            yield e


def _when(x):
    """ISO 문자열이나 datetime → 시각 있는 datetime (시간대 없으면 이 PC 기준)."""
    t = x if isinstance(x, datetime.datetime) else datetime.datetime.fromisoformat(str(x))
    return t.astimezone()


def spent(project, since):
    """since 이후(없으면 전부) 줄의 cost_usd 합. 줄의 cost_usd는 실행 하나의 몫이라 그냥 더한다(bus_flow._run_cost)."""
    t0 = _when(since) if since else None
    total = 0.0
    for e in _events(project):
        try:
            if t0 is None or _when(e["at"]) >= t0:
                total += e.get("cost_usd") or 0
        except (KeyError, ValueError, TypeError):
            continue
    return total


def stage_costs(projects_root, reg):
    """단계 -> 닫힌 root 하나마다의 비용(root 아래 모든 줄의 합) 목록. 합 0인 건은 뺀다."""
    topics = {}
    for st, s in reg["stages"].items():
        if "gate" not in s:
            for t in [f"stage.{st}"] + STAGE_TOPICS.get(st, []):
                topics[t] = st
    out = {st: [] for st in set(topics.values())}
    for d in sorted(Path(projects_root).iterdir()):
        if not (d / "98-Bus").is_dir():
            continue
        roots = {r["req_id"]: topics[r["topic"]] for r in bus_core.list_requests(d)
                 if not r.get("parent") and bus_core.is_closed(r) and r.get("topic") in topics}
        sums = {}
        for e in _events(d):
            if e.get("root") in roots:
                sums[e["root"]] = sums.get(e["root"], 0) + (e.get("cost_usd") or 0)
        for rid, c in sums.items():
            if c > 0:
                out[roots[rid]].append(c)
    return out
