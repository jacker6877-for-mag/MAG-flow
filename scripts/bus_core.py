"""Agent Bus 핵심: 등록부, 요청 저장소, 잠금, claim, 이벤트 로그."""
import contextlib
import ctypes
import datetime
import hashlib
import json
import os
import time
from pathlib import Path

import yaml

SHARED_BUS = Path(__file__).resolve().parent.parent / "shared" / "bus"


def _load(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _load_optional(path: Path) -> dict:
    return (_load(path) or {}) if path.exists() else {}


def load_registry(dir: Path = SHARED_BUS) -> dict:
    dir = Path(dir)
    t = _load(dir / "topics.yaml")
    stages = _load(dir / "pipeline.yaml")["stages"]
    topics = {k: dict(v) for k, v in t["topics"].items()}
    for name, s in stages.items():
        if "gate" in s:
            topics[f"gate.{name}"] = {"owner": "user", "needs": list(s["needs"])}
        else:
            # 게이트 통과는 ready_stages가 판정하므로 needs에서 게이트 단계 이름은 뺀다
            needs = [n for n in s["needs"] if "gate" not in stages.get(n, {})]
            topics[f"stage.{name}"] = {"owner": s["owner"], "needs": needs}
    return {
        "topics": topics,
        "pairs": [frozenset(p) for p in t["pairs"]],
        "limits": t["limits"],
        "groups": t["groups"],
        "artifacts": _load(dir / "artifacts.yaml"),
        "stages": stages,
        "agents": ((_load(dir / "agents.yaml") or {}).get("agents") or {}) if (dir / "agents.yaml").exists() else {},
        # reg["stages"]는 파이프라인 단계가 이미 쓰므로 주제별 진행 단계는 topic_stages
        "topic_stages": _load_optional(dir / "stages.yaml"),
        "watch": _load_optional(dir / "watch.yaml"),
    }


STATUS_DIR = {"open": "01-Open", "claimed": "02-Claimed", "running": "02-Claimed",
              "waiting": "03-Waiting", "needs_approval": "03-Waiting", "unhandled": "03-Waiting",
              "done": "04-Closed", "failed": "04-Closed", "blocked": "04-Closed", "cancelled": "04-Closed"}
TERMINAL = {"done", "failed", "blocked", "cancelled"}
_DIRS = sorted(set(STATUS_DIR.values()))
_held_state_locks = set()


def is_closed(req: dict) -> bool:
    return req["status"] in TERMINAL or (req["status"] == "unhandled" and bool(req.get("resolution")))


def bus_dir(project: Path) -> Path:
    return Path(project) / "98-Bus"


def ensure_dirs(project: Path) -> None:
    for d in _DIRS + ["ids"]:
        (bus_dir(project) / d).mkdir(parents=True, exist_ok=True)


def _now() -> str:
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def report(stage=None, note=None, program=None, project=None, env=os.environ, unknown=False) -> bool:
    """진행 보고 한 줄을 98-Bus/progress.jsonl에 덧붙인다. 어떤 실패도 밖으로 내지 않는다."""
    try:
        project = project or env.get("BUS_PROJECT_DIR")
        if not project:
            return False
        line = {"at": _now(), "req_id": env.get("BUS_REQ_ID"), "topic": env.get("BUS_TOPIC"),
                "agent": env.get("BUS_AGENT"), "stage": stage, "note": note, "program": program, "unknown": unknown}
        if program:
            line["pid"] = os.getpid()
        line = {k: v for k, v in line.items() if v}
        path = bus_dir(project) / "progress.jsonl"
        if not path.parent.is_dir():
            return False
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
        return True
    except Exception:
        return False


def read_progress(project: Path) -> list[dict]:
    """progress.jsonl을 읽는다. 쓰는 도중 깨진 줄은 건너뛴다."""
    path = bus_dir(project) / "progress.jsonl"
    out = []
    if path.exists():
        for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                j = json.loads(ln)
            except ValueError:
                continue
            if isinstance(j, dict):  # 5·[] 같은 줄은 보고가 아니다
                out.append(j)
    return out


def exclusive_create(path: Path, text: str = "") -> bool:
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except (FileExistsError, PermissionError):  # Windows: 삭제 대기 중인 파일은 접근 거부로 실패 → 이미 있는 것으로 본다
        return False
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    return True


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = ctypes.c_void_p
    h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ctypes.get_last_error() == 5  # 접근 거부 = 다른 권한으로 살아 있는 프로세스
    try:
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
        return bool(ok) and code.value == 259  # STILL_ACTIVE
    finally:
        k32.CloseHandle(ctypes.c_void_p(h))


def _lock_stale(path: Path) -> bool:
    try:
        text = path.read_text(encoding="utf-8").strip()
        if text:
            return not pid_alive(int(text))
        return time.time() - path.stat().st_mtime > 10  # 생성 직후 PID를 쓰기 전일 수 있다
    except (FileNotFoundError, PermissionError):
        return False
    except ValueError:
        return True


def _retry(fn):
    """Windows는 다른 프로세스가 열어 둔 파일을 지우거나 교체하지 못한다(PermissionError). 최대 2초 다시 시도한다."""
    deadline = time.monotonic() + 2
    while True:
        try:
            return fn()
        except PermissionError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.02)


