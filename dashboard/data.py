"""대시보드 데이터 읽기 (읽기 전용). 게시판·git·세션 기록에서 화면용 dict를 만든다."""
import datetime as dt
import json
import os
import re
import subprocess
from collections import defaultdict
from pathlib import Path

import yaml

AGENTS = [("requirements", "요구사항"), ("main", "메인"), ("parts", "부품"), ("mech", "기구"),
          ("sch", "회로"), ("sch-verify", "회로 검증"), ("pcb", "PCB"), ("pcb-verify", "PCB 검증"),
          ("bom", "BOM"), ("fw", "펌웨어")]
NAMES = dict(AGENTS)
ALIAS = {"sch-pcb": "sch"}  # 옛 이름
BRANCH = {"sch": "sch-pcb-core", "sch-verify": "sch-pcb-core"}  # 나머지는 <에이전트>-core
FOLDERS = ("01-Open", "02-Claimed", "03-Waiting", "04-Closed")
LIVE = {"open", "claimed", "running", "waiting", "needs_approval"}
ID_RE = re.compile(r"[RT]-[A-Za-z0-9.\-]+")  # fullmatch로 쓴다
SHA_RE = re.compile(r"[0-9a-f]{7,40}")

if os.name == "nt":
    # 게시판(bus.py)이 요청 파일을 옮기는 순간에 우리가 열고 있어도 막지 않게 FILE_SHARE_DELETE로 연다.
    import ctypes
    import msvcrt
    from ctypes import wintypes
    _CreateFileW = ctypes.windll.kernel32.CreateFileW
    _CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                             wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    _CreateFileW.restype = wintypes.HANDLE

    def read_bytes(path):
        h = _CreateFileW(str(path), 0x80000000, 7, None, 3, 0x80, None)  # GENERIC_READ, 공유 R|W|D, OPEN_EXISTING
        if h is None or h == ctypes.c_void_p(-1).value:
            raise OSError(f"열 수 없음: {path}")
        with os.fdopen(msvcrt.open_osfhandle(h, os.O_RDONLY), "rb") as f:
            return f.read()
else:
    def read_bytes(path):
        return Path(path).read_bytes()


def read_json(path):
    """깨졌거나(쓰는 중) 없는 파일은 None."""
    try:
        return json.loads(read_bytes(path).decode("utf-8", "replace"))
    except (OSError, ValueError):
        return None


def git(repo, *args):
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, timeout=20)
        return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def alias(name):
    return ALIAS.get(name, name)


def def_path(agent):
    return (".claude/skills/requirements-interview/SKILL.md" if agent == "requirements"
            else f".claude/agents/{agent}.md")


def projects(root):
    try:
        return sorted(p.name for p in (Path(root) / "projects").iterdir()
                      if not p.name.startswith("_") and (p / "98-Bus" / "events.jsonl").is_file())
    except OSError:
        return []


def registry(repo, ref):
    """에이전트 정의 유무·주제 담당·허용 도구 수. 주 체크아웃이 다른 브랜치일 수 있어 git ref에서 읽는다."""
    files = set(git(repo, "ls-tree", "-r", "--name-only", ref, ".claude/agents",
                    ".claude/skills/requirements-interview").split("\n"))

    def y(path):
        try:
            v = yaml.safe_load(git(repo, "show", f"{ref}:{path}"))
        except yaml.YAMLError:
            v = None
        return v if isinstance(v, dict) else {}

    topics = {k: (v or {}).get("owner") for k, v in (y("shared/bus/topics.yaml").get("topics") or {}).items()}
    tools = {alias(k): len((v or {}).get("allowed_tools") or [])
             for k, v in (y("shared/bus/agents.yaml").get("agents") or {}).items()}
    return {"defs": {a: def_path(a) in files for a, _ in AGENTS}, "topics": topics, "tools": tools}


def load_bus(pdir):
    bus = Path(pdir) / "98-Bus"
    reqs, events = [], []
    for folder in FOLDERS:
        for p in sorted((bus / folder).glob("*.json")):
            r = read_json(p)
            if isinstance(r, dict) and r.get("req_id"):
                reqs.append(r)
    try:
        lines = read_bytes(bus / "events.jsonl").decode("utf-8", "replace").splitlines()
    except OSError:
        lines = []
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict) and e.get("req_id"):
            events.append(e)
    return reqs, events


def _owner(topic, topics):
    return alias(topics.get(topic) or str(topic).split(".")[0])


