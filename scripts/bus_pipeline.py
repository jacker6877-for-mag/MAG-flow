"""Agent Bus 단계 DAG·산출물·변경 전파 (설계 7.7, 7.8). 상태: 98-Bus/state.json."""
import json
from pathlib import Path

import bus_core
import bus_flow

SPEC_PATH = "00-Spec/spec.yaml"


def _state_path(project) -> Path:
    return bus_core.bus_dir(project) / "state.json"


def load_state(project) -> dict:
    p = _state_path(project)
    state = json.loads(bus_core._retry(lambda: p.read_text(encoding="utf-8"))) if p.exists() else {}
    for k in ("artifacts", "gates", "review"):
        state.setdefault(k, {})
    return state


def _save_state(project, state) -> None:
    """호출자가 state_lock을 잡고 있어야 한다."""
    bus_core.ensure_dirs(project)
    bus_core._write_json(_state_path(project), state)


def save_state(project, state) -> None:
    with bus_core.state_lock(project):
        _save_state(project, state)


def _record_artifact(project, reg, kind, path, by) -> bool:
    """호출자가 state_lock을 잡고 있어야 한다. 해시가 바뀌었으면 True. 바뀐 산출물을 needs로 쓰는 직접 다음 단계만 재검토 표시."""
    base = Path(project).resolve()
    f = (base / path).resolve()
    if Path(path).is_absolute() or not f.is_relative_to(base):
        raise ValueError(f"프로젝트 밖 경로: {path}")
    sha = bus_core.sha256_file(f)  # 파일이 없으면 FileNotFoundError
    state = load_state(project)
    old = state["artifacts"].get(kind)
    changed = old is None or old.get("sha256") != sha
    state["artifacts"][kind] = {"path": Path(path).as_posix(), "sha256": sha, "by": by, "at": bus_core._now()}
    if old is not None and changed:
        stages, marked = reg["stages"], {}
        for stage, s in stages.items():
            if kind in s.get("needs", []):
                marked[stage] = f"{kind} 변경"
                if "gate" in s:  # 입력이 바뀐 게이트는 다시 승인받아야 하고, 게이트 뒤 단계도 재검토 대상이다
                    state["gates"].pop(stage, None)
                    for nxt, t in stages.items():
                        if stage in t.get("needs", []):
                            marked[nxt] = f"{kind} 변경 ({stage} 재승인 필요)"
        state["review"].update(marked)
        _mark_stale(project, reg, marked)  # 이번에 표시한 단계만: 이미 표시된 단계의 재실행 요청은 새 입력으로 돈다
    _save_state(project, state)
    return changed


def _mark_stale(project, reg, stages) -> None:
    """호출자가 state_lock을 잡고 있어야 한다. 재검토 표시된 단계의 열린 root 요청은 바뀌기 전 입력으로 돌고 있다."""
    topics = {_topic(reg, st) for st in stages if st in reg["stages"]}
    for r in bus_core.list_requests(project):
        if r["topic"] in topics and not r.get("parent") and not bus_core.is_closed(r) and not r.get("stale"):
            r["stale"] = True
            bus_core.save(project, r)


def record_artifact(project, reg, kind, path, by) -> bool:
    with bus_core.state_lock(project):
        return _record_artifact(project, reg, kind, path, by)


def provide(project, reg, kind, path) -> bool:
    gives = {g for s in reg["stages"].values() for g in s.get("gives", [])}
    if kind not in gives:  # 단계·게이트 이름, spec, 오타는 산출물이 아니다
        raise ValueError(f"지정할 수 없는 산출물 종류: {kind} (가능: {', '.join(sorted(gives))})")
    return record_artifact(project, reg, kind, path, "user")


def _pass_gate(project, gate) -> None:
    """호출자가 state_lock을 잡고 있어야 한다 (bus_flow.answer 훅)."""
    state = load_state(project)
    state["gates"][gate] = "passed"
    state["review"].pop(gate, None)
    _save_state(project, state)


def pass_gate(project, gate) -> None:
    with bus_core.state_lock(project):
        _pass_gate(project, gate)


