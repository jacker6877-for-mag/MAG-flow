"""감시·성능 측정. 명령: run [--projects-root 경로] [--once], stats [--projects-root 경로], tail <req_id> --project-dir 경로 [--last N]. 모델을 부르지 않는다."""
import argparse
import functools
import json
import re
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bus_core  # noqa: E402
import bus_flow  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
WEBHOOK_CFG = REPO / "shared" / "bus" / "watch.local.json"  # {"discord_webhook": "..."} — git 제외, 주소는 출력·기록하지 않는다


def _t(s):
    return datetime.fromisoformat(s)


def read_events(project) -> list[dict]:
    """events.jsonl을 읽는다. 쓰는 도중 깨진 줄은 건너뛴다."""
    path = bus_core.bus_dir(project) / "events.jsonl"
    out = []
    if path.exists():
        for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                j = json.loads(ln)
            except ValueError:
                continue
            if isinstance(j, dict):  # 5·[] 같은 줄은 사건이 아니다
                out.append(j)
    return out


def running_spans(events, req_id) -> list[tuple[datetime, datetime | None]]:
    """running으로 전이한 때부터 다음 전이까지. 끝나지 않았으면 끝이 None."""
    evs = sorted((e for e in events if e.get("req_id") == req_id), key=lambda e: e["at"])
    spans, start = [], None
    for e in evs:
        if start is not None:
            spans.append((start, _t(e["at"])))
            start = None
        if e.get("to_status") == "running":
            start = _t(e["at"])
    if start is not None:
        spans.append((start, None))
    return spans


def _overlap(a, b, spans, now):
    return sum(max((min(b, e or now) - max(a, s)).total_seconds(), 0) for s, e in spans)


def stage_secs(progress, spans, now) -> dict[str, float]:
    """단계별 소요(초). running 구간과 겹치는 부분만 세고, 같은 단계는 합친다."""
    marks = sorted(((_t(p["at"]), p["stage"]) for p in progress if p.get("stage")))
    out: dict[str, float] = {}
    for i, (t, stage) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else now
        out[stage] = out.get(stage, 0.0) + _overlap(t, end, spans, now)
    return out


def history(projects_root) -> dict:
    """닫힌 요청의 소요 기록. 주제 소요는 running 구간의 합."""
    h = {"stage": {}, "topic": {}, "cost": {}}
    now = datetime.now().astimezone()
    for pdir in sorted(Path(projects_root).glob("*")):
        if not (pdir / "98-Bus").is_dir():
            continue
        events, progress = read_events(pdir), bus_core.read_progress(pdir)
        for req in bus_core.list_requests(pdir):
            if not bus_core.is_closed(req):
                continue
            rid, topic = req["req_id"], req.get("topic")
            # 닫힌 요청의 끝나지 않은 구간은 실제 끝을 모르므로 합계에서 뺀다(now까지 세면 중앙값이 부풀어 오른다)
            spans = [(a, b) for a, b in running_spans(events, rid) if b is not None]
            if not spans:
                continue
            h["topic"].setdefault(topic, []).append(sum((e - s).total_seconds() for s, e in spans))
            for st, secs in stage_secs([p for p in progress if p.get("req_id") == rid], spans, now).items():
                h["stage"].setdefault((topic, st), []).append(secs)
            costs = [e["cost_usd"] for e in events if e.get("req_id") == rid and e.get("cost_usd")]
            if costs:
                h["cost"].setdefault(topic, []).append(sum(costs))
    return h


