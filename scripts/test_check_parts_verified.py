"""check_parts_verified 자체 검사. 사용: python scripts/test_check_parts_verified.py"""
import copy
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from check_parts_verified import check, rule_ids, PATH_PREFIX  # noqa: E402
from test_fixtures_parts import BASE, approved  # noqa: E402

CHECKER = Path(__file__).parent / "check_parts_verified.py"
assert PATH_PREFIX == "02-PCB/05-Datasheet/"
assert "PART-C10" in rule_ids() and "PART-S07" in rule_ids()
assert check(BASE) == [], check(BASE)
assert check(approved()) == [], check(approved())


def bad(mut):
    d = copy.deepcopy(BASE)
    mut(d)
    errs = check(d)
    assert errs, mut
    return errs


def good(mut):
    d = copy.deepcopy(BASE)
    mut(d)
    assert check(d) == [], check(d)


bad(lambda d: d["parts"][0].update(verdict="ok"))                                   # 1 enum
bad(lambda d: d["parts"][0].update(tier=None))                                      # 1 tier null, tier_reason 없음
bad(lambda d: d["parts"][0]["ratings"][0]["source"].pop("loc"))                     # 2 loc
bad(lambda d: d["parts"][0]["lcsc"]["source"].pop("date"))                          # 2 date
bad(lambda d: d["parts"][0]["specs"].append({"name": "X", "value": None}))          # 2 null, unresolved 없음
bad(lambda d: d["parts"][0]["stock"].pop("recheck"))                                # 3
bad(lambda d: d["parts"][0].update(verdict="conditional", conditions_note=None))    # 4
bad(lambda d: d["parts"][2].update(fail_reason=None))                               # 4
bad(lambda d: d["parts"][0].update(ratings=[]))                                     # 5
bad(lambda d: d["parts"][0]["ratings"][0].update(vs_condition="violation"))         # 6
bad(lambda d: d["parts"][2].update(approval={"by": "pending"}))                     # 7
bad(lambda d: d["parts"][0].update(approval={"by": "agent"}))                       # 8 핵심은 agent 불가
bad(lambda d: d["parts"][0].update(approval={"by": "user", "decision": "approved"}))  # 8 date 없음
bad(lambda d: d["parts"][0].update(alternatives=[]))                                # 8 대체·사유 없음
bad(lambda d: d["parts"][1].update(approval={"by": "pending"}))                     # 8-1
bad(lambda d: d["parts"][0]["lifecycle"].update(value="nrnd"))                      # 9
bad(lambda d: d["parts"][0].update(found_by=["gpt"]))                               # 선택 필드 형식
bad(lambda d: d.update(ranking=[{"mpn": "없는부품", "rank": 1, "reason": "x"}]))     # ranking mpn
bad(lambda d: d["parts"].__setitem__(0, "문자열"))                                   # 타입 오류도 오류 문구
bad(lambda d: d.update(parts="없음"))
bad(lambda d: d.pop("parts"))
bad(lambda d: d["parts"][0].update(ratings="x", specs=5, lifecycle="x"))
bad(lambda d: d["parts"][0].update(mpn=["a"]))                                 # 해시 불가 값도 예외 없이
bad(lambda d: d["parts"][0]["criteria"][0].update(id=["x"]))
bad(lambda d: d.update(ranking=[{"mpn": ["a"], "rank": 1, "reason": "x"}]))
# 16장
bad(lambda d: d["parts"][0]["criteria"].append({"id": "PART-C99", "result": "pass"}))
bad(lambda d: d["parts"][0]["criteria"][0].update(result="fail"))
bad(lambda d: d["parts"][0]["criteria"][0].update(result="warn"))
bad(lambda d: d["conditions"]["vin_min_V"].update({"from": "assumed"}))
bad(lambda d: d["conditions"]["vin_min_V"].pop("from"))
bad(lambda d: d["parts"][0]["specs"][0].update(read_from_graph=True))
bad(lambda d: d["parts"][0].pop("footprint"))
bad(lambda d: d["parts"][0].update(hand_solder="so-so"))
bad(lambda d: d["parts"][0]["price"]["prod"].pop("source"))
bad(lambda d: d["parts"][0]["distributors"].pop("eleparts"))
# datasheet.url 필수 (실행 2 문제 1)
bad(lambda d: d["parts"][1].pop("datasheet", None))                                 # pass 부품에 datasheet 없음
bad(lambda d: d["parts"][0].update(datasheet={"url": "ftp://x"}))
bad(lambda d: d["parts"][0].update(datasheet={"url": ""}))
bad(lambda d: d["parts"][0].update(datasheet="x"))
bad(lambda d: d["parts"][0].update(datasheet={"url": None, "unresolved": True}))    # note 없음
bad(lambda d: d["parts"][0].update(datasheet={"url": None, "unresolved": True, "note": "못 찾음"}))  # pass + unresolved

# 통과 사례
good(lambda d: d["parts"][2].pop("datasheet", None))                                # fail 부품은 면제
good(lambda d: d["parts"][0].update(verdict="conditional", conditions_note="예시",
                                    datasheet={"url": None, "unresolved": True, "note": "제조사 페이지 없음 (예시)"}))
good(lambda d: d["parts"][0].update(alternatives=[], alternatives_reason="대체 없음 (예시)"))
good(lambda d: d["parts"][0].update(tier=None, tier_reason="미확인 (예시)"))
good(lambda d: d["parts"][0].update(approval={"by": "user", "decision": "rejected", "date": "2026-12-01"}))
good(lambda d: d["parts"][0]["specs"].append({"name": "X", "value": None, "unresolved": True}))
good(lambda d: d["parts"][0]["criteria"][0].update(result="warn") or d["parts"][0].update(verdict="conditional", conditions_note="예시"))
good(lambda d: d.update(ranking=[{"mpn": "EXAMPLE-LDO-33", "rank": 1, "reason": "x"}], cross_check={"codex": "skip", "note": "x"}))

# CLI
with tempfile.TemporaryDirectory() as t:
    p = Path(t) / "x.yaml"
    p.write_text(yaml.safe_dump(BASE, allow_unicode=True), encoding="utf-8")
    assert subprocess.run([sys.executable, str(CHECKER), str(p)]).returncode == 0
    d = copy.deepcopy(BASE)
    d["parts"][0]["verdict"] = "ok"
    p.write_text(yaml.safe_dump(d, allow_unicode=True), encoding="utf-8")
    assert subprocess.run([sys.executable, str(CHECKER), str(p)], stdout=subprocess.DEVNULL).returncode == 1
print("OK")
