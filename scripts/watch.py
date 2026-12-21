"""감시·성능 측정. 명령: stats [--projects-root 경로]. 모델을 부르지 않는다."""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bus_core  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


def _t(s):
    return datetime.fromisoformat(s)


def read_events(project) -> list[dict]:
    """events.jsonl을 읽는다. 쓰는 도중 깨진 줄은 건너뛴다."""
    path = bus_core.bus_dir(project) / "events.jsonl"
    out = []
    if path.exists():
        for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                out.append(json.loads(ln))
            except ValueError:
                pass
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
    if ids and None not in meds and reached >= 0:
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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="watch")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("stats", help="주제·단계별 소요 시간 표")
    s.add_argument("--projects-root", default=str(REPO / "projects"))
    a = ap.parse_args(argv)
    stats(a.projects_root)
    return 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    sys.exit(main())