def _run_state(mine):
    st = {i["status"] for i in mine}
    if st & {"running", "claimed"}:
        return "running"
    if "needs_approval" in st:
        return "approval"
    if st & {"waiting", "open"}:
        return "waiting"
    if mine and max(mine, key=lambda i: i["updated"] or "")["status"] in ("blocked", "failed", "unhandled"):
        return "stuck"
    return "idle"


WATCH_STALE_SECS = 120  # status.json이 이보다 오래되면 감시가 꺼진 것


def watch(pdir, now):
    """watch.py가 쓴 98-Bus/watch/status.json을 읽는다. 없거나 깨졌거나 오래됐으면 {"stale": True}만 (진행 값은 숨긴다)."""
    j = read_json(Path(pdir) / "98-Bus" / "watch" / "status.json")
    try:
        at = dt.datetime.fromisoformat(j["at"])
        if at.tzinfo is None:
            at = at.astimezone()
        if (now - at).total_seconds() > WATCH_STALE_SECS:
            return {"stale": True}
    except (TypeError, KeyError, ValueError):
        return {"stale": True}
    reqs = j.get("requests")
    progs = j.get("programs")
    table = j.get("stage_table")
    return {**j, "stale": False,
            "requests": [r for r in reqs if isinstance(r, dict)] if isinstance(reqs, list) else [],
            "programs": [g for g in progs if isinstance(g, dict)] if isinstance(progs, list) else [],
            "stage_table": table if isinstance(table, dict) else {}}


def state(root, project, reg, sessions=None, now=None):
    """sessions: session_index()의 결과. 주면 요청·에이전트마다 토큰 [입력, 출력, 캐시 쓰기, 캐시 읽기]를 붙인다."""
    sessions, counted = sessions or {}, set()
    pdir = Path(root) / "projects" / project
    reqs, events = load_bus(pdir)
    cost, last = defaultdict(float), {}
    for e in events:
        if isinstance(e.get("cost_usd"), (int, float)):
            cost[e["req_id"]] += e["cost_usd"]
        last[e["req_id"]] = e.get("at")
    items = []
    for r in reqs:
        res = read_json(pdir / "99-Agent" / Path(str(r["result"])).name) if r.get("result") else None
        summary = (res.get("summary") if isinstance(res, dict) else None) or r.get("detail") or ""
        sid = r.get("session_id")
        tok = tokens_of(sessions.get(sid, [])) if sid and sid not in counted else [0, 0, 0, 0]
        counted.add(sid)
        items.append({
            "id": r["req_id"], "topic": r.get("topic"), "from": alias(r.get("from") or "?"),
            "owner": _owner(r.get("topic"), reg["topics"]), "status": str(r.get("status") or "?"),
            "parent": r.get("parent"), "root": r.get("root"), "created": r.get("created"),
            "updated": last.get(r["req_id"]) or r.get("created"), "cost": round(cost[r["req_id"]], 2),
            "runs": r.get("runs"), "goal": str(r.get("goal") or "")[:200], "summary": str(summary)[:300], "tok": tok})
    items.sort(key=lambda i: i["updated"] or "", reverse=True)

    solo = []  # 게시판 요청에 속하지 않는 결과 (요구사항 인터뷰 등)
    for p in sorted((pdir / "99-Agent").glob("*.json")):
        if not p.name.startswith("R-"):
            j = read_json(p)
            if isinstance(j, dict):
                solo.append({"id": p.stem, "agent": alias(str(j.get("agent"))), "status": str(j.get("status") or ""),
                             "created": str(j.get("created") or ""), "summary": str(j.get("summary") or "")[:300]})
    solo.sort(key=lambda x: x["created"])

    w = watch(pdir, now or dt.datetime.now().astimezone())
    running = {}  # 에이전트 → 실행 중 요청 진행 (없으면 None)
    for r in w.get("requests", []):
        running.setdefault(alias(str(r.get("agent"))), r)
    agents = []
    for key, name in AGENTS:
        pr = running.get(key)
        mine = [i for i in items if i["owner"] == key]
        own = [s for s in solo if s["agent"] == key]
        used = any(i["status"] == "done" for i in mine) or bool(own)
        latest = next((i for i in mine if i["summary"]), None) or (own[-1] if own else None)
        agents.append({
            "key": key, "name": name,
            "dev": "실사용" if used else "개발 중" if reg["defs"].get(key) else "미개발",
            "run": _run_state(mine), "requests": len(mine),
            "live": sum(i["status"] in LIVE for i in mine),
            "cost": round(sum(i["cost"] for i in mine), 2),
            "tok": [sum(i["tok"][n] for i in mine) for n in range(4)],
            "summary": latest["summary"] if latest else "",
            "last_id": latest["id"] if latest else None,
            "updated": mine[0]["updated"] if mine else None,
            "progress": {k: pr.get(k) for k in ("req_id", "stage_name", "stage_no", "stage_total", "pct", "eta", "delayed")}
            if pr else None})

    pairs = {}
    for i in items:
        p = pairs.setdefault((i["from"], i["owner"]),
                             {"src": i["from"], "dst": i["owner"], "count": 0, "live": 0, "topics": []})
        p["count"] += 1
        p["live"] += i["status"] in LIVE
        if i["topic"] not in p["topics"]:
            p["topics"].append(i["topic"])

    recent = [{"at": e.get("at"), "id": e["req_id"], "topic": e.get("topic"), "agent": alias(str(e.get("agent"))),
               "from": e.get("from_status"), "to": e.get("to_status"), "detail": str(e.get("detail") or "")[:160]}
              for e in events if e.get("to_status") != "claimed"][-50:][::-1]
    return {"project": project, "agents": agents, "pairs": list(pairs.values()), "events": recent,
            "requests": items, "solo": solo, "watch": w}


