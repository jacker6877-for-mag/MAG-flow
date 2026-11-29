"""Agent Bus 핵심: 등록부 읽기 (저장·잠금은 이후 Task에서 추가)."""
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