def estimate(topic, progress, spans, hist, stages, cfg, now) -> dict:
    ids = [s["id"] for s in stages]
    names = {s["id"]: s["name"] for s in stages}
    reported = [p for p in sorted(progress, key=lambda p: p["at"]) if p.get("stage")]
    cur = reported[-1]["stage"] if reported else None
    reached = max((ids.index(p["stage"]) for p in reported if p["stage"] in ids), default=-1)
    secs = stage_secs(progress, spans, now)
    elapsed = sum(((e or now) - b).total_seconds() for b, e in spans)
    out = {"stage": cur, "stage_name": names.get(cur, cur), "stage_no": reached + 1, "stage_total": len(ids),
           "note": next((p["note"] for p in reversed(reported) if p.get("note")), None) if reported else None,
           "elapsed": elapsed, "stage_elapsed": secs.get(cur, 0.0) if cur else 0.0, "pct": None, "eta": None}
    n = cfg["min_samples"]
    meds = [median(hist["stage"][(topic, i)]) if len(hist["stage"].get((topic, i), [])) >= n else None for i in ids]
    if ids and None not in meds and reached >= 0 and sum(meds) > 0:  # 중앙값이 모두 0이면 비율을 낼 수 없다
        # 진행률이 뒤로 가지 않도록 가장 뒤에 도달한 단계를 기준으로 한다
        k = reached
        done = sum(meds[:k]) + min(secs.get(ids[k], 0.0), meds[k])
        out["pct"] = round(100 * done / sum(meds))
        out["eta"] = max(meds[k] - secs.get(ids[k], 0.0), 0) + sum(meds[k + 1:])
    elif len(hist["topic"].get(topic, [])) >= n:
        out["eta"] = max(median(hist["topic"][topic]) - elapsed, 0)
    return out


def _fmt(sec):
    return f"{sec / 60:.1f}분"


def stats(root, out=print) -> None:
    h = history(root)
    out(f"{'주제 / 단계':<28}{'건수':>5}{'중앙값':>9}{'최댓값':>9}{'비용 중앙값':>12}")
    for topic in sorted(h["topic"]):
        v = h["topic"][topic]
        c = h["cost"].get(topic)
        out(f"{topic:<28}{len(v):>5}{_fmt(median(v)):>9}{_fmt(max(v)):>9}{('$%.2f' % median(c)) if c else '-':>12}")
        for (t, st), sv in sorted(h["stage"].items()):
            if t == topic:
                out(f"  {st:<26}{len(sv):>5}{_fmt(median(sv)):>9}{_fmt(max(sv)):>9}{'':>12}")


def session_mtime(project_root, claude_home, session_id) -> float | None:
    """세션 기록(<세션>.jsonl, <세션>/subagents/*.jsonl) 중 가장 최근 수정 시각. dashboard/data.py session_index와 같은 규칙."""
    if not session_id:
        return None
    prefix = re.sub(r"[^A-Za-z0-9]", "-", str(Path(project_root)))
    best = None
    try:
        dirs = [d for d in (Path(claude_home) / "projects").iterdir() if d.name.startswith(prefix)]
    except OSError:
        return None
    for d in dirs:
        for f in [d / f"{session_id}.jsonl", *(d / session_id).rglob("*.jsonl")]:
            try:
                m = f.stat().st_mtime
            except OSError:
                continue
            best = m if best is None else max(best, m)
    return best


def _call_arg(name, inp) -> str:
    inp = inp if isinstance(inp, dict) else {}
    v = next((inp[k] for k in ("command", "file_path", "path", "pattern", "url", "query", "description") if inp.get(k)),
             json.dumps(inp, ensure_ascii=False))
    return " ".join(str(v).split())[:120]