def request_detail(root, project, rid):
    """rid는 호출 쪽에서 ID_RE로 검사한 값이어야 한다."""
    pdir = Path(root) / "projects" / project
    reqs, events = load_bus(pdir)
    req = next((r for r in reqs if r["req_id"] == rid), None)

    def run_no(p):
        tail = p.stem[len(rid) + 1:]
        return int(tail) if tail.isdigit() else 0

    files = sorted((pdir / "99-Agent").glob(f"{rid}.*.json"), key=run_no) if req else []
    if not req and (pdir / "99-Agent" / f"{rid}.json").is_file():
        files = [pdir / "99-Agent" / f"{rid}.json"]
    results = [j for j in (read_json(p) for p in files) if isinstance(j, dict)]
    if not req and not results:
        return None
    if req:
        req = {k: v for k, v in req.items() if k not in ("launch", "session_id")}
    for a in (results[-1].get("artifacts") or []) if results else []:  # 마지막 결과물 중 화면에서 볼 수 있는 것 표시
        if isinstance(a, dict):
            f = _art_file(root, project, a.get("path"))
            a["view"] = VIEWABLE[f.suffix.lower()][0] if f else None
    return {"request": req, "results": results,
            "events": [e for e in events if e["req_id"] == rid]}


# 화면에서 바로 볼 수 있는 산출물: 확장자 → (보는 방식, Content-Type)
VIEWABLE = {".png": ("img", "image/png"), ".jpg": ("img", "image/jpeg"), ".jpeg": ("img", "image/jpeg"),
            ".svg": ("img", "image/svg+xml"), ".html": ("frame", "text/html; charset=utf-8"),
            ".pdf": ("pdf", "application/pdf")}
VIEWABLE.update({e: ("frame", "text/plain; charset=utf-8")
                 for e in (".yaml", ".yml", ".json", ".md", ".txt", ".csv", ".xml", ".py", ".rpt", ".cir")})
ART_MAX = 20 * 1024 * 1024


def _art_file(root, project, path):
    """산출물 경로(프로젝트 기준 또는 저장소 기준) → 프로젝트 폴더 안에 있고 볼 수 있는 파일. 아니면 None."""
    pdir = (Path(root) / "projects" / project).resolve()
    for base in (pdir, Path(root).resolve()):
        try:
            f = (base / str(path)).resolve()
            if (f.is_relative_to(pdir) and f.suffix.lower() in VIEWABLE and f.is_file()
                    and f.stat().st_size <= ART_MAX):
                return f
        except (OSError, ValueError):
            pass
    return None


def artifact(root, project, rid, n):
    """마지막 결과의 n번째 산출물 → (본문, Content-Type). 볼 수 없으면 None. rid는 ID_RE로 검사한 값이어야 한다.
    결과 JSON에 적힌 경로만 열기 때문에 임의 경로를 받지 않는다."""
    d = request_detail(root, project, rid)
    arts = d["results"][-1].get("artifacts") if d and d["results"] else None
    if not isinstance(arts, list) or not 0 <= n < len(arts) or not isinstance(arts[n], dict):
        return None
    f = _art_file(root, project, arts[n].get("path"))
    return (read_bytes(f), VIEWABLE[f.suffix.lower()][1]) if f else None


