"""台詞腳本的格式：給 AI 的 JSON Schema，以及回來之後的檢查與清理。"""
from __future__ import annotations

from typing import Any


def json_schema(codes: list[str], expressions: list[str], *, with_report: bool = True,
                enums: bool = True) -> dict[str, Any]:
    """with_report=False：兩步驟模式，報告直接用第一步的分析。
    enums=False：不把代號清單寫進 schema（代號很多時避免 schema 太大；回來後 clean() 仍會過濾）。"""
    highlight_items: dict[str, Any] = {"type": "string", "enum": codes} if enums else {"type": "string"}
    expression: dict[str, Any] = {"type": "string", "enum": expressions} if enums else {"type": "string"}
    props: dict[str, Any] = {
        "lines": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["say", "highlight", "expression"],
                "properties": {
                    "say": {"type": "string"},
                    "highlight": {"type": "array", "items": highlight_items},
                    "expression": expression,
                },
            },
        },
    }
    if with_report:
        props["report_markdown"] = {"type": "string"}
    return {
        "type": "object",
        "additionalProperties": False,
        "required": list(props),
        "properties": props,
    }


def clean(raw: dict[str, Any], codes: list[str], expressions: list[str]) -> dict[str, Any]:
    """不合法的點亮代號直接丟掉、不合法的表情改成 idle，確保前端不會壞。"""
    allowed = set(codes)
    default_expr = "idle" if "idle" in expressions else expressions[0]
    lines = []
    for line in raw.get("lines") or []:
        say = str(line.get("say") or "").strip()
        if not say:
            continue
        expr = line.get("expression")
        lines.append({
            "say": say,
            "highlight": [h for h in line.get("highlight") or [] if h in allowed],
            "expression": expr if expr in expressions else default_expr,
        })
    if not lines:
        raise ValueError("AI 沒有產生任何台詞")
    return {"lines": lines, "report_markdown": str(raw.get("report_markdown") or "").strip()}
