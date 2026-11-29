"""AI 解讀的進入點：組提示詞 → 呼叫供應商（或 mock）→ 檢查清理 → 回傳台詞腳本。

老師有 analysis.md 時走兩步驟（第一次解盤）：
  1. 批命：AI 依完整知識寫出完整命盤分析（Markdown），直接當成報告
  2. 講盤：再把分析整理成逐句台詞（含點亮代號）
追問、或老師沒有 analysis.md 時，維持一步：直接產生台詞＋報告。
"""
from __future__ import annotations

from typing import Any

from .. import content
from . import highlights, mock, prompt, providers, schema


def read(teacher: str, *, chart: dict[str, Any], profile: dict[str, Any],
         answers: list[dict[str, Any]], followup: str | None = None,
         provider: providers.Provider | None = None, use_mock: bool | None = None) -> dict[str, Any]:
    if use_mock is None:
        use_mock = provider is None and providers.current() == "mock"
    if not use_mock:
        provider = provider or providers.get()  # 先檢查設定，設定有誤就不必往下算

    codes = highlights.codes(teacher, chart)
    exprs = content.persona(teacher)["profile"]["expressions"]

    if use_mock:
        raw = mock.build(teacher, chart, profile, followup)
        source = "mock"
    else:
        assert provider is not None
        two_step = not followup and content.teacher_analysis(teacher) and hasattr(provider, "write")
        if two_step:
            analysis = provider.write(system=prompt.analysis_system(teacher),
                                      user=prompt.analysis_user(chart=chart, profile=profile, answers=answers))
            raw = provider.generate(
                system=prompt.system_prompt(teacher, with_knowledge=False),
                user=prompt.script_user(analysis=analysis, profile=profile, codes=codes, expressions=exprs),
                # 代號清單不放進 schema（太大）；提示詞裡有清單，回來後 clean() 會過濾
                schema=schema.json_schema(codes, exprs, with_report=False, enums=False),
            )
            raw["report_markdown"] = analysis
        else:
            raw = provider.generate(
                system=prompt.system_prompt(teacher),
                user=prompt.user_prompt(chart=chart, profile=profile, answers=answers,
                                        codes=codes, expressions=exprs, followup=followup),
                schema=schema.json_schema(codes, exprs),
            )
        source = provider.name
    out = {**schema.clean(raw, codes, exprs), "source": source}
    calls = getattr(provider, "calls", None) if not use_mock else None
    if calls:
        out["usage"] = {
            "model": calls[-1]["model"],
            "calls": calls,
            "input_tokens": sum(c.get("input_tokens") or 0 for c in calls),
            "output_tokens": sum(c.get("output_tokens") or 0 for c in calls),
        }
    return out
