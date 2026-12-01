"""parts_verified.yaml 시험용 기준 데이터. 값은 전부 가짜 예시다 (검증된 부품 정보 아님)."""
import copy

SRC = {"url": "https://example.com/ds.pdf", "loc": "p.3", "date": "2026-12-01"}
SRC_NOLOC = {"url": "https://example.com/page", "date": "2026-12-01"}

def ele():
    return {"url": "https://example.com/e", "price_breaks": [{"qty": 1, "unit_price": 100}], "currency": "KRW",
            "stock": 10, "date": "2026-12-01", "recheck": True}


def lcsc():
    return {"url": "https://example.com/l", "code": "C00000", "price_breaks": [{"qty": 1, "unit_price": 0.1}],
            "currency": "USD", "moq": 5, "stock": 100, "date": "2026-12-01", "recheck": True}


def other(site):
    return {"url": f"https://example.com/{site}", "price_breaks": [{"qty": 1, "unit_price": 0.2}], "currency": "USD",
            "stock": 50, "date": "2026-12-01", "recheck": True}


def unres():
    return {"unresolved": True, "note": "예시: 조회 불가"}


def purchase():
    return {"eleparts": ele(), "lcsc": lcsc(), "digikey": other("dk"), "mouser": other("mo")}


BASE = {
    "version": 1,
    "req_id": "R-20261201-0001",
    "fx": {"usd_krw": 1400, "source": "https://example.com/fx", "date": "2026-12-01"},
    "conditions": {"vin_min_V": {"value": 3.0, "from": "spec", "path": "power.source"}},
    "parts": [
        {
            "mpn": "EXAMPLE-LDO-33", "manufacturer": "Example Inc.", "function": "3.3V LDO",
            "category": "ic", "core": True, "core_reason": "전원 IC",
            "part_class": "LDO", "order_mpn": "EXAMPLE-LDO-33DBVR", "purchase": purchase(), "jlc_extended_fee_usd": 0,
            "verdict": "pass", "conditions_note": None, "fail_reason": None,
            "tier": 1,
            "lifecycle": {"value": "active", "source": dict(SRC)},
            "lcsc": {"value": "C00000", "source": dict(SRC_NOLOC)},
            "jlc_class": {"value": "Basic", "source": dict(SRC_NOLOC), "recheck": True},
            "stock": {"value": 1000, "source": dict(SRC_NOLOC), "recheck": True},
            "datasheet": {"url": "https://example.com/ds.pdf", "version": "Rev X"},
            "ratings": [{"name": "Vin", "kind": "abs_max", "value": 6.5, "unit": "V",
                         "source": dict(SRC), "vs_condition": "ok"}],
            "specs": [{"name": "Iout_max", "value": 600, "unit": "mA", "source": dict(SRC)}],
            "alternatives": ["EXAMPLE-LDO-33B"],
            "package": {"name": "SOT-23-5", "size_mm": [2.9, 1.6, 1.1], "source": dict(SRC)},
            "footprint": {"kicad": "Package_TO_SOT_SMD:SOT-23-5", "note": "예시"},
            "hand_solder": "easy",
            "criteria": [{"id": "PART-C10", "result": "pass", "detail": "예시", "source": dict(SRC)}],
            "rule_notes": [],
            "approval": {"by": "pending"},
        },
        {
            "mpn": "EXAMPLE-RES-10K", "manufacturer": "Example Inc.", "function": "10k 풀업",
            "category": "passive", "core": False, "verdict": "pass", "tier": 1,
            "part_class": "Resistor", "order_mpn": "EXAMPLE-RES-10K-0603", "purchase": purchase(),
            "datasheet": {"url": "https://example.com/res.pdf"},
            "ratings": [], "specs": [], "approval": {"by": "agent"},
        },
        {
            "mpn": "EXAMPLE-BAD-1", "manufacturer": "Example Inc.", "function": "후보",
            "category": "passive", "core": False, "verdict": "fail", "fail_reason": "예시 탈락 사유",
            "tier": 1, "ratings": [], "specs": [], "approval": {"by": "none"},
        },
    ],
}


def approved():
    d = copy.deepcopy(BASE)
    d["parts"][0]["approval"] = {"by": "user", "decision": "approved", "date": "2026-12-01"}
    return d
