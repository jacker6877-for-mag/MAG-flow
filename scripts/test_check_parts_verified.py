"""check_parts_verified 자체 검사. 사용: python scripts/test_check_parts_verified.py"""
import copy
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from check_parts_verified import check, rule_ids, PATH_PREFIX  # noqa: E402
from test_fixtures_parts import BASE, approved, unres, lcsc, other  # noqa: E402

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
# datasheet.url 필수 (실행 2 문제 1)
bad(lambda d: d["parts"][1].pop("datasheet", None))                                 # pass 부품에 datasheet 없음
bad(lambda d: d["parts"][0].update(datasheet={"url": "ftp://x"}))
bad(lambda d: d["parts"][0].update(datasheet={"url": ""}))
bad(lambda d: d["parts"][0].update(datasheet="x"))
bad(lambda d: d["parts"][0].update(datasheet={"url": None, "unresolved": True}))    # note 없음
bad(lambda d: d["parts"][0].update(datasheet={"url": None, "unresolved": True, "note": "못 찾음"}))  # pass + unresolved

# 커넥터 중분류·조합 (pairs)
bad(lambda d: d["parts"][0].update(subclass="Weird"))                               # subclass enum
good(lambda d: d["parts"][0].update(subclass="USB-C"))
bad(lambda d: d.update(pairs=[{"id": "P1", "function": "speaker", "mpns": [d["parts"][0]["mpn"], "없는부품"]}]))  # pair mpn은 parts 안
bad(lambda d: d.update(pairs=[{"id": "P1", "function": "speaker", "mpns": [d["parts"][0]["mpn"]]}]))           # 둘 이상
bad(lambda d: d.update(pairs="x"))
good(lambda d: d.update(pairs=[{"id": "P1", "function": "speaker", "mpns": [d["parts"][0]["mpn"], d["parts"][1]["mpn"]]}]))
bad(lambda d: (d.update(pairs=[{"id": "P1", "function": "speaker", "mpns": [d["parts"][0]["mpn"], d["parts"][1]["mpn"]]}]),  # 한쪽만 거절
               d["parts"][0].update(approval={"by": "user", "decision": "rejected", "date": "2026-12-06"}),
               d["parts"][1].update(approval={"by": "user", "decision": "approved", "date": "2026-12-06"})))
bad(lambda d: d.update(pairs=[{"id": "P1", "function": "s", "mpns": [d["parts"][0]["mpn"]] * 2}]))   # 중복 mpn
bad(lambda d: d.update(pairs=[{"id": "../x", "function": "s", "mpns": [d["parts"][0]["mpn"], d["parts"][1]["mpn"]]}]))  # id 문자
bad(lambda d: d.update(pairs=[{"id": "P1", "function": "s", "mpns": [d["parts"][0]["mpn"], d["parts"][1]["mpn"]]},
                              {"id": "P2", "function": "s", "mpns": [d["parts"][0]["mpn"], d["parts"][2]["mpn"]]}]))  # 한 부품 두 조합
from check_parts_verified import connector_subclass_missing  # noqa: E402
assert connector_subclass_missing({"parts": [{"mpn": "A", "part_class": "Connector"}]}) == ["A"]
assert connector_subclass_missing({"parts": [{"mpn": "A", "part_class": "Connector", "subclass": "FPC"}, {"mpn": "B", "part_class": "LDO"}]}) == []

# 17장: 분류·주문 품번·구매처·환율
def P(d, i=0):
    return d["parts"][i]


def pur(d, i=0):
    return d["parts"][i]["purchase"]