def tail(project, req_id, last=40, claude_home=None, out=print) -> int:
    """그 요청의 세션 기록(<세션>.jsonl 한 파일)에서 최근 도구 호출 한 줄씩 + 같은 명령 반복 요약. 출력 200줄 이하 (설계 4.6)."""
    try:
        sid = bus_core.load(project, req_id).get("session_id")
    except FileNotFoundError:
        out(f"요청 없음: {req_id}")
        return 1
    prefix = re.sub(r"[^A-Za-z0-9]", "-", str(Path(project).absolute().parent.parent))
    try:  # 세션 ID는 파일 이름이 된다: 경로 문자가 든 값은 읽지 않는다
        files = [d / f"{sid}.jsonl" for d in (Path(claude_home or Path.home() / ".claude") / "projects").iterdir()
                 if d.name.startswith(prefix)] if sid and re.fullmatch(r"[\w-]+", str(sid)) else []
    except OSError:
        files = []
    path = next((f for f in files if f.is_file()), None)
    if path is None:
        out("세션 기록 없음")
        return 0
    calls, order = {}, []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                j = json.loads(line)
                at = _t(j["timestamp"].replace("Z", "+00:00"))
                blocks = j["message"]["content"]
                for b in blocks if isinstance(blocks, list) else []:
                    if b.get("type") == "tool_use":
                        calls[b["id"]] = {"at": at, "name": b["name"], "arg": _call_arg(b["name"], b.get("input")), "end": None}
                        order.append(b["id"])
                    elif b.get("type") == "tool_result" and b.get("tool_use_id") in calls:
                        calls[b["tool_use_id"]].update(end=at, err=bool(b.get("is_error")))
            except (ValueError, KeyError, TypeError, AttributeError):  # 쓰는 도중인 마지막 줄 등
                continue
    rows, count = [], {}
    for cid in order[-max(1, min(last, 150)):]:
        c = calls[cid]
        secs = f"{(c['end'] - c['at']).total_seconds():.0f}s {'error' if c['err'] else 'ok'}" if c["end"] else "- 미완"
        rows.append(f"{c['at'].astimezone():%H:%M:%S} {c['name']} {c['arg']} {secs}")
        count[(c["name"], c["arg"])] = count.get((c["name"], c["arg"]), 0) + 1
    for line in rows:
        out(line)
    for (name, arg), n in sorted(count.items(), key=lambda kv: -kv[1])[:20]:
        if n >= 3:
            out(f"같은 명령 반복: {name} {arg} ×{n}")
    return 0


def detect(est, hist, topic, cfg, last_activity_age, program_alive, is_codex, is_watch) -> list[str]:
    """지연 규칙 (설계 4.4). 기록이 min_samples 미만이면 시간 규칙은 판정하지 않는다."""
    out, n = [], cfg["min_samples"]
    st = hist["stage"].get((topic, est["stage"]), [])
    if not is_watch and est["stage"] and len(st) >= n and est["stage_elapsed"] > max(median(st) * cfg["stage_factor"], max(st)):
        out.append("stage_over")
    tp = hist["topic"].get(topic, [])
    if not is_watch and len(tp) >= n and est["elapsed"] > median(tp) * cfg["request_factor"]:
        out.append("request_over")
    # Codex는 Claude 세션 기록이 없어 무응답을 알 수 없다 (설계 4.1)
    if not is_codex and last_activity_age is not None and last_activity_age > cfg["silent_secs"] and not program_alive:
        out.append("silent")
    return out


def _programs(progress, now, cfg) -> list[dict]:
    """외부 프로그램(pid별 마지막 보고). "끝"을 보고했으면 빼고, 죽은 지 silent_secs 지난 것도 뺀다."""
    by_pid = {}
    for p in progress:
        if p.get("program") and p.get("pid"):
            by_pid.setdefault(p["pid"], []).append(p)
    out = []
    for pid, lines in by_pid.items():
        last = lines[-1]
        alive = bus_core.pid_alive(pid)
        if last.get("note") == "끝" or (not alive and (now - _t(last["at"])).total_seconds() > cfg["silent_secs"]):
            continue
        out.append({"program": last["program"], "pid": pid, "req_id": last.get("req_id"), "note": last.get("note"),
                    "elapsed": (now - _t(lines[0]["at"])).total_seconds(), "alive": alive})
    return out


def _runner_alive(project) -> bool:
    try:
        return bus_core.pid_alive(int((bus_core.bus_dir(project) / "bus.lock").read_text(encoding="utf-8").strip()))
    except (OSError, ValueError):
        return False


