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


def _try_lock(path: Path) -> bool:
    if exclusive_create(path, str(os.getpid())):
        return True
    # shortcut: 두 프로세스가 같은 죽은 잠금을 동시에 회수하면 드물게 둘 다 잡을 수 있다. 실제로 겹치면 원자적 회수로 바꾼다
    if _lock_stale(path):
        try:
            path.unlink(missing_ok=True)  # 잠금 파일은 상태 데이터가 아니라 _trash로 옮기지 않는다
        except PermissionError:
            return False
        return exclusive_create(path, str(os.getpid()))
    return False


def _release(path: Path) -> None:
    try:
        if path.read_text(encoding="utf-8").strip() == str(os.getpid()):
            path.unlink()
    except FileNotFoundError:
        pass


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
    os.replace(tmp, path)


def save(project, req) -> None:
    ensure_dirs(project)
    target = "04-Closed" if is_closed(req) else STATUS_DIR[req["status"]]
    name = f"{req['req_id']}.json"
    _write_json(bus_dir(project) / target / name, req)
    for d in _DIRS:
        if d != target:  # 같은 요청의 이전 위치라서 지워도 데이터 손실이 아니다
            (bus_dir(project) / d / name).unlink(missing_ok=True)
    if target != "02-Claimed":  # claim 잠금을 풀어야 재시도(open 복귀) 때 다시 claim할 수 있다
        (bus_dir(project) / "02-Claimed" / f"{req['req_id']}.lock").unlink(missing_ok=True)


def _newest(paths):
    return max(paths, key=lambda x: x.stat().st_mtime_ns)  # 저장 도중 멈춰 두 곳에 남았으면 새 쪽이 맞다


def load(project, req_id) -> dict:
    found = [x for x in (bus_dir(project) / d / f"{req_id}.json" for d in _DIRS) if x.exists()]
    if not found:
        raise FileNotFoundError(f"요청 없음: {req_id}")
    return json.loads(_newest(found).read_text(encoding="utf-8"))


def list_requests(project) -> list[dict]:
    by_id = {}
    for d in _DIRS:
        for x in (bus_dir(project) / d).glob("*.json"):
            by_id.setdefault(x.stem, []).append(x)
    return [json.loads(_newest(v).read_text(encoding="utf-8")) for _, v in sorted(by_id.items())]


def claim(project, req_id) -> bool:
    lock = bus_dir(project) / "02-Claimed" / f"{req_id}.lock"
    if not exclusive_create(lock, str(os.getpid())):
        return False
    req = load(project, req_id)
    if req["status"] != "open":
        lock.unlink(missing_ok=True)
        return False
    transition(project, req, "claimed", "bus")
    return True


def transition(project, req, to_status, by, detail="", cost_usd=None) -> None:
    from_status = req.get("status")
    at = _now()
    req["status"] = to_status
    entry = {"at": at, "status": to_status, "by": by}
    if detail:
        entry["detail"] = detail
    req.setdefault("history", []).append(entry)
    save(project, req)
    root_id = req.get("root") or req["req_id"]
    if root_id == req["req_id"]:
        runs = req.get("runs", 0)
    else:
        try:
            runs = load(project, root_id).get("runs", 0)
        except FileNotFoundError:
            runs = 0
    ev = {"at": at, "req_id": req["req_id"], "root": root_id, "topic": req.get("topic"), "agent": by,
          "from_status": from_status, "to_status": to_status, "detail": detail, "cost_usd": cost_usd,
          "runs": runs}
    with open(bus_dir(project) / "events.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(ev, ensure_ascii=False) + "\n")


def sha256_file(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
