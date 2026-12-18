"""PCB 검증 도구 (pcb-verify 에이전트). 설계: docs/superpowers/specs/2026-12-18-pcb-verify-design.md

  python scripts/pcb_verify.py rules [<fab.yaml>] -o <이름.kicad_dru> [--capability <yaml>]
  python scripts/pcb_verify.py drc <board.kicad_pcb> --work <작업 폴더> [--fab <fab.yaml>] [-o drc.json]

rules : shared/pcb/jlcpcb_capability.yaml + 제작 사양(fab.yaml: layers, outer_copper_oz. 없으면 기본 4층 1oz)으로
        KiCad 설계 규칙 파일을 만든다. pcb와 pcb-verify가 같이 쓴다.
drc   : 프로젝트 폴더를 <작업 폴더>/drc/에 복사하고, 복사본에 위 규칙 파일을 붙여 kicad-cli DRC를 돌린다.
        원본은 읽기만 한다. 위반을 종류별로 세어 JSON으로 낸다. 실크·글자는 L2, 라이브러리 비교는 정보, 나머지는 L1. L1이 없으면 종료 0, 있으면 1.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CAPABILITY = ROOT / "shared" / "pcb" / "jlcpcb_capability.yaml"
KICAD_CLI = Path(r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe")

# (규칙 이름, 기준값 키, 조건, 제약). 뒤에 오는 규칙이 앞의 것보다 우선한다 (KiCad 사용자 규칙)
RULES = [
    ("track width", "track_width", "A.Type == 'track'", "track_width"),
    ("clearance", "clearance", None, "clearance"),
    ("pad to track", "pad_to_track", "A.Type == 'pad' && B.Type == 'track'", "clearance"),
    ("smd pad to pad", "smd_pad_to_pad", "A.Type == 'pad' && B.Type == 'pad' && A.Pad_Type == 'SMD' && B.Pad_Type == 'SMD'", "clearance"),
    ("copper to edge", "copper_to_edge", None, "edge_clearance"),
    ("zone to edge", "zone_to_edge", "A.Type == 'zone'", "edge_clearance"),
    ("via hole", "via_hole", "A.Type == 'via'", "hole_size"),
    ("via diameter", "via_diameter", "A.Type == 'via'", "via_diameter"),
    ("pth annular", "pth_annular", "A.Type == 'pad'", "annular_width"),
    ("via annular", "via_annular", "A.Type == 'via'", "annular_width"),
    ("hole to hole", "via_hole_to_hole", None, "hole_to_hole"),
    ("pad hole to hole", "pad_hole_to_hole", "A.Type == 'pad' && B.Type == 'pad'", "hole_to_hole"),
    ("hole to track", "via_hole_to_track", None, "hole_clearance"),
    ("pth hole to track", "pth_hole_to_track", "A.Type == 'pad' && A.Pad_Type == 'Through-hole'", "hole_clearance"),
    ("silk to pad", "silk_to_pad", "A.Layer == '?.Silkscreen' && B.Type == 'pad'", "silk_clearance"),
    ("silk text height", "silk_height", "A.Layer == '?.Silkscreen'", "text_height"),
    ("silk text thickness", "silk_line", "A.Layer == '?.Silkscreen'", "text_thickness"),
]


# 제작 불량으로 이어지지 않는 종류: 실크·글자(L2), 라이브러리 비교(정보). 그 밖의 위반·미연결·회로 불일치는 L1
L2_TYPES = {"silk_overlap", "silk_over_copper", "silk_edge_clearance", "text_height", "text_thickness"}
INFO_TYPES = {"lib_footprint_issues", "lib_footprint_mismatch", "footprint_filters_mismatch"}
level = lambda t: "L2" if t in L2_TYPES else "info" if t in INFO_TYPES else "L1"


def limits(fab=None, capability=CAPABILITY):
    """제작 사양에 맞는 기준값 한 벌과 고른 프로필 이름"""
    cap = yaml.safe_load(Path(capability).read_text(encoding="utf-8"))
    f = {**cap["defaults"], **(yaml.safe_load(Path(fab).read_text(encoding="utf-8")) if fab else {})}
    key = f"{'2layer' if f['layers'] <= 2 else 'multilayer'}_{f['outer_copper_oz']:g}oz"
    if key not in cap["profiles"]:
        raise SystemExit(f"공정 능력 파일에 {key} 없음")
    return {**cap["common"], **cap["profiles"][key], **cap["user_hard"]}, key, cap["source"]


def rules_text(fab=None, capability=CAPABILITY):
    lim, key, src = limits(fab, capability)
    out = ["(version 1)", f"# pcb_verify.py rules가 만듦. 고치지 말 것. 기준: {Path(capability).name} {key} ({src['url']}, 조회 {src['checked']})"]
    for name, k, cond, cons in RULES:
        if lim.get(k) is None:
            continue
        c = f'\n  (condition "{cond}")' if cond else ""
        out.append(f'(rule "JLC {name} {lim[k]:g}"{c}\n  (constraint {cons} (min {lim[k]:g}mm)))')
    return "\n".join(out) + "\n", key


def cmd_rules(fab, out, capability):
    text, key = rules_text(fab, capability)
    Path(out).write_text(text, encoding="utf-8")
    print(json.dumps({"out": str(out), "profile": key, "rules": text.count("(rule ")}, ensure_ascii=False))


def cmd_drc(pcb, work, fab, out):
    pcb = Path(pcb)
    dst = Path(work) / "drc"
    shutil.copytree(pcb.parent, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns("*-backups", "~*", "*.lck", "_*"))
    text, key = rules_text(fab)
    (dst / pcb.with_suffix(".kicad_dru").name).write_text(text, encoding="utf-8")   # 복사본의 규칙만 바꾼다
    raw = dst / "drc_raw.json"
    r = subprocess.run([str(KICAD_CLI), "pcb", "drc", "--format", "json", "--severity-all", "--schematic-parity",
                        "--refill-zones", "-o", str(raw), str(dst / pcb.name)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if not raw.exists():
        raise SystemExit("kicad-cli DRC 실패: " + (r.stdout + r.stderr)[-800:])
    d = json.loads(raw.read_text(encoding="utf-8"))
    count = {}
    for sec in ("violations", "unconnected_items", "schematic_parity"):
        for v in d.get(sec) or []:
            k = (sec, v.get("type", ""), v.get("severity", ""))
            count[k] = count.get(k, 0) + 1
    res = {"board": pcb.name, "profile": key, "raw": str(raw), "kicad": d.get("kicad_version"),
           "total": {sec: len(d.get(sec) or []) for sec in ("violations", "unconnected_items", "schematic_parity")},
           "by_type": [{"section": s, "type": t, "severity": sv, "level": level(t), "count": n}
                       for (s, t, sv), n in sorted(count.items(), key=lambda x: -x[1])],
           "log": (r.stdout + r.stderr).strip()[-600:]}
    res["levels"] = {lv: sum(b["count"] for b in res["by_type"] if b["level"] == lv) for lv in ("L1", "L2", "info")}
    if out:
        Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 1 if res["levels"]["L1"] else 0


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8")   # Windows 기본(cp949)으로 내면 받는 쪽이 못 읽는다
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
    if argv[:1] == ["rules"] and "-o" in argv:
        fab = argv[1] if len(argv) > 1 and not argv[1].startswith("-") else None
        cmd_rules(fab, opt("-o"), opt("--capability", CAPABILITY))
    elif argv[:1] == ["drc"] and len(argv) >= 4 and "--work" in argv:
        sys.exit(cmd_drc(argv[1], opt("--work"), opt("--fab"), opt("-o")))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
