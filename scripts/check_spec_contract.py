"""spec.yaml이 전달 계약(shared/contracts/spec.contract.yaml)을 지키는지 검사.
사용: python scripts/check_spec_contract.py <spec.yaml> [--json 결과.json]
      python scripts/check_spec_contract.py <spec.yaml> --functions   # 기능 목록(functions[]) 제안을 YAML로 출력
종료 코드: 0 = 메인이 받을 수 있음 (route·warn만 있음), 1 = block 있음 (요구사항 에이전트로 되돌림)
호출: 요구사항 스킬 4단계(승인 전), 메인 감독 에이전트(spec 수신 시)
"""
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "shared" / "contracts" / "spec.contract.yaml"
UNDECIDED = {"undecided", "accepted_undecided", "미정"}


def get(d, path):
    for k in path.split("."):
        if not isinstance(d, dict) or k not in d:
            return None, False
        d = d[k]
    return d, True


def value_of(node):
    return node.get("value") if isinstance(node, dict) and "value" in node else node


def is_empty(v):
    return v is None or v == "" or v == [] or v == {}


def is_undecided(node):
    if isinstance(node, dict) and node.get("state") in ("undecided", "accepted_undecided"):
        return True
    v = value_of(node)
    return isinstance(v, str) and (v in UNDECIDED or v.startswith("미정"))


def cond_true(spec, when):
    neg = "!~" in when
    path, needle = (s.strip() for s in when.split("!~" if neg else "~"))
    node, _ = get(spec, path)
    return (needle in str(value_of(node) or "")) != neg