def agent_detail(repo, ref, name, reg):
    branch = BRANCH.get(name, f"{name}-core")
    fmt = ["-20", "--date=short", "--format=%h%x1f%ad%x1f%s"]
    log = git(repo, "log", *fmt, branch) or git(repo, "log", *fmt, f"origin/{branch}")
    if not log:
        branch, log = None, git(repo, "log", *fmt, ref, "--", def_path(name))
    commits = [dict(zip(("h", "at", "s"), line.split("\x1f"))) for line in log.splitlines() if "\x1f" in line]
    return {"key": name, "name": NAMES[name], "def": def_path(name), "has_def": bool(reg["defs"].get(name)),
            "tools": reg["tools"].get(name, 0), "branch": branch, "commits": commits}


def lanes(commits):
    """commits: 최신순 [(해시, [부모…])]. 돌려주는 것: {해시: 줄 번호}. 첫 부모가 같은 줄을 잇는다."""
    slots, out = [], {}
    for h, parents in commits:
        if h in slots:
            lane = slots.index(h)
            slots = [None if s == h else s for s in slots]
        elif None in slots:
            lane = slots.index(None)
        else:
            lane = len(slots)
            slots.append(None)
        out[h] = lane
        for n, p in enumerate(parents):
            if n == 0 and p not in slots:
                slots[lane] = p
            elif p not in slots:
                if None in slots:
                    slots[slots.index(None)] = p
                else:
                    slots.append(p)
        while slots and slots[-1] is None:
            slots.pop()
    return out


def git_graph(repo, limit=300):
    rows = [line.split("\x1f") for line in git(
        repo, "log", "--branches", "--remotes", "--date-order", f"-n{limit}",
        "--format=%H%x1f%P%x1f%D%x1f%at%x1f%s").splitlines()]
    rows = [r for r in rows if len(r) == 5]
    lane = lanes([(r[0], r[1].split()) for r in rows])
    n = len(rows)
    commits = [{"h": r[0], "p": r[1].split(), "at": int(r[3] or 0), "s": r[4][:200],
                "refs": [x.strip().replace("HEAD -> ", "") for x in r[2].split(",")
                         if x.strip() and "HEAD" != x.strip() and not x.strip().endswith("/HEAD")],
                "lane": lane[r[0]], "x": n - 1 - k} for k, r in enumerate(rows)]
    return {"commits": commits, "lanes": max(lane.values(), default=-1) + 1}


def commit_detail(repo, sha):
    """sha는 호출 쪽에서 SHA_RE로 검사한 값. docs/HANDOFF.md는 뺀다(기록 문서가 아니라 작업 결과만 본다)."""
    head = git(repo, "show", "-s", "--date=iso-strict", "--format=%H%x1f%P%x1f%an%x1f%ad%x1f%s%x1f%b", sha)
    f = head.rstrip("\n").split("\x1f")
    if len(f) != 6:
        return None
    parents = f[1].split()
    base = ["-c", "core.quotepath=off"]
    stat = (git(repo, *base, "diff", "--numstat", parents[0], f[0]) if parents
            else git(repo, *base, "show", "--numstat", "--format=", f[0]))
    files, groups, handoff = [], {}, False
    for line in stat.splitlines():
        p = line.split("\t")
        if len(p) != 3:
            continue
        if p[2] == "docs/HANDOFF.md":
            handoff = True
            continue
        add, rem = (int(x) if x.isdigit() else 0 for x in p[:2])
        files.append({"path": p[2], "add": add, "del": rem})
        top = "/".join(p[2].split("/")[:2]) if p[2].startswith(("docs/", "shared/", ".claude/")) else p[2].split("/")[0]
        g = groups.setdefault(top, {"dir": top, "files": 0, "add": 0, "del": 0})
        g["files"] += 1
        g["add"] += add
        g["del"] += rem
    return {"h": f[0], "parents": parents, "author": f[2], "at": f[3], "subject": f[4],
            "body": "\n".join(x for x in f[5].splitlines() if not x.startswith("Co-Authored-By:")).strip()[:4000],
            "files": files[:200], "file_count": len(files), "handoff": handoff,
            "groups": sorted(groups.values(), key=lambda g: -(g["add"] + g["del"]))}