bad(lambda d: P(d).pop("part_class"))
bad(lambda d: P(d).update(part_class="Foo"))
bad(lambda d: P(d).pop("order_mpn"))
bad(lambda d: P(d).update(order_mpn="  "))
bad(lambda d: P(d, 1).pop("purchase"))
bad(lambda d: pur(d).pop("mouser"))
bad(lambda d: P(d).update(purchase="x"))
bad(lambda d: pur(d)["eleparts"].update(url="ftp://x"))
bad(lambda d: pur(d)["eleparts"].update(price_breaks=[{"qty": 0, "unit_price": 1}]))
bad(lambda d: pur(d)["eleparts"].update(price_breaks=[{"qty": 1, "unit_price": 0}]))
bad(lambda d: pur(d)["eleparts"].update(currency="EUR"))
bad(lambda d: pur(d)["eleparts"].update(moq=0))
bad(lambda d: pur(d)["eleparts"].pop("recheck"))
bad(lambda d: pur(d)["lcsc"].update(code="X1"))
bad(lambda d: pur(d)["digikey"].update(unresolved=True, note=""))
bad(lambda d: d.pop("fx"))                                                          # USD 가격 있는데 fx 없음
bad(lambda d: d["fx"].update(usd_krw=0))
bad(lambda d: P(d).update(jlc_extended_fee_usd=-1))
bad(lambda d: P(d)["datasheet"].update(copy_url="ftp://x"))
bad(lambda d: pur(d).update(eleparts=unres(), lcsc=unres()))                        # 엘레파츠·LCSC 없음, DigiKey 링크는 있어도 pass 불가
bad(lambda d: pur(d).update(eleparts=unres(), lcsc=unres(), digikey=unres(), mouser=unres())
    or P(d).update(verdict="conditional", conditions_note="예시"))                  # 넷 다 없음
bad(lambda d: pur(d).update(eleparts=unres(), lcsc=unres())
    or P(d).update(verdict="conditional", conditions_note="예시", datasheet=P(d)["datasheet"])
    or pur(d).update(digikey=unres(), mouser=unres()))                              # 링크 하나도 없음
bad(lambda d: pur(d)["eleparts"].update(price_breaks=[]) or pur(d).update(lcsc=unres()))  # 가격 빔 + LCSC 없음
bad(lambda d: pur(d, 1).update(mouser=unres()))                                     # pass인데 unresolved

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

good(lambda d: pur(d).update(mouser=unres()) or P(d).update(verdict="conditional", conditions_note="예시"))
good(lambda d: pur(d).update(eleparts=unres(), digikey=unres(), mouser=unres())
     or P(d).update(verdict="conditional", conditions_note="예시"))                 # 엘레파츠 없음 + LCSC 링크
good(lambda d: pur(d).update(eleparts=unres(), lcsc=unres(), mouser=unres())
     or P(d).update(verdict="conditional", conditions_note="예시"))                 # 둘 다 없음 + DigiKey 링크
good(lambda d: pur(d)["eleparts"].update(price_breaks=[]) or P(d).update(verdict="conditional", conditions_note="예시"))
good(lambda d: [pur(d).update({k: dict(other(k), currency="KRW")}) for k in ("eleparts", "digikey", "mouser")]
     or pur(d).update(lcsc=dict(lcsc(), currency="KRW")) or d.pop("fx"))              # USD 없으면 fx 불필요
good(lambda d: P(d).update(jlc_extended_fee_usd={"unresolved": True, "note": "예시"}))
good(lambda d: P(d)["datasheet"].update(copy_url="https://example.com/copy.pdf"))
good(lambda d: P(d, 2).update(part_class=None, purchase=None))                      # fail 부품은 면제

# 선정 과정 considered[] (설계 18장 Q4)·승인 메모
def cons(d, **kw):
    d["considered"] = [dict(mpn=p["mpn"], manufacturer="x", found_by="claude", outcome="candidate", reason="r") for p in d["parts"]]
    d["considered"][0].update(kw)
    return d
good(lambda d: cons(d))
good(lambda d: cons(d)["considered"].append(dict(mpn="OTHER", found_by="codex", outcome="excluded", reason="EOL")))
assert any("found_by" in m for m in bad(lambda d: cons(d, found_by="gpt")))
assert any("candidate로 없음" in m for m in bad(lambda d: cons(d, outcome="excluded")))
assert any("considered[0]" in m for m in bad(lambda d: cons(d, reason="")))
assert any("문자열" in m and "따옴표" in m for m in bad(lambda d: d.update(considered=cons(d)["considered"] + [dict(mpn=2042811100, manufacturer="M", found_by="claude", outcome="excluded", reason="r")])))
bad(lambda d: d.update(considered={"mpn": "x"}))
good(lambda d: P(d)["approval"].update(note="5V 상시전원용"))
bad(lambda d: P(d)["approval"].update(note=3))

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
