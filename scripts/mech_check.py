"""간섭·틈·벽·볼트 검사. 사용: python scripts/mech_check.py <measure.json> <out check.json>
종료 코드: 0 = L1 없음, 1 = L1 있음. 입력은 fusion/mech_measure.py의 출력 JSON (mm, mm³).
"""
import json
import re
import sys
from pathlib import Path

WALL_MIN = 1.0  # MECH-S04
BOLT_RE = re.compile(r"^BOLT_M(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)_(\w+)$")


def item(rule, status, value, limit, where):
    return {"rule": rule, "status": status, "value": value, "limit": limit, "where": where}


def prefix(name):
    return name.split("_", 1)[0]


def gap_limit(a, b, vertical):
    """MECH-S07 한쪽 기준 틈 한도. 판정 대상이 아닌 쌍은 None."""
    pa, pb = prefix(a), prefix(b)
    if "MOVE" in (pa, pb):
        return 0.2
    if pa == "CASE" and pb in ("CASE", "PCB"):
        return 0.1 if vertical else 0.2
    if pb == "CASE" and pa == "PCB":
        return 0.1 if vertical else 0.2
    if {pa, pb} == {"CASE", "PART"}:
        return 0.2  # 노출 부품 개구부
    return None


def evaluate(measure):
    items = []
    for o in measure.get("overlaps", []):
        if o["volume_mm3"] > 0:
            items.append(item("L1-interference", "L1", o["volume_mm3"], 0, f"{o['a']} ↔ {o['b']}"))
    overlapped = {frozenset((o["a"], o["b"])) for o in measure.get("overlaps", []) if o["volume_mm3"] > 0}
    for g in measure.get("gaps", []):
        if frozenset((g["a"], g["b"])) in overlapped:
            continue  # 겹침(L1)이 이미 더 큰 문제
        dx, dy, dz = (q - p for p, q in zip(g["p1"], g["p2"]))
        vertical = abs(dz) > (dx * dx + dy * dy) ** 0.5
        lim = gap_limit(g["a"], g["b"], vertical)
        if lim is None:
            continue
        items.append(item("MECH-S07", "L2" if g["d"] < lim else "ok", g["d"], lim,
                          f"{g['a']} ↔ {g['b']} ({'수직' if vertical else '수평'})"))
    for w in measure.get("walls", []):  # 261212 사용자: 벽 두께 미달은 통과시키지 않음 → L1
        items.append(item("MECH-S04", "L1" if w["min_mm"] < WALL_MIN else "ok", w["min_mm"], WALL_MIN,
                          f"{w['comp']} at {w.get('at')}"))
    dias, bolts = set(), sorted({b["comp"] for b in measure.get("bodies", []) if b["comp"].startswith("BOLT_")})
    for name in bolts:
        mt = BOLT_RE.match(name)
        if not mt:
            items.append(item("MECH-S08", "L2", name, "BOLT_M<d>x<l>_<규격>", f"{name}: 이름을 해석할 수 없음"))
            continue
        dias.add(float(mt[1]))
        std = mt[3]
        items.append(item("MECH-S09", "ok" if std == "ISO10642" else "L2", std, "ISO10642", name))
    if bolts:
        items.append(item("MECH-S08", "L2" if len(dias) > 1 else "ok", sorted(dias), "직경 1종",
                          ", ".join(bolts)))
    return {"items": items, "pass": not any(i["status"] == "L1" for i in items)}


def main(measure_path, out_path):
    sys.stdout.reconfigure(encoding="utf-8")
    res = evaluate(json.loads(Path(measure_path).read_text(encoding="utf-8")))
    Path(out_path).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for i in res["items"]:
        if i["status"] != "ok":
            print(i["status"], i["rule"], i["where"], i["value"], "한도", i["limit"])
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