def _unlink(path: Path) -> None:
    _retry(lambda: path.unlink(missing_ok=True))  # 잠금·이전 위치 파일만 지운다 (상태 데이터 아님)


def _try_lock(path: Path) -> bool:
    me = str(os.getpid())
    if exclusive_create(path, me):
        return True
    if not _lock_stale(path):
        return False
    # 회수는 .reclaim 배타 생성으로 한 프로세스만 한다. 다른 쪽이 먼저 회수해 새로 잡았으면 재확인에서 걸러진다
    guard = path.with_name(path.name + ".reclaim")
    if not exclusive_create(guard, me):
        if _lock_stale(guard):  # 회수 도중 죽은 프로세스가 남긴 것. 이번 시도는 양보하고 다음 시도에서 회수한다
            # shortcut: 회수자가 회수 도중 죽은 뒤 세 프로세스가 겹치면 여전히 둘 다 잡을 수 있다. 문제가 되면 핸들 기반 OS 잠금(msvcrt.locking/LockFileEx)으로 바꾼다
            _unlink(guard)
        return False
    try:
        if _lock_stale(path):
            _unlink(path)
        return exclusive_create(path, me)
    finally:
        _unlink(guard)


def _release(path: Path) -> None:
    def go():
        try:
            if path.read_text(encoding="utf-8").strip() == str(os.getpid()):
                path.unlink()
        except FileNotFoundError:
            pass
    _retry(go)


def acquire_run_lock(project) -> bool:
    ensure_dirs(project)
    return _try_lock(bus_dir(project) / "bus.lock")


def release_run_lock(project) -> None:
    _release(bus_dir(project) / "bus.lock")


@contextlib.contextmanager
def state_lock(project):
    """상태 변경 잠금. 재진입 불가: 공개 함수 바깥에서 한 번만 잡는다."""
    key = str(Path(project).resolve())
    if key in _held_state_locks:
        raise RuntimeError(f"state_lock 재진입 불가: {project}")
    ensure_dirs(project)
    path = bus_dir(project) / "state.lock"
    deadline = time.monotonic() + 10
    while not _try_lock(path):
        if time.monotonic() > deadline:
            raise TimeoutError(f"state.lock을 10초 안에 잡지 못함: {path}")
        time.sleep(0.05)
    _held_state_locks.add(key)
    try:
        yield
    finally:
        _held_state_locks.discard(key)
        _release(path)


def new_req_id(project) -> str:
    ensure_dirs(project)
    ids = bus_dir(project) / "ids"
    prefix = "R-" + datetime.date.today().strftime("%Y%m%d") + "-"
    n = max((int(x.name[len(prefix):]) for x in ids.glob(prefix + "*")), default=0) + 1
    while not exclusive_create(ids / f"{prefix}{n:04d}"):
        n += 1
    return f"{prefix}{n:04d}"


def _write_json(path: Path, data) -> None:
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        _retry(lambda: os.replace(tmp, path))
    except OSError:
        tmp.unlink(missing_ok=True)
        raise