def snapshot(project, reg, hist, now, claude_home) -> dict:
    """status.json 내용 (설계 4.8)."""
    project, cfg = Path(project), reg["watch"]
    events, progress = read_events(project), bus_core.read_progress(project)
    reqs = bus_core.list_requests(project)
    programs = _programs(progress, now, cfg)
    out, table = [], {}
    for r in reqs:
        if r["status"] not in ("running", "claimed"):
            continue
        rid, topic = r["req_id"], r["topic"]
        owner = reg["topics"].get(topic, {}).get("owner")
        prog = [p for p in progress if p.get("req_id") == rid and not p.get("program")]
        spans = running_spans(events, rid)
        stages = reg["topic_stages"].get(topic, [])
        est = estimate(topic, prog, spans, hist, stages, cfg, now)
        secs = stage_secs(prog, spans, now)  # 대시보드 단계표: 이번 소요와 평소(중앙값, 기록 부족이면 None)
        table[rid] = [{"stage": s["id"], "name": s["name"], "secs": secs.get(s["id"], 0.0),
                       "median": median(hist["stage"][(topic, s["id"])])
                       if len(hist["stage"].get((topic, s["id"]), [])) >= cfg["min_samples"] else None} for s in stages]
        # 마지막 활동: 세션 기록 수정, 단계 보고, 이번 실행 시작 중 가장 늦은 것
        times = [_t(p["at"]) for p in prog] + [s for s, _ in spans[-1:]]
        m = session_mtime(project.parent.parent, claude_home, r.get("session_id"))  # 실행기는 <주 체크아웃>에서 돈다
        if m is not None:
            times.append(datetime.fromtimestamp(m).astimezone())
        last = max(times, default=None)
        alive = any(g["alive"] for g in programs if g["req_id"] == rid)
        delayed = detect(est, hist, topic, cfg, (now - last).total_seconds() if last else None, alive,
                         owner == "codex", topic.startswith("watch."))  # watch.* 는 담당이 main이어도 감시 요청이다
        out.append({"req_id": rid, "agent": owner, "topic": topic, **est, "delayed": delayed,
                    "last_activity": last.isoformat() if last else None})
    watch_off = any(r["status"] == "open" and r["topic"].startswith("watch.") and r.get("history")
                    and (now - _t(r["history"][-1]["at"])).total_seconds() > 60 for r in reqs)
    return {"at": now.isoformat(timespec="seconds"), "runner_off": bool(out) and not _runner_alive(project),
            "watch_off": watch_off, "requests": out, "programs": programs,
            "stage_table": table}


def _log(root, msg) -> None:
    d = Path(root) / "_watch"
    d.mkdir(exist_ok=True)
    with open(d / "watch.log", "a", encoding="utf-8") as f:
        f.write(f"{datetime.now().isoformat(timespec='seconds')} {msg}\n")


