"""승인 부품의 수량별 실제 단가를 계산해 02-PCB/05-Datasheet/parts_cost_<req_id>.yaml로 쓴다 (설계 17장).

계산은 LLM이 아니라 이 스크립트가 한다. 부품 1개 기준이며 보드당 수량은 BOM 에이전트가 곱한다.
사용: python scripts/parts_cost.py <프로젝트 폴더> <parts_verified YAML 상대 경로>
"""
import os
import re
import sys
from pathlib import Path

import yaml

DS_DIR = "02-PCB/05-Datasheet"
PROTO_DEFAULT, PROD_DEFAULT = 5, 1000
SITES = ("eleparts", "lcsc", "digikey", "mouser")
FORMULA = ("B = max(N, MOQ); p(B) = qty <= B인 가장 큰 구간 단가(없으면 최소 구간); "
           "effective_unit = p(B) * B / N + (LCSC면 jlc_extended_fee_usd) / N; 원화 = USD * fx.usd_krw")


def _approved(p) -> bool:
    ap = p.get("approval") or {}
    return p.get("verdict") != "fail" and (ap.get("by") == "agent" or ap.get("decision") == "approved")


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _cell(site, s, n, fee, rate) -> dict:
    """구매처 한 곳의 수량 n 단가. 값이 없으면 effective_unit null + note."""
    breaks = [b for b in (s.get("price_breaks") or []) if _num(b.get("qty")) and _num(b.get("unit_price"))]
    if s.get("unresolved") or not breaks:
        return {"qty": n, "effective_unit": None, "effective_unit_krw": None, "note": "가격 정보 없음"}
    cur = s.get("currency")
    b = max(n, s.get("moq") or 1)
    fit = [x for x in breaks if x["qty"] <= b]
    p = (max(fit, key=lambda x: x["qty"]) if fit else min(breaks, key=lambda x: x["qty"]))["unit_price"]
    out = {"qty": n, "buy_qty": b, "break_price": p, "currency": cur}
    notes = []
    extra = 0
    if site == "lcsc":
        if _num(fee):
            if cur == "USD":
                extra = fee
            elif rate:
                extra = fee * rate
            else:
                notes.append("환율 없음: Extended 부품비 제외")
        elif fee is not None:
            notes.append("Extended 부품비 미확인: 제외")
    unit = p * b / n + extra / n
    out["effective_unit"] = round(unit, 4)
    if cur == "KRW":
        out["effective_unit_krw"] = round(unit, 4)
    elif cur == "USD" and rate:
        out["effective_unit_krw"] = round(unit * rate, 4)
    else:
        out["effective_unit_krw"] = None
        notes.append(f"원화 환산 불가 (통화 {cur}, 환율 {rate})")
    if notes:
        out["note"] = "; ".join(notes)
    return out


def compute(data: dict, proto_qty: int, prod_qty: int, only_approved: bool = True) -> dict:
    """{order_mpn: {site: {proto: {...}, prod: {...}}}} — 승인 부품, purchase가 있는 구매처만."""
    rate = (data.get("fx") or {}).get("usd_krw")
    rate = rate if _num(rate) and rate > 0 else None
    res = {}
    for p in data.get("parts") or []:
        if (only_approved and not _approved(p)) or p.get("verdict") == "fail" or not isinstance(p.get("purchase"), dict):
            continue
        fee = p.get("jlc_extended_fee_usd")
        sites = {}
        for site in SITES:
            s = p["purchase"].get(site)
            if isinstance(s, dict):
                sites[site] = {k: _cell(site, s, n, fee, rate) for k, n in (("proto", proto_qty), ("prod", prod_qty))}
        res[str(p.get("order_mpn") or p.get("mpn"))] = sites
    return res


def _first_int(v, default: int) -> int:
    # shortcut: "소량 10~100"처럼 범위면 첫 수(10)를 쓴다. spec에 정수 수량 필드가 생기면 그것을 읽도록 바꾼다
    if _num(v) and v >= 1:
        return int(v)
    m = re.search(r"\d+", str(v or ""))
    return int(m.group()) if m and int(m.group()) >= 1 else default


def quantities(project) -> tuple[int, int]:
    f = Path(project) / "00-Spec" / "spec.yaml"
    spec = (yaml.safe_load(f.read_text(encoding="utf-8")) if f.is_file() else None) or {}
    ov = spec.get("overview") if isinstance(spec.get("overview"), dict) else {}
    prod = spec.get("production") if isinstance(spec.get("production"), dict) else {}
    return _first_int(ov.get("quantity"), PROTO_DEFAULT), _first_int(prod.get("quantity_mass"), PROD_DEFAULT)


def write(project, rel) -> str:
    """판정 파일(rel)로 단가 파일을 쓰고 프로젝트 기준 상대 경로를 돌려준다."""
    root = Path(project)
    data = yaml.safe_load((root / rel).read_text(encoding="utf-8"))
    proto, prod = quantities(project)
    out = {"req_id": data.get("req_id"), "source": rel, "formula": FORMULA,
           "quantity": {"proto": proto, "prod": prod}, "fx": data.get("fx"),
           "parts": compute(data, proto, prod)}
    name = "parts_cost_" + re.sub(r"[^\w-]", "-", str(data.get("req_id"))) + ".yaml"
    f = root / DS_DIR / name
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".yaml.tmp")
    tmp.write_text(yaml.safe_dump(out, allow_unicode=True, sort_keys=False), encoding="utf-8")
    os.replace(tmp, f)
    return f"{DS_DIR}/{name}"


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    print(write(sys.argv[1], sys.argv[2]))