def walk_inferred(node, path=""):
    """source: inferred 인 노드 경로 목록."""
    out = []
    if isinstance(node, dict):
        if node.get("source") == "inferred":
            out.append(path)
        for k, v in node.items():
            out += walk_inferred(v, f"{path}.{k}" if path else k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            out += walk_inferred(v, f"{path}[{i}]")
    return out


# 기능 원천: spec의 이 항목 하나마다 functions[] 어딘가의 from에 실려야 한다 (계약 v6). 값 = needs 기본값
FN_SOURCES = {
    "firmware.features": ["fw"], "power.charging": ["hw"],
    "outputs.indicators": ["hw", "fw"], "outputs.display": ["hw", "fw"], "outputs.actuators": ["hw", "fw"],
    "sensors.list": ["hw", "fw"], "comms.wired": ["hw", "fw"], "comms.wireless": ["hw", "fw"],
    "power.battery": ["hw", "mech"], "firmware.update": ["fw"], "mechanical.concept": ["mech"],
}
FN_SINGLE = {"outputs.display", "power.battery", "firmware.update", "mechanical.concept"}  # 값이 목록이어도 기능 하나
NEEDS = {"hw", "mech", "fw"}


def fn_empty(v):
    """기능으로 만들지 않는 빈 항목: null·빈 글·[]·{}·없음·[없음]·값이 모두 빈 맵(source·note 제외)."""
    v = value_of(v)
    if isinstance(v, dict):
        return all(fn_empty(x) for k, x in v.items() if k not in ("source", "note"))
    if isinstance(v, list):
        return all(fn_empty(x) for x in v)
    return v in (None, "", "없음")


def function_sources(spec):
    """[(spec 경로, 이름, needs 기본값)] — 정해진 순서."""
    out = []
    for path, needs in FN_SOURCES.items():
        v = value_of(get(spec, path)[0])
        items = [(path, v)] if path in FN_SINGLE or not isinstance(v, list) else [(f"{path}[{i}]", x) for i, x in enumerate(v)]
        for p, x in items:
            if fn_empty(x):
                continue
            x = value_of(x)
            name = next((str(x[k]) for k in ("type", "part", "summary", "value") if x.get(k)), p) if isinstance(x, dict) else p if isinstance(x, list) else str(x)
            out.append((p, name, needs))
    return out


def check_functions(spec, r):
    fns = spec.get("functions")
    if not isinstance(fns, list):
        if fns:  # 없음·빈 값은 계약 필드 검사가 이미 block
            r["block"].append({"path": "functions", "why": "목록이 아님", "owner": "requirements"})
        return
    srcs = function_sources(spec)
    valid, have = {p for p, _, _ in srcs}, set()
    for i, f in enumerate(fns):
        fr, nd = (f.get("from"), f.get("needs")) if isinstance(f, dict) else (None, None)
        ok = (isinstance(fr, list) and fr and all(isinstance(p, str) for p in fr)
              and isinstance(nd, list) and nd and all(isinstance(n, str) and n in NEEDS for n in nd))
        if not ok:
            r["block"].append({"path": f"functions[{i}]", "why": "항목은 맵, from은 비지 않은 spec 경로 목록, needs는 hw·mech·fw 중 하나 이상", "owner": "requirements"})
            continue
        have |= set(fr)
        if bad := [p for p in fr if p not in valid]:
            r["block"].append({"path": f"functions[{i}]", "why": f"from에 기능 원천이 아닌 경로: {', '.join(bad)}", "owner": "requirements"})
    for p, name, _ in srcs:
        if p not in have:
            r["block"].append({"path": p, "why": f"functions[] 어디의 from에도 없음 ({name})", "owner": "requirements"})


def check(spec, contract):
    r = {"contract_version": contract["contract_version"], "block": [], "route": [], "allow": [], "warn": [], "inferred": []}
    cv = (spec.get("meta") or {}).get("contract_version")
    if cv is None:
        cv = 1  # 계약 도입 전·v1 spec은 버전 표시가 없음
    if cv != contract["contract_version"]:
        r["block"].append({"path": "meta.contract_version", "why": f"spec v{cv} ≠ 계약 v{contract['contract_version']}", "owner": "requirements"})

    for f in contract["fields"]:
        if "when" in f and not cond_true(spec, f["when"]):
            continue
        node, present = get(spec, f["path"])
        v = value_of(node)
        if present and is_undecided(node):  # 명시적 미정이 빈 값보다 우선
            action, why = f.get("on_undecided", f["on_missing"]), "미정"
        elif not present or (is_empty(v) and not (f.get("allow_empty") and isinstance(v, list))):
            action, why = f["on_missing"], "값 없음"
        elif "equals" in f and v != f["equals"]:
            action, why = "block", f"{v!r} (필요: {f['equals']!r})"
        else:
            for i, e in enumerate(v if f.get("each_requires") and isinstance(v, list) else []):
                miss = [k for k in f["each_requires"] if isinstance(e, dict) and is_empty(e.get(k))]
                if miss:
                    r[f["on_missing"]].append({"path": f"{f['path']}[{i}]", "why": f"{', '.join(miss)} 없음", "owner": f["owner"]})
            continue
        r[action].append({"path": f["path"], "why": why, "owner": f["owner"]})

    for c in spec.get("consistency_checks") or []:   # 모순 등록부
        if c.get("result") == "fail":
            r["block"].append({"path": "consistency_checks", "why": f"모순 미해결: {c.get('check')}", "owner": "user"})
    for i, o in enumerate(spec.get("open_items") or []):  # 누락 등록부
        o = o if isinstance(o, dict) else {}
        miss = [k for k in ("item", "needed_by") if not o.get(k)]
        if miss and not (o.get("item") and o.get("state") == "accepted_undecided"):
            r["warn"].append({"path": f"open_items[{i}]", "why": f"{', '.join(miss)} 없음"})
    for i, s in enumerate(spec.get("sources") or []):
        s = s if isinstance(s, dict) else {}
        miss = [k for k in ("claim", "url") if not s.get(k)]
        if miss:
            r["block"].append({"path": f"sources[{i}]", "why": f"{', '.join(miss)} 없음", "owner": "requirements"})
        elif not s.get("retrieved"):
            r["warn"].append({"path": f"sources[{i}]", "why": "retrieved(조회일) 없음"})
    check_functions(spec, r)
    r["inferred"] = walk_inferred(spec)
    return r


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    spec = yaml.safe_load(Path(args[0]).read_text(encoding="utf-8")) or {}
    if "--functions" in args:
        print(yaml.safe_dump([{"function": n, "from": [p], "needs": list(nd)} for p, n, nd in function_sources(spec)],
                             allow_unicode=True, sort_keys=False, default_flow_style=None, width=200), end="")
        return
    contract = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
    r = check(spec, contract)
    r["accepted"] = not r["block"]
    for k in ("block", "route", "allow", "warn"):
        for e in r[k]:
            print(f"[{k.upper():5}] {e['path']}: {e['why']}" + (f"  → {e['owner']}" if e.get("owner") else ""))
    print(f"[INFER] source: inferred {len(r['inferred'])}건 (확인 필요로 전달)")
    print("결과:", "수신 가능" if r["accepted"] else "되돌림 (block 있음)")
    if "--json" in args:
        out = Path(args[args.index("--json") + 1])
        out.parent.mkdir(parents=True, exist_ok=True)  # 새 프로젝트엔 98-Bus/main/이 아직 없다
        out.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    sys.exit(0 if r["accepted"] else 1)


if __name__ == "__main__":
    main()
