"""시험용 가짜 에이전트. 실행: python fake_agent.py <project> <req_id> <task_id>

<project>/fake_script.json = {topic: [1회차 결과, 2회차 결과, ...]}. 회차 = task_id 끝 번호.
특수 키: "$sleep": 초 (먼저 기다림), "$exit": n (결과 없이 n으로 종료), "$raw": "..." (그대로 씀).
"""
import json
import sys
import time
from pathlib import Path

import bus_core


def main(project: Path, req_id: str, task_id: str) -> int:
    req = bus_core.load(project, req_id)
    runs = json.loads((project / "fake_script.json").read_text(encoding="utf-8")).get(req["topic"], [])
    n = int(task_id.rsplit(".", 1)[1])
    if n > len(runs):
        print(f"fake_script.json에 {req['topic']} {n}회차 없음", file=sys.stderr)
        return 3
    item = dict(runs[n - 1])
    time.sleep(item.pop("$sleep", 0))
    if "$exit" in item:
        return item["$exit"]
    out = project / "99-Agent" / f"{task_id}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    if "$raw" in item:
        out.write_text(item["$raw"], encoding="utf-8")
    else:  # 시험 스크립트가 status만 줘도 스키마 필수 필드를 채운다
        owner = bus_core.load_registry()["topics"].get(req["topic"], {}).get("owner", "main")
        res = {"task_id": task_id, "agent": owner, "status": "done", "summary": "가짜 에이전트 결과",
               "created": bus_core._now(), "req_id": req_id, **item}
        out.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"total_cost_usd": 0.0}))
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), sys.argv[2], sys.argv[3]))