_tok_cache = {}  # {경로: (mtime, size, {날짜: [입력, 출력, 캐시 쓰기, 캐시 읽기]})}


def _session_tokens(path):
    st = path.stat()
    hit = _tok_cache.get(path)
    if hit and hit[:2] == (st.st_mtime, st.st_size):
        return hit[2]
    days, seen = defaultdict(lambda: [0, 0, 0, 0]), set()
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"usage"' not in line:
                continue
            try:
                j = json.loads(line)
                msg = j["message"]
                u = msg["usage"]
                key = (msg.get("id"), j.get("requestId"))
                if key != (None, None):
                    if key in seen:  # 같은 응답이 여러 줄로 기록된다
                        continue
                    seen.add(key)
                day = dt.datetime.fromisoformat(j["timestamp"].replace("Z", "+00:00")).astimezone().date().isoformat()
                d = days[day]
                for n, k in enumerate(("input_tokens", "output_tokens", "cache_creation_input_tokens",
                                       "cache_read_input_tokens")):
                    d[n] += int(u.get(k) or 0)
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
    _tok_cache[path] = (st.st_mtime, st.st_size, dict(days))
    return _tok_cache[path][2]


def session_index(root, claude_home):
    """{세션 ID: [기록 파일…]}. 하위 에이전트 기록(<세션>/subagents/*.jsonl)은 그 세션에 붙인다."""
    prefix = re.sub(r"[^A-Za-z0-9]", "-", str(Path(root)))
    idx = {}
    try:
        dirs = [d for d in (Path(claude_home) / "projects").iterdir() if d.name.startswith(prefix)]
    except OSError:
        return idx
    for d in dirs:
        for f in d.rglob("*.jsonl"):
            parts = f.relative_to(d).parts
            idx.setdefault(parts[0][:-6] if len(parts) == 1 else parts[0], []).append(f)
    return idx


def tokens_of(paths, days=None):
    """기록 파일들의 토큰 합 [입력, 출력, 캐시 쓰기, 캐시 읽기]. days를 주면 그 날짜만."""
    tot = [0, 0, 0, 0]
    for p in paths:
        try:
            by_day = _session_tokens(p)
        except OSError:
            continue
        for day, v in by_day.items():
            if days is None or day in days:
                for n in range(4):
                    tot[n] += v[n]
    return tot


def usage(root, claude_home, today, reg=None):
    """게시판 비용(모든 프로젝트)과 이 저장소 세션의 토큰. today: datetime.date."""
    week = {(today - dt.timedelta(days=n)).isoformat() for n in range(7)}
    t = today.isoformat()
    topics = (reg or {}).get("topics", {})
    sessions = session_index(root, claude_home)
    cost = {"today": 0.0, "week": 0.0, "total": 0.0}
    by_agent, by_day, tok_agent, counted = defaultdict(float), defaultdict(float), defaultdict(int), set()
    for p in projects(root):
        reqs, events = load_bus(Path(root) / "projects" / p)
        for e in events:
            c = e.get("cost_usd")
            if not isinstance(c, (int, float)):
                continue
            day = str(e.get("at"))[:10]
            cost["total"] += c
            by_agent[alias(str(e.get("agent")))] += c
            if day in week:
                cost["week"] += c
                by_day[day] += c
            if day == t:
                cost["today"] += c
        for r in reqs:
            sid = r.get("session_id")
            if sid and sid not in counted:
                counted.add(sid)
                tok_agent[_owner(r.get("topic"), topics)] += sum(tokens_of(sessions.get(sid, [])))
    every = [f for fs in sessions.values() for f in fs]
    total = tokens_of(every)
    agents = sorted(([k, v] for k, v in tok_agent.items() if v), key=lambda x: -x[1])
    direct = sum(total) - sum(v for _, v in agents)  # 게시판 요청이 아닌 대화 세션
    return {"cost": {k: round(v, 2) for k, v in cost.items()},
            "by_agent": sorted(([k, round(v, 2)] for k, v in by_agent.items()), key=lambda x: -x[1]),
            "by_day": sorted([k, round(v, 2)] for k, v in by_day.items()),
            "tokens": {"today": tokens_of(every, {t}), "week": tokens_of(every, week), "total": total},
            "tok_agents": agents + ([["direct", direct]] if direct > 0 else [])}
