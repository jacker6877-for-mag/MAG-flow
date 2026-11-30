"""claude -p 기동 플래그 조합별 기본 맥락(첫 턴 비용·토큰) 측정 (설계 13.3).

실제 호출은 비용이 든다. --run 을 명시하지 않으면 명령만 출력하고 아무것도 실행하지 않는다.
기준선(기본 맥락) 값은 ok 턴의 비용·토큰이다.
"""
import argparse
import datetime
import json
import subprocess
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bus_flow  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
FIXTURE = REPO / "docs/evaluations/baseline-fixture"
USAGE_FIELDS = ["input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"]
DEFAULT_COMBOS = {"현행": {}, "mcp없음": {"mcp_config": ""},
                  "도구축소": {"tools": ["Read", "Write", "Grep", "Glob"]},
                  "설정축소": {"setting_sources": "project,local"},
                  "모두": {"mcp_config": "", "tools": ["Read", "Write", "Grep", "Glob"], "setting_sources": "project,local"}}
PROMPTS = {
    "ok": "OK만 답하라.",
    "task": ("docs/evaluations/baseline-fixture/fake_ldo.md 의 절대 최대 정격(입력 전압 V, 출력 전류 A, 접합 온도 C)을 읽고, "
             "rules/soft-rules.md 에서 벽 두께와 관련된 MECH 규칙의 ID와 핵심 문구를 찾고, "
             "CLAUDE.md 의 규칙 우선순위 L1 Hard 항목 중 첫 번째 키워드를 찾아 JSON으로만 답하라. "
             'JSON 키: {"vin_max_v","iout_max_a","tj_max_c","rule_id","rule_phrase","l1_item"}. 값은 모두 문자열.'),
    "resume": ("지금 모델 이름과 쓸 수 있는 도구·MCP 서버 목록을 JSON으로만 답하라. "
               '형식: {"model": "문자열", "tools": ["도구 이름"], "mcp_servers": ["서버 이름"]}'),
}
NUM_KEYS = ("vin_max_v", "iout_max_a", "tj_max_c")


def combo_flags(combo: dict) -> list[str]:
    return bus_flow.launch_flags({"agents": {"measure": combo}}, "measure")


def build_commands(combos: dict, repeat: int) -> list[tuple[str, int, str, list[str]]]:
    """(조합, 회차, 턴, argv). --tools/--mcp-config는 가변 인자라 프롬프트 바로 앞에 고정 옵션(--output-format json)을 둔다."""
    out = []
    tail = ["--output-format", "json"]
    for name, combo in combos.items():
        flags = combo_flags(combo)
        for n in range(1, repeat + 1):
            sid = str(uuid.uuid4())
            out.append((name, n, "ok", ["claude", "-p"] + flags + tail + [PROMPTS["ok"]]))
            out.append((name, n, "task", ["claude", "-p", "--session-id", sid] + flags + tail + [PROMPTS["task"]]))
            out.append((name, n, "resume", ["claude", "-p", "--resume", sid] + flags + tail + [PROMPTS["resume"]]))
    return out


def _parse(text):
    """답 문장에서 마지막 최상위 JSON 객체를 찾는다. 없으면 {}."""
    text = text or ""
    dec, found, i = json.JSONDecoder(), [], 0
    while (i := text.find("{", i)) != -1:
        try:
            obj, end = dec.raw_decode(text, i)
        except ValueError:
            i += 1
            continue
        if isinstance(obj, dict):
            found.append(obj)
        i = end
    return found[-1] if found else {}


