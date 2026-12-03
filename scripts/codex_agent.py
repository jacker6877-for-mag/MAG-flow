"""Codex 실행 래퍼. 실행: python codex_agent.py <project> <req_id> <task_id>

codex exec로 부품 후보를 독립 탐색시켜 02-PCB/_temp/<부모 req_id>/codex_candidates.yaml 로 저장하고
99-Agent/<task_id>.json 결과를 쓴다. stdout은 {"total_cost_usd": null} 한 줄뿐이다.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

import bus_core
import bus_flow

TIMEOUT = 900


def build_prompt(req: dict, pre: str) -> str:
    inputs = "\n".join(f"- {pre}/{i['path']}" for i in req.get("inputs", []))
    return (
        f"목표: {req['goal']}\n입력 파일(spec 등):\n{inputs}\n\n"
        "위 파일을 읽고 부품 후보를 독립적으로 탐색한다. 웹 검색으로 데이터시트를 직접 확인한다.\n"
        "- 후보는 2~4개.\n"
        "- 후보마다 mpn, manufacturer, reason, specs[{name, value, unit, source{url, loc, date}}]를 쓴다.\n"
        "- 후보마다 order_mpn(구매 때 입력하는 주문 품번), part_class(LDO·Buck·MCU 같은 분류), datasheet_url, "
        "purchase{eleparts, lcsc, digikey, mouser}(아는 구매 링크만, 모르면 생략)도 쓴다.\n"
        "- 찾지 못한 값은 value: null 과 unresolved: true 로 표시한다. 추측 금지.\n"
        "- 주문 금지: 구매·결제·주문을 하지 않는다.\n"
        "출력은 ```yaml 블록 하나이며 최상위 키는 candidates: (목록)이다. 다른 설명은 블록 밖에 짧게만 쓴다.\n"
    )


def parse_output(text: str):
    blocks = re.findall(r"```ya?ml\s*\n(.*?)```", text, re.S)
    if not blocks:
        return None
    try:
        data = yaml.safe_load(blocks[-1])
    except yaml.YAMLError:
        return None
    if isinstance(data, dict) and isinstance(data.get("candidates"), list):
        return data
    return None


def CODEX_CMD(prompt: str, last_msg: Path) -> list:
    """codex exec 명령. 프롬프트는 stdin(마지막 "-")으로 준다."""
    exe = bus_flow.codex_exe()
    if exe is None:
        raise FileNotFoundError("codex 실행 파일 없음")
    return [exe, "exec", "--skip-git-repo-check", "-s", "read-only", "--ephemeral", "--strict-config",
            "-c", 'web_search="live"', "-o", str(last_msg), "-"]


def _write(project: Path, task_id: str, status: str, summary: str, artifacts=None) -> None:
    res = {"task_id": task_id, "agent": "codex", "status": status, "summary": summary,
           "created": bus_core._now()}
    if artifacts:
        res["artifacts"] = artifacts
    out = project / "99-Agent" / f"{task_id}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")


def _run(project: Path, req: dict, work: Path):
    """(후보 dict, 실패 사유). 성공이면 사유 None."""
    last_msg = work / "codex_last_message.txt"
    last_msg.unlink(missing_ok=True)
    prompt = build_prompt(req, bus_flow._prefix(project))
    try:
        cmd = CODEX_CMD(prompt, last_msg)
        with open(work / "codex.log", "w", encoding="utf-8", errors="replace") as log:
            proc = subprocess.run(cmd, input=prompt, text=True, encoding="utf-8", stdout=log,
                                  stderr=subprocess.STDOUT, cwd=bus_flow.REPO, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, f"codex 시간 초과({TIMEOUT}초)"
    except OSError as e:
        return None, str(e)
    if proc.returncode != 0:
        return None, f"codex 종료 코드 {proc.returncode} (로그: {work / 'codex.log'})"
    try:
        text = last_msg.read_text(encoding="utf-8", errors="replace")  # 깨진 바이트 하나로 결과 전체를 잃지 않는다
    except OSError:
        return None, "codex 마지막 메시지 파일 없음"
    data = parse_output(text)
    return (data, None) if data else (None, "codex 출력에서 candidates yaml 블록을 읽지 못함")


def main(project: Path, req_id: str, task_id: str) -> int:
    try:  # 요청 파일이 깨져도 결과 JSON은 남긴다
        req = bus_core.load(project, req_id)
        work = project / "02-PCB" / "_temp" / (req.get("parent") or req_id)
        work.mkdir(parents=True, exist_ok=True)
        data, why = _run(project, req, work)
    except Exception as e:
        data, why = None, f"요청 처리 오류: {e!r}"
    if why:
        _write(project, task_id, "failed", why)
    else:
        cand = work / "codex_candidates.yaml"
        cand.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
        _write(project, task_id, "done", f"Codex 후보 {len(data['candidates'])}개",
               [{"type": "codex_candidates_yaml", "path": cand.relative_to(project).as_posix(),
                 "summary": "Codex 독립 탐색 후보"}])
    print(json.dumps({"total_cost_usd": None}))
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), sys.argv[2], sys.argv[3]))