def have(state, project, name) -> bool:
    if name == "spec" and (Path(project) / SPEC_PATH).is_file():
        return True
    return name in state["artifacts"] or state["gates"].get(name) == "passed"


def _topic(reg, stage) -> str:
    return f"gate.{stage}" if "gate" in reg["stages"][stage] else f"stage.{stage}"


def _not_ready(project, reg, stage, state, reqs) -> str | None:
    """시작할 수 없는 사유, 시작할 수 있으면 None."""
    s = reg["stages"][stage]
    lack = [n for n in s["needs"] if not have(state, project, n)]
    if lack:
        return f"시작 조건 미충족: {', '.join(lack)}"
    if stage in state["review"]:
        pass  # 재검토 표시된 단계는 산출물이 있어도 다시 실행할 수 있다
    elif "gate" in s:
        if state["gates"].get(stage) == "passed":
            return "이미 통과한 게이트"
    elif all(g in state["artifacts"] for g in s.get("gives", [])):
        return "산출물이 이미 모두 있음"
    topic = _topic(reg, stage)
    if any(r["topic"] == topic and not r.get("parent") and not bus_core.is_closed(r) for r in reqs):
        return "진행 중인 요청 있음"
    return None


def ready_stages(project, reg) -> list[str]:
    state, reqs = load_state(project), bus_core.list_requests(project)
    return [st for st in reg["stages"] if _not_ready(project, reg, st, state, reqs) is None]


def start_stage(project, reg, stage, agents=None, agents_dir=bus_flow.AGENTS_DIR,
                frm="user", goal=None) -> dict:
    if stage not in reg["stages"]:
        raise ValueError(f"없는 단계: {stage}")
    with bus_core.state_lock(project):
        state = load_state(project)
        why = _not_ready(project, reg, stage, state, bus_core.list_requests(project))
        if why:
            raise ValueError(why)
        inputs = [{"kind": n, "path": SPEC_PATH if n == "spec" else state["artifacts"][n]["path"]}
                  for n in reg["stages"][stage]["needs"] if "gate" not in reg["stages"].get(n, {})]
        req, _ = bus_flow._post(project, reg, _topic(reg, stage), frm, inputs, goal or f"단계 {stage}",
                                agents=agents, agents_dir=agents_dir)
        return req


def on_stage_done(project, reg, req, result: dict) -> None:
    """호출자가 state_lock을 잡고 있어야 한다 (bus_flow._finish 훅). gives에 든 종류만 기록한다."""
    stage = req["topic"][len("stage."):]
    s = reg["stages"].get(stage)
    if not s:
        return
    if req.get("stale"):  # 실행 중 입력 산출물이 바뀌었다. review 표시를 남겨 사용자가 다시 돌리게 한다
        bus_flow._log(project, f"{req['req_id']} 입력 변경 후 끝난 실행 — 기록 안 함")
        return
    arts = result.get("artifacts", [])
    if not isinstance(arts, list):
        bus_flow._log(project, f"{req['req_id']} artifacts가 목록이 아님, 빈 목록으로 봄: {arts!r}")
        arts = []
    ok = set()
    for a in arts:
        if not (isinstance(a, dict) and isinstance(a.get("type"), str) and isinstance(a.get("path"), str)):
            bus_flow._log(project, f"{req['req_id']} 산출물 항목 형식 오류, 건너뜀: {a!r}")
            continue
        if a["type"] in s.get("gives", []):
            try:
                _record_artifact(project, reg, a["type"], a["path"], s["owner"])
                ok.add(a["type"])
            except (OSError, ValueError) as e:  # 산출물 하나의 오류로 나머지 기록을 잃지 않는다
                bus_flow._log(project, f"{req['req_id']} 산출물 기록 실패 {a['type']} {a['path']}: {e!r}")
    state = load_state(project)
    if stage not in state["review"]:
        return
    lack = [g for g in s.get("gives", []) if g not in ok]
    if lack:
        bus_flow._log(project, f"{req['req_id']} 산출물 빠짐 {', '.join(lack)} — 재검토 표시 유지")
    else:  # 다시 실행해 모든 산출물을 냈으니 재검토 완료
        del state["review"][stage]
        _save_state(project, state)
