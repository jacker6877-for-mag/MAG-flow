"""claude -p 기동 플래그 조합별 기본 맥락(첫 턴 비용·토큰) 측정 (설계 13.3).

실제 호출은 비용이 든다. --run 을 명시하지 않으면 명령만 출력하고 아무것도 실행하지 않는다.
"""
import argparse
import json
import re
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
             "rules/soft-rules.md 에서 벽 두께와 관련된 MECH 규칙의 ID와 핵심 문구를 찾아 "
             'JSON으로만 답하라. 키: {"vin_max_v","iout_max_a","tj_max_c","rule_id","rule_phrase"}. 값은 문자열.'),
    "resume": "지금 모델 이름과 쓸 수 있는 도구·MCP 서버 목록을 JSON으로만 답하라.",
}


def combo_flags(combo: dict) -> list[str]:
    return bus_flow.launch_flags({"agents": {"measure": combo}}, "measure")


def build_commands(combos: dict, repeat: int) -> list[tuple[str, int, str, list[str]]]:
    """(조합, 회차, 턴, argv). resume 턴은 같은 회차 task 턴 세션을 이어 같은 플래그를 쓴다."""
    out = []
    for name, combo in combos.items():
        flags = combo_flags(combo)
        for n in range(1, repeat + 1):
            sid = str(uuid.uuid4())
            base = ["claude", "-p", "--output-format", "json"]
            out.append((name, n, "ok", base + flags + [PROMPTS["ok"]]))
            out.append((name, n, "task", base + ["--session-id", sid] + flags + [PROMPTS["task"]]))
            out.append((name, n, "resume", base + ["--resume", sid] + flags + [PROMPTS["resume"]]))
    return out


def _parse(text):
    """답 문장에서 JSON 객체를 찾는다. 없으면 {}."""
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except ValueError:
        return {}


def table(rows: list[dict], key: dict) -> str:
    head = ["조합", "회차", "비용 USD", "입력", "캐시 생성", "캐시 읽기", "출력", "정답 일치", "재개 응답"]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        ans = _parse(r.get("answer", ""))
        ok = all(str(ans.get(k)) == key[k] for k in ("vin_max_v", "iout_max_a", "tj_max_c", "rule_id")) \
            and key["rule_phrase"] in str(ans.get("rule_phrase", ""))
        u = r.get("usage") or {}
        cells = [r["combo"], r["n"], r.get("total_cost_usd", ""), *[u.get(f, "") for f in USAGE_FIELDS],
                 "정답" if ok else "오답", str(r.get("resume", "")).replace("\n", " ").replace("|", "/")[:80]]
        lines.append("| " + " | ".join(str(c) for c in cells) + " |")
    return "\n".join(lines)


def _run(argv):
    p = subprocess.run(argv, cwd=REPO, capture_output=True, text=True, encoding="utf-8", timeout=600)
    try:
        return json.loads(p.stdout)
    except ValueError:
        return {"result": p.stdout + p.stderr}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--combos", help="조합 JSON {이름: agents.yaml식 dict}. 기본 5개")
    ap.add_argument("--repeat", type=int, default=2)
    ap.add_argument("--out", help="결과 표를 쓸 md (--run 때만)")
    ap.add_argument("--dry-run", action="store_true", help="명령만 출력 (기본 동작과 같음)")
    ap.add_argument("--run", action="store_true", help="실제 claude -p 실행 (비용 발생)")
    a = ap.parse_args(argv)
    combos = json.loads(a.combos) if a.combos else DEFAULT_COMBOS
    cmds = build_commands(combos, a.repeat)
    if a.dry_run or not a.run:
        for name, n, turn, cmd in cmds:
            print(f"{name}\t{n}\t{turn}\t{' '.join(cmd)}")
        return 0
    key = json.loads((FIXTURE / "answer_key.json").read_text(encoding="utf-8"))
    res = {(c, n, t): _run(cmd) for c, n, t, cmd in cmds}
    rows = []
    for c, n, t, _ in cmds:
        if t != "task":
            continue
        first = res[(c, n, "ok")]
        rows.append({"combo": c, "n": n, "total_cost_usd": first.get("total_cost_usd", ""), "usage": first.get("usage"),
                     "answer": res[(c, n, "task")].get("result", ""), "resume": res[(c, n, "resume")].get("result", "")})
    md = table(rows, key)
    print(md)
    if a.out:
        Path(a.out).write_text(md + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