def save(project, req) -> None:
    """호출자가 state_lock을 잡고 있어야 한다 (이 함수는 잠금을 잡지 않는다)."""
    ensure_dirs(project)
    target = "04-Closed" if is_closed(req) else STATUS_DIR[req["status"]]
    name = f"{req['req_id']}.json"
    _write_json(bus_dir(project) / target / name, req)
    for d in _DIRS:
        if d != target:  # 같은 요청의 이전 위치라서 지워도 데이터 손실이 아니다
            _unlink(bus_dir(project) / d / name)
    if target != "02-Claimed":  # claim 잠금을 풀어야 재시도(open 복귀) 때 다시 claim할 수 있다
        _unlink(bus_dir(project) / "02-Claimed" / f"{req['req_id']}.lock")


def _read_newest(paths):
    """후보 중 가장 새 파일을 읽는다. 읽는 사이 옮겨지거나 지워진 파일은 건너뛴다. 없으면 None."""
    stamped = []
    for x in paths:
        try:
            stamped.append((x.stat().st_mtime_ns, x))
        except FileNotFoundError:
            pass
    for _, x in sorted(stamped, reverse=True):  # 저장 도중 멈춰 두 곳에 남았으면 새 쪽이 맞다
        try:
            return json.loads(_retry(lambda: x.read_text(encoding="utf-8")))
        except FileNotFoundError:
            continue
    return None


def load(project, req_id) -> dict:
    for _ in range(5):  # 다른 프로세스가 폴더를 옮기는 중이면 다시 찾는다
        req = _read_newest([bus_dir(project) / d / f"{req_id}.json" for d in _DIRS])
        if req is not None:
            return req
    raise FileNotFoundError(f"요청 없음: {req_id}")


def list_requests(project) -> list[dict]:
    """state_lock 없이 부르면 그 순간의 스냅샷이다. 옮겨지는 중인 요청은 빠질 수 있다."""
    by_id = {}
    for d in _DIRS:
        for x in (bus_dir(project) / d).glob("*.json"):
            by_id.setdefault(x.stem, []).append(x)
    out = (_read_newest(v) for _, v in sorted(by_id.items()))
    return [r for r in out if r is not None]


def claim(project, req_id) -> bool:
    """호출자가 state_lock을 잡고 있어야 한다. claim 자체의 배타성은 .lock의 O_EXCL 생성이 보장한다."""
    lock = bus_dir(project) / "02-Claimed" / f"{req_id}.lock"
    if not exclusive_create(lock, str(os.getpid())):
        return False
    try:
        req = load(project, req_id)
        if req["status"] == "open":
            transition(project, req, "claimed", "bus")
            return True
    except BaseException:
        _unlink(lock)  # 실패한 claim의 잠금이 남으면 이 요청은 영영 claim되지 않는다
        raise
    _unlink(lock)
    return False


def transition(project, req, to_status, by, detail="", cost_usd=None) -> None:
    """호출자가 state_lock을 잡고 있어야 한다. events의 runs = 같은 root 아래 모든 요청의 runs 합."""
    from_status = req.get("status")
    at = _now()
    if (to_status in ("blocked", "failed") and from_status != to_status
            and req.get("from") == "user" and not req.get("parent")):
        # 설계 7.1 "요청자가 user면 승인 카드": 닫힌 요청이라 답은 "확인"(카드 내림)뿐이다
        req["card"] = {"question": f"`{req.get('topic')}` {to_status}: {detail or req.get('detail') or '-'}",
                       "options": ["확인"], "kind": "closed"}
    req["status"] = to_status
    entry = {"at": at, "status": to_status, "by": by}
    if detail:
        entry["detail"] = detail
    req.setdefault("history", []).append(entry)
    save(project, req)
    root_id = req.get("root") or req["req_id"]
    runs = sum(r.get("runs", 0) for r in list_requests(project) if (r.get("root") or r["req_id"]) == root_id)
    ev = {"at": at, "req_id": req["req_id"], "root": root_id, "topic": req.get("topic"), "agent": by,
          "from_status": from_status, "to_status": to_status, "detail": detail, "cost_usd": cost_usd,
          "runs": runs}
    with open(bus_dir(project) / "events.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(ev, ensure_ascii=False) + "\n")


def sha256_file(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
