"""Fusion 스크립트에 인라인되는 조각 (run_fusion이 텍스트로 붙임, 직접 import하지 않음)."""


def new_agent_doc():
    import adsk.core
    doc = adsk.core.Application.get().documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    doc.attributes.add("hw-agent", "owner", "mech")  # D23: 에이전트 소유 표시. 없는 문서는 사용자 문서로 보고 건드리지 않는다
    return doc
