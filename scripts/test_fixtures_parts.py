"""parts_verified.yaml 시험용 기준 데이터. 값은 전부 가짜 예시다 (검증된 부품 정보 아님)."""
import copy

SRC = {"url": "https://example.com/ds.pdf", "loc": "p.3", "date": "2026-12-01"}
SRC_NOLOC = {"url": "https://example.com/page", "date": "2026-12-01"}

BASE = {
    "version": 1,
    "req_id": "R-20261201-0001",
    "conditions": {"vin_min_V": {"value": 3.0, "from": "spec", "path": "power.source"}},
    "parts": [
        {
            "mpn": "EXAMPLE-LDO-33", "manufacturer": "Example Inc.", "function": "3.3V LDO",
            "category": "ic", "core": True, "core_reason": "전원 IC",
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
            "price": {"proto": {"qty": 5, "unit_usd": 0.1, "source": dict(SRC_NOLOC)},
                      "prod": {"qty": 1000, "unit_usd": 0.05, "source": dict(SRC_NOLOC)},
                      "jlc_extended_fee_usd": 0},
            "distributors": {"eleparts": {"stock": 10, "price_krw": 100, "url": "https://example.com/e",
                                          "date": "2026-12-01", "recheck": True}},
            "criteria": [{"id": "PART-C10", "result": "pass", "detail": "예시", "source": dict(SRC)}],
            "rule_notes": [],
            "approval": {"by": "pending"},
        },
        {
            "mpn": "EXAMPLE-RES-10K", "manufacturer": "Example Inc.", "function": "10k 풀업",
            "category": "passive", "core": False, "verdict": "pass", "tier": 1,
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