def notify(text, url=None, root=None) -> bool:
    """디스코드 웹훅으로 한 줄 보낸다(단방향). 주소가 없으면 False(오류 아님). 실패는 주소 없이 watch.log에 남기고 False."""
    if url is None:
        try:
            url = json.loads(WEBHOOK_CFG.read_text(encoding="utf-8")).get("discord_webhook")
        except (OSError, ValueError, AttributeError):
            url = None
    if not url:
        return False
    try:
        req = urllib.request.Request(url, data=json.dumps({"content": text}).encode("utf-8"), method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": "hw-agent-watch"})
        with urllib.request.urlopen(req, timeout=5):
            return True
    except Exception as e:  # 느린 웹훅·네트워크 오류가 감시 주기를 막으면 안 된다. 예외 글에 주소가 있을 수 있어 종류만 적는다
        _log(root or REPO / "projects", f"알림 보내기 실패: {type(e).__name__} {getattr(e, 'code', '')}".rstrip())
        return False


def _cap(text) -> str:
    return text if len(text) <= 1900 else text[:1899] + "…"  # 디스코드 2000자 제한


def _min(sec) -> str:
    return f"{sec / 60:.0f}"


def delay_text(project, r, hist) -> str:
    """지연 알림 글. watch가 실행 목록에 없으면 진단이 대기 중이라는 말을 붙인다 (snapshot의 watch_off는 호출자가 붙인다)."""
    med = hist["stage"].get((r["topic"], r["stage"]))
    return _cap(f"{Path(project).name} ! {r['req_id']} {r['topic']} 지연: {r.get('stage_name') or '-'} "
                f"{_min(r['stage_elapsed'])}분 (평소 {_min(median(med)) + '분' if med else '-'})")


def messages(project, events, state, snap, cfg, now) -> list[str]:
    """시작·끝·승인 필요·요약 글. 새 사건은 state["events_offset"] 이후. 지연·실행기 멈춤은 한 번만 보내려고 tick이 따로 다룬다."""
    name, off = Path(project).name, state.get("events_offset")
    state["events_offset"] = len(events)
    if off is None:  # 처음 감시: 과거 사건을 쏟아 내지 않는다
        state["last_summary"] = now.isoformat()
        return []
    out = []
    agents = {r["req_id"]: r["agent"] for r in snap["requests"]}
    for i, e in enumerate(events[off:], off):
        rid, topic, to = e.get("req_id"), e.get("topic"), e.get("to_status")
        if to != "needs_approval" and str(topic).startswith("watch."):  # 감시 자신의 시작·끝은 알리지 않는다
            continue
        if to == "running" and not any(x.get("req_id") == rid and x.get("to_status") == "running" for x in events[:i]):
            out.append(f"{name} ▶ {rid} {topic} 시작 ({agents.get(rid) or e.get('agent')})")
        elif to in ("done", "blocked", "failed"):
            secs = sum(((b or now) - a).total_seconds() for a, b in running_spans(events, rid))
            cost = sum(x.get("cost_usd") or 0 for x in events if x.get("req_id") == rid)
            out.append(f"{name} ■ {rid} {topic} {to} {_min(secs)}분 {cost:.2f}달러")
        elif to == "needs_approval":
            out.append(f"{name} ? {rid} {topic} 승인 필요 — PC에서 답해 주세요")
    last = state.get("last_summary")
    if snap["requests"] and (last is None or (now - _t(last)).total_seconds() >= cfg["summary_secs"]):
        lines = [f"{r['req_id']} {r['topic']} {r.get('stage_name') or '-'} {r['stage_no']}/{r['stage_total']} "
                 f"{'-' if r['pct'] is None else r['pct']}% 남은 {'-' if r['eta'] is None else _min(r['eta'])}분"
                 for r in snap["requests"]]
        out.append(f"{name} " + "\n".join(lines))
        state["last_summary"] = now.isoformat()
    return [_cap(t) for t in out]


def _ask(project, reg, topic, name, data, goal) -> bool:
    """입력 파일을 98-Bus/watch/<name>에 쓰고 게시판에 요청을 올린다.
    올렸거나 게시판이 거절했으면 True(거절은 다시 해도 같으니 한 번 기록하고 끝), 예외(잠금 대기 초과 등)면 False: 다음 tick에 다시."""
    kind = "watch_delay" if topic == "watch.diagnose" else "watch_review"
    try:
        bus_core._write_json(bus_core.bus_dir(project) / "watch" / name, data)
        req, why = bus_flow.post(project, reg, topic, "watch", [{"kind": kind, "path": f"98-Bus/watch/{name}"}], goal)
        if req is None:
            _log(Path(project).parent, f"{Path(project).name} {topic} 올리기 거절: {why}")
        return True
    except Exception as e:
        _log(Path(project).parent, f"{Path(project).name} {topic} 올리기 오류, 다음 주기에 다시: {e!r}")
        return False


def tick(project, reg, state, now, claude_home, send=notify) -> dict:
    """한 프로젝트를 한 번 본다: status.json 쓰기, 지연 처리, 완료 처리, 실행기 멈춤 알림.
    state를 그 자리에서 고친다: 도중에 예외가 나도 호출자가 그때까지의 기록(알림·올린 요청)을 저장할 수 있다."""
    project, cfg = Path(project), reg["watch"]
    raw_send = send

    failed = []

    def send(text):  # 보내기 실패가 tick을 멈추거나 상태 저장을 막으면 안 된다. 예외 글에 주소가 있을 수 있어 종류만 적는다
        if failed:  # 한 번 실패하면 이 tick의 나머지는 보내지 않는다 (글마다 5초씩 늦어지지 않게)
            return
        try:
            if raw_send(text) is False:
                failed.append(text)
        except Exception as e:
            failed.append(text)
            _log(project.parent, f"{project.name} 알림 보내기 오류: {type(e).__name__}")
    for k, v in (("diagnosed", []), ("notified", []), ("reviewed", []), ("closed_count", None),
                 ("events_offset", None), ("last_summary", None)):
        state.setdefault(k, v)
    st = state
    hist = history(project.parent)
    snap = snapshot(project, reg, hist, now, claude_home)
    wdir = bus_core.bus_dir(project) / "watch"
    wdir.mkdir(exist_ok=True)
    bus_core._write_json(wdir / "status.json", snap)  # 임시 파일에 쓰고 os.replace: 대시보드가 반쯤 쓴 파일을 읽지 않는다
    progress = bus_core.read_progress(project)
    # 닫히지 않은 진단의 대상. goal은 이 파일이 "<대상> <주제> 지연 진단: …"으로 쓴다
    busy = {str(r.get("goal") or "").split(" ")[0] for r in bus_core.list_requests(project)
            if r["topic"] == "watch.diagnose" and not bus_core.is_closed(r)}

    for r in snap["requests"]:
        rid = r["req_id"]
        # 단계 초과는 단계마다 한 번, 요청 초과·무응답은 요청마다 한 번 (요청 초과는 한 번 걸리면 계속 참이다)
        keys = [f"{rid}:{r['stage'] or '-'}" if rule == "stage_over" else f"{rid}:{rule}" for rule in r["delayed"]]
        new = [k for k in keys if k not in st["diagnosed"]]
        if not new or rid in busy:  # 같은 대상의 진단이 열려 있으면 그 답을 기다린다 (알림도 내지 않는다)
            continue
        if any(k not in st["notified"] for k in new):  # 알림은 한 번. 진단 요청은 올라갈 때까지 다음 tick에 다시
            send(delay_text(project, r, hist) + (" · watch가 실행 목록에 없어 진단 대기" if snap["watch_off"] else ""))
            st["notified"] += [k for k in new if k not in st["notified"]]
        if r["agent"] == "codex" or r["topic"].startswith("watch."):  # 감시 요청(watch.*) 자신·Codex(재개가 피드백을 쓰지 않음)의 지연은 알림만
            st["diagnosed"] += new
            continue
        n = sum(k.split(":")[0] == rid for k in st["diagnosed"]) + 1  # 다시 올릴 때 같은 이름
        if _ask(project, reg, "watch.diagnose", f"delay_{rid}_{n}.json",
                {"req_id": rid, "topic": r["topic"], "agent": r["agent"], "rules": r["delayed"], "estimate": r,
                 "progress": [p for p in progress if p.get("req_id") == rid]},
                f"{rid} {r['topic']} 지연 진단: {', '.join(r['delayed'])}"):
            st["diagnosed"] += new

    owner = lambda r: reg["topics"].get(r["topic"], {}).get("owner")  # noqa: E731
    closed = [r for r in bus_core.list_requests(project) if bus_core.is_closed(r) and not r["topic"].startswith("watch.")]
    if st["closed_count"] is None:  # 처음 감시: 이미 닫힌 요청은 분석하지 않는다 (opus 비용)
        st["reviewed"], st["closed_count"] = [r["req_id"] for r in closed], len(closed)
    events = read_events(project)
    for r in closed:
        rid, topic = r["req_id"], r["topic"]
        if rid in st["reviewed"]:  # reviewed = 완료 판정을 마친 요청 (분석을 올렸든 안 올렸든)
            continue
        total = sum((e - s).total_seconds() for s, e in running_spans(events, rid) if e is not None)
        tp = hist["topic"].get(topic, [])
        runs = r.get("runs", 0) - r.get("interventions", 0)
        why = (["지연 판정"] if any(k.split(":")[0] == rid for k in st["notified"]) else []) \
            + ([f"실행 {runs}회"] if runs >= 3 else []) \
            + (["주제 중앙값 초과"] if len(tp) >= cfg["min_samples"] and total > median(tp) * cfg["request_factor"] else [])
        data = {"req_id": rid, "topic": topic, "agent": owner(r), "status": r["status"], "reasons": why,
                "runs": r.get("runs", 0), "interventions": r.get("interventions", 0), "elapsed": total,
                "diagnosed": [k for k in st["diagnosed"] if k.split(":")[0] == rid],
                "progress": [p for p in progress if p.get("req_id") == rid]}
        if not why or _ask(project, reg, "watch.review", f"review_{rid}.json", data, f"{rid} {topic} 완료 분석: {', '.join(why)}"):
            st["reviewed"].append(rid)  # 올렸거나 거절됐으면 끝. 예외면 다음 tick에 다시
    n, every = len(closed), cfg["review_every"]
    if n // every > st["closed_count"] // every:
        table = []
        stats(project.parent, out=table.append)  # 통계 표는 모든 프로젝트를 합친 것 (설계 4.6)
        if _ask(project, reg, "watch.review", f"review_all_{n}.json", {"closed": n, "stats": table},
                f"누적 분석: 닫힌 요청 {n}건"):
            st["closed_count"] = n
    else:
        st["closed_count"] = n

    for text in messages(project, events, st, snap, cfg, now):
        send(text)

    if snap["runner_off"] and "runner_off" not in st["notified"]:
        send(f"{project.name} ! 실행기가 멈춰 있음 (실행 중 요청 {len(snap['requests'])}개)")
        st["notified"].append("runner_off")
    elif not snap["runner_off"] and "runner_off" in st["notified"]:
        st["notified"].remove("runner_off")
    return st


def run(root, once=False, claude_home=None) -> int:
    """루트 아래 98-Bus가 있는 모든 프로젝트를 tick_secs마다 본다. 이미 실행 중이면 1."""
    root = Path(root)
    claude_home = Path(claude_home or Path.home() / ".claude")
    (root / "_watch").mkdir(parents=True, exist_ok=True)
    lock = root / "_watch" / "watch.lock"
    if not bus_core._try_lock(lock):  # 죽은 pid의 잠금은 가져간다
        print(f"이미 실행 중: {lock}")
        return 1
    try:
        while True:
            try:  # 사용자가 stages.yaml·watch.yaml을 고치다 오타를 내도 루프는 살아서 다음 주기에 다시 읽는다
                reg = bus_core.load_registry()
                pdirs = sorted(root.iterdir())
            except Exception as e:
                _log(root, f"등록부·폴더 읽기 오류, 다음 주기에 다시: {e!r}")
                reg, pdirs = {}, []
            for pdir in pdirs:
                if pdir.name.startswith("_") or not (pdir / "98-Bus").is_dir():
                    continue
                path = bus_core.bus_dir(pdir) / "watch" / "state.json"
                try:  # 한 프로젝트의 오류로 다른 프로젝트와 다음 주기가 멈추면 안 된다
                    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
                    try:
                        tick(pdir, reg, state, datetime.now().astimezone(), claude_home,
                             send=functools.partial(notify, root=root))
                    finally:  # tick 도중 예외여도 이미 보낸 알림·올린 요청을 기록해 되풀이하지 않는다
                        path.parent.mkdir(exist_ok=True)
                        bus_core._write_json(path, state)
                except Exception as e:
                    _log(root, f"{pdir.name} tick 오류: {e!r}")
            if once:
                return 0
            time.sleep((reg.get("watch") or {}).get("tick_secs", 30))  # watch.yaml이 없거나 키가 빠져도 30초(설계 4.4)
    finally:
        bus_core._release(lock)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="watch")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("stats", help="주제·단계별 소요 시간 표")
    s.add_argument("--projects-root", default=str(REPO / "projects"))
    t = sub.add_parser("tail", help="요청의 세션 기록에서 최근 도구 호출")
    t.add_argument("req_id")
    t.add_argument("--project-dir", required=True)
    t.add_argument("--last", type=int, default=40)
    t.add_argument("--claude-home", default=None)
    r = sub.add_parser("run", help="감시 루프: status.json, 지연 감지, 진단·분석 요청")
    r.add_argument("--projects-root", default=str(REPO / "projects"))
    r.add_argument("--once", action="store_true", help="한 번만 돌고 끝낸다")
    a = ap.parse_args(argv)
    if a.cmd == "run":
        return run(a.projects_root, a.once)
    if a.cmd == "tail":
        return tail(a.project_dir, a.req_id, a.last, a.claude_home)
    stats(a.projects_root)
    return 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    sys.exit(main())