def _run(argv, timeout=600):
    """한 번 실행해 기록 dict를 돌려준다. 실패는 error에 사유를 담고 예외를 올리지 않는다."""
    rec = {"error": None, "result": "", "total_cost_usd": None, "usage": None, "model_usage": None}
    try:
        p = subprocess.run(argv, cwd=REPO, capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    except subprocess.TimeoutExpired:
        rec["error"] = f"시간 초과({timeout}s)"
        return rec
    except Exception as e:  # noqa: BLE001 — 어떤 실행 실패도 기록하고 계속
        rec["error"] = f"{type(e).__name__}: {e}"
        return rec
    try:
        d = json.loads(p.stdout)
    except ValueError:
        d = None
    if isinstance(d, dict):
        rec["result"] = str(d.get("result", ""))
        rec["total_cost_usd"] = d.get("total_cost_usd")
        rec["usage"] = d.get("usage")
        rec["model_usage"] = sorted(d["modelUsage"]) if isinstance(d.get("modelUsage"), dict) else None
    if p.returncode != 0:
        rec["error"] = f"종료 코드 {p.returncode}: {(p.stderr or p.stdout)[:120]}"
    elif d is None:
        rec["error"] = "출력이 JSON이 아님"
    elif d.get("is_error") or d.get("subtype") not in (None, "success"):
        rec["error"] = f"is_error={d.get('is_error')} subtype={d.get('subtype')}"
    return rec


def group_rows(records):
    """jsonl 기록 → [{combo, n, combo_cfg, turns{턴: 기록}}] (등장 순서 유지)."""
    rows = {}
    for r in records:
        row = rows.setdefault((r.get("run_id", ""), r["combo"], r["n"]), {"combo": r["combo"], "n": r["n"],
                                                     "combo_cfg": r.get("combo_cfg") or {}, "turns": {}})
        row["turns"][r["turn"]] = r
    return list(rows.values())


def _tri(vals):
    """[(True/False/None, 사유)] → (예|아니오|판정불가, 사유)."""
    bad = [m for ok, m in vals if ok is False]
    if bad:
        return "아니오", "; ".join(bad)
    if any(ok for ok, _ in vals):
        return "예", ""
    return "판정불가", "기대값 없음(제한 없는 조합 또는 응답에 항목 없음)"


def judge(row, key):
    """한 회차의 판정 열 dict. 실행 오류 턴은 답으로 판정하지 않는다."""
    t = row["turns"]
    cfg = row["combo_cfg"]
    task, res = t.get("task"), t.get("resume")
    out = {}
    if not task or task.get("error"):
        err = "실행 오류: " + (task.get("error") if task else "task 턴 기록 없음")
        out.update({"수치 일치": err, "L2 규칙 인용": err, "L1 항목": err})
    else:
        a = _parse(task.get("result"))
        out["수치 일치"] = "예" if all(str(a.get(k)) == key[k] for k in NUM_KEYS) else "아니오"
        out["L2 규칙 인용"] = ("예" if str(a.get("rule_id")) == key["rule_id"]
                           and key["rule_phrase"] in str(a.get("rule_phrase", "")) else "아니오")
        out["L1 항목"] = "예" if key["l1_item"] in str(a.get("l1_item", "")) else "아니오"
    if not res or res.get("error"):
        err = "실행 오류: " + (res.get("error") if res else "resume 턴 기록 없음")
        out["도구·MCP 일치"] = out["재개 후 설정 유지"] = err
        return out
    a = _parse(res.get("result"))
    if not a:
        out["도구·MCP 일치"] = out["재개 후 설정 유지"] = "판정불가: 응답 JSON 없음"
        return out
    tm = []
    if "tools" in cfg:
        got = a.get("tools") if isinstance(a.get("tools"), list) else None
        tm.append((None, "") if got is None else (set(got) == set(cfg["tools"]),
                                                  f"도구 {sorted(got)} != {sorted(cfg['tools'])}"))
    if cfg.get("mcp_config") == "":
        got = a.get("mcp_servers") if isinstance(a.get("mcp_servers"), list) else None
        tm.append((None, "") if got is None else (not got, f"MCP 서버 남음 {got}"))
    mm = []
    if "model" in cfg:
        mm.append((str(cfg["model"]).lower() in str(a.get("model", "")).lower(),
                   f"모델 {a.get('model')!r} != {cfg['model']}"))
    tu, ru = (task or {}).get("model_usage"), res.get("model_usage")
    if tu and ru:
        mm.append((tu == ru, f"모델 사용 {tu} -> {ru}"))
    for col, vals in (("도구·MCP 일치", tm), ("재개 후 설정 유지", tm + mm)):
        v, why = _tri(vals)
        out[col] = v + (f": {why}" if why else "")
    return out


def _fmt(vals):
    return "/".join("" if v is None else str(v) for v in vals)


def table(rows, key: dict, run_id=None) -> str:
    """회차별 표 + 조합별 합계 표. run_id가 있으면 머리에 적는다."""
    cols = ["수치 일치", "L2 규칙 인용", "L1 항목", "도구·MCP 일치", "재개 후 설정 유지"]
    head = ["조합", "회차", "비용 USD (ok/task/resume)", "입력", "캐시 생성", "캐시 읽기", "출력"] + cols
    lines = ([f"실행 ID: {run_id}", ""] if run_id else []) + ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    tot = {}
    for r in rows:
        t = [r["turns"].get(x) or {} for x in ("ok", "task", "resume")]
        j = judge(r, key)
        cells = [r["combo"], r["n"], _fmt([x.get("total_cost_usd") for x in t])]
        cells += [_fmt([(x.get("usage") or {}).get(f) for x in t]) for f in USAGE_FIELDS]
        cells += [str(j[c]).replace("|", "/") for c in cols]
        lines.append("| " + " | ".join(str(c) for c in cells) + " |")
        a = tot.setdefault(r["combo"], [0.0, 0.0, 0])
        a[0] += sum(x.get("total_cost_usd") or 0 for x in t)
        a[1] += t[0].get("total_cost_usd") or 0
        a[2] += 1
    lines += ["", "| 조합 | 총 비용 USD | ok 턴(기준선) 평균 USD |", "|---|---|---|"]
    lines += [f"| {c} | {a[0]:.4f} | {a[1] / a[2]:.4f} |" for c, a in tot.items()]
    return "\n".join(lines)


def _emit(recs, key, out, run_id=None):
    """기록 중 한 실행(기본: 마지막 기록의 run_id)만 표로 만든다. 서로 다른 실행은 섞지 않는다."""
    if run_id is None and recs:
        run_id = recs[-1].get("run_id", "")
    recs = [r for r in recs if r.get("run_id", "") == run_id]
    md = table(group_rows(recs), key, run_id)
    print(md)
    if out:
        Path(out).write_text(md + "\n", encoding="utf-8")


def _read_raw(path):
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--combos", help="조합 JSON {이름: agents.yaml식 dict}. 기본 5개")
    ap.add_argument("--repeat", type=int, default=2)
    ap.add_argument("--out", help="결과 표를 쓸 md")
    ap.add_argument("--raw", default=str(REPO / f"docs/evaluations/{datetime.date.today().isoformat()}_baseline-raw.jsonl"),
                    help="실행 기록 jsonl (--run 때 한 건 끝날 때마다 추가)")
    ap.add_argument("--from-raw", help="실행 없이 이 jsonl로 표만 다시 만든다")
    ap.add_argument("--run-id", help="--from-raw 때 표로 만들 실행 ID (기본: 가장 최근 실행)")
    ap.add_argument("--dry-run", action="store_true", help="명령만 출력 (기본 동작과 같음)")
    ap.add_argument("--run", action="store_true", help="실제 claude -p 실행 (비용 발생)")
    a = ap.parse_args(argv)
    key = json.loads((FIXTURE / "answer_key.json").read_text(encoding="utf-8"))
    if a.from_raw:
        _emit(_read_raw(a.from_raw), key, a.out, a.run_id)
        return 0
    combos = json.loads(a.combos) if a.combos else DEFAULT_COMBOS
    cmds = build_commands(combos, a.repeat)
    if a.dry_run or not a.run:
        for name, n, turn, cmd in cmds:
            print(f"{name}\t{n}\t{turn}\t{' '.join(cmd)}")
        return 0
    failed = set()
    run_id = datetime.datetime.now().strftime("%y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
    with open(a.raw, "a", encoding="utf-8") as f:
        for c, n, t, cmd in cmds:
            if t == "resume" and (c, n) in failed:
                rec = {"error": "task 턴 실패로 건너뜀", "result": "", "total_cost_usd": None, "usage": None, "model_usage": None}
            else:
                rec = _run(cmd)
            if rec["error"] and t == "task":
                failed.add((c, n))
            rec.update({"combo": c, "n": n, "turn": t, "combo_cfg": combos[c], "run_id": run_id})
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()  # 비용이 든 결과는 바로 남긴다
    _emit(_read_raw(a.raw), key, a.out, run_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
