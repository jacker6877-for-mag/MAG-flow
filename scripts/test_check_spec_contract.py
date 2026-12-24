"""check_spec_contract 자체 검사. 기준 데이터: test-product spec v2 (+ 계약 v2 필수값 합성).
사용: python scripts/test_check_spec_contract.py
"""
import copy
import sys
import zipfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
import check_spec_contract as c  # noqa: E402

# 기준 데이터는 계약 도입 전 spec v2 (보관본). 현재 spec.yaml은 v3로 바뀌었으므로 쓰지 않는다
SPEC_ZIP = Path(__file__).resolve().parent.parent / "projects/test-product/00-Spec/_archive/261127_spec_v2.zip"
raw = yaml.safe_load(zipfile.ZipFile(SPEC_ZIP).read("spec.yaml").decode("utf-8"))
con = yaml.safe_load(c.CONTRACT.read_text(encoding="utf-8"))
# v2 원본(계약 v1 시절)은 v2 필수 필드가 없어 되돌려져야 한다
assert {e["path"] for e in c.check(raw, con)["block"]} >= {"meta.contract_version", "power.protection", "sensors.list[0]"}
# 기준 데이터: v2 + 계약 v2 필수값 (합성 — 실제 spec 파일은 바꾸지 않음)
spec = copy.deepcopy(raw)
spec["meta"]["contract_version"] = con["contract_version"]
spec["power"]["protection"] = [{"type": "ESD", "where": "포고핀"}, {"type": "역극성", "where": "VIN"}]
for sn in spec["sensors"]["list"]:
    sn.update(range="x", accuracy="y", interval_s=5)
spec["pcb"] = {"special_signals": ["없음"], "max_internal_V": {"value": "DC 5V", "ac_mains": False}}
spec["firmware"].update(fault_handling=["워치독", "브라운아웃"], debug_lock="읽기 보호")
spec["certification"].update(standards=[{"name": "KS C 9832"}], mandatory_cert="없음")
spec["production"]["parts_policy"] = ["JLCPCB Basic 우선"]
spec["functions"] = [{"function": n, "from": [p], "needs": nd} for p, n, nd in c.function_sources(spec)]
assert spec["functions"], "기준 spec에서 기능 원천이 나와야 함"


def mut(fn):
    s = copy.deepcopy(spec)
    fn(s)
    return c.check(s, con)


assert not c.check(spec, con)["block"], "필수값을 채운 v2는 block 없어야 함"
assert any(e["path"] == "sensors.list[0]" for e in mut(lambda s: s["sensors"]["list"][0].pop("accuracy"))["block"])
assert not mut(lambda s: s["power"].update(protection=["없음"]))["block"], "명시적 없음은 허용"
assert any("모순" in e["why"] for e in mut(lambda s: s["consistency_checks"].append({"check": "x", "result": "fail"}))["block"])
assert mut(lambda s: s["meta"].update(status="draft"))["block"][0]["path"] == "meta.status"
assert mut(lambda s: s["meta"].update(contract_version=99))["block"][0]["path"] == "meta.contract_version"
assert any(e["path"] == "comms.host_link" for e in mut(lambda s: s["comms"].pop("host_link"))["block"])
assert any(e["path"] == "mcu.family" for e in mut(lambda s: s["mcu"].update(family={"value": None, "state": "undecided"}))["route"])
assert any(e["path"].startswith("sources") for e in mut(lambda s: s["sources"].append({"claim": "x"}))["block"])
assert {e["path"] for e in c.check(raw, con)["block"]} >= {"pcb.special_signals", "firmware.debug_lock", "certification.standards"}
assert not any(e["path"].startswith("certification.") for e in mut(lambda s: s["certification"].update(market=["내부용"], standards=[], mandatory_cert=""))["block"]), "내부용은 규격 검사 안 함"
assert any(e["path"] == "certification.standards" for e in mut(lambda s: s["certification"].update(standards="미정"))["route"])
assert any(e["path"] == "verification.calibration" for e in c.check(spec, con)["route"]), "센서 있으면 교정 route"
assert not any(e["path"] == "verification.calibration" for e in mut(lambda s: s["sensors"].update(list=["없음"]))["route"]), "센서 없으면 교정 검사 안 함"
assert any(e["path"] == "production.parts_policy" for e in mut(lambda s: s["production"].pop("parts_policy"))["block"])
# mechanical.inputs (사용자 보유 기구·배치 파일, D12)는 없으면 mech로 route
assert any(e["path"] == "mechanical.inputs" and e["owner"] == "mech" for e in mut(lambda s: s["mechanical"].pop("inputs", None))["route"])
# 기능 목록 (계약 v6): 없으면 block, 원천 항목이 from에서 빠지면 block, needs 값이 틀리면 block, 합친 기능은 허용
assert any(e["path"] == "functions" for e in mut(lambda s: s.pop("functions"))["block"])
lost = spec["functions"][0]["from"][0]
assert any(e["path"] == lost for e in mut(lambda s: s["functions"].pop(0))["block"])
assert any(e["path"] == "functions[0]" for e in mut(lambda s: s["functions"][0].update(needs=["pcb"]))["block"])
assert not mut(lambda s: s.update(functions=[{"function": "전부", "from": [p for f in s["functions"] for p in f["from"]], "needs": ["hw"]}]))["block"]
assert not any(p.startswith("power.protection") for p, _, _ in c.function_sources(spec)), "보호는 기능이 아니라 제약"
assert any(e["path"] == "functions" for e in mut(lambda s: s.update(functions="x"))["block"]), "목록이 아니면 block"
assert any(e["path"] == "functions[0]" for e in mut(lambda s: s["functions"][0]["from"].append("power.rails"))["block"]), "원천이 아닌 경로"
assert any(e["path"] == "functions[0]" for e in mut(lambda s: s["functions"][0].update(needs=[]))["block"])
assert [p for p, _, _ in c.function_sources({"comms": {"wireless": {"value": ["WiFi", "없음"]}}, "outputs": {"display": {"value": ["없음"]}}})] == ["comms.wireless[0]"]
print("ok 25/25")
