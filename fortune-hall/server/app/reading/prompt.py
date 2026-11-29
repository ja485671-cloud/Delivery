"""組合送給 AI 的提示詞：共同規則 + 老師人設 + 老師的 prompt.md + 技能知識 + 這次的盤與回答。"""
from __future__ import annotations

import json
from typing import Any

import yaml

from .. import content

LINE_COUNT = "25 到 35"


def _persona_brief(p: dict[str, Any]) -> str:
    brief = {
        "名字": p["name"],
        "主題": p["subject"],
        "人設": p["profile"],
        "解讀順序": p.get("reading", {}).get("order"),
    }
    return yaml.safe_dump(brief, allow_unicode=True, sort_keys=False)


def system_prompt(teacher: str, *, with_knowledge: bool = True) -> str:
    """講盤（台詞腳本）的系統提示詞。兩步驟模式下知識已經用在批命，這裡不再附上。"""
    p = content.persona(teacher)
    parts = [
        content.shared_rules().replace("{line_count}", LINE_COUNT),
        f"# 你扮演的老師\n\n```yaml\n{_persona_brief(p)}```",
        content.teacher_prompt(teacher),
    ]
    if with_knowledge:
        parts.append("# 命理知識（簡體，僅供依據）\n\n" + content.knowledge(teacher))
    return "\n\n".join(parts)


# ---------- 兩步驟：第一步「批命」寫完整分析，第二步再整理成台詞 ----------

def analysis_system(teacher: str) -> str:
    rules = content.shared_rules()
    common = "\n\n".join(s for h in ("語言", "依據", "分寸") if (s := content._section(rules, h)))
    return "\n\n".join([
        content.teacher_analysis(teacher) or "",
        "# 共同規則\n\n" + common,
        "# 命理知識（簡體，僅供依據）\n\n" + content.knowledge(teacher),
    ])


def analysis_user(*, chart: dict[str, Any], profile: dict[str, Any], answers: list[dict[str, Any]]) -> str:
    return "\n\n".join([
        "# 客人資料\n" + json.dumps(profile, ensure_ascii=False),
        "# 確認問題與客人的回答\n" + json.dumps(answers, ensure_ascii=False),
        "# 排盤結果\n" + json.dumps(chart, ensure_ascii=False),
        "請寫出完整的命盤分析（Markdown）。",
    ])


def script_user(*, analysis: str, profile: dict[str, Any], codes: list[str], expressions: list[str]) -> str:
    return "\n\n".join([
        "# 客人資料\n" + json.dumps(profile, ensure_ascii=False),
        "# 完整命盤分析（台詞的內容全部來自這裡）\n" + analysis,
        "# 可點亮代號（highlight 只能用這些）\n" + json.dumps(codes, ensure_ascii=False),
        "# 表情（expression 只能用這些）\n" + json.dumps(expressions, ensure_ascii=False),
        "請把這份分析整理成台詞腳本 JSON（只要 lines）。",
    ])


def section_user(*, section: str, body: str, lead: str | None, before: list[str], said: list[str],
                 first: bool, last: bool,
                 budget: int, profile: dict[str, Any], codes: list[str], expressions: list[str]) -> tuple[str, str]:
    """逐段解盤：分析寫完一段，就先把這一段整理成台詞（整場解盤由好幾段接起來）。
    回傳（共同前段, 這一段的工作）：共同前段每段都一樣，可以快取。"""
    if first:
        where = "這是整場解盤的**第一段**：第一句就直接說出總論（這張盤、這一局或這組牌的定性與傾向），不用寒暄。"
    else:
        where = ("前面已經講過：" + "、".join(before) + "。這一段**接著講**：不要再打招呼、不要用「接下來」"
                 "「再來看」這類串場開頭，直接進入這一段的重點。**前面念過的內容、解釋過的術語、說過的格局都不要再講一次**；"
                 "這一段如果大部分已經講過，就只講新的部分，句數可以少於建議數。")
    if last:
        where += "這是**最後一段**：最後一句用叮嚀收尾，並且只在這裡提一次「命理是參考」。"
    else:
        where += "這不是最後一段：不要收尾、不要說「命理是參考」，也不要用「星，不會說謊」這類結語。"
    # 前半段每段都一樣（可快取），後半段每段不同
    shared = ["# 客人資料\n" + json.dumps(profile, ensure_ascii=False),
              "# 可點亮代號（highlight 只能用這些）\n" + json.dumps(codes, ensure_ascii=False),
              "# 表情（expression 只能用這些）\n" + json.dumps(expressions, ensure_ascii=False)]
    if lead and not first:
        shared.append("# 這張盤的總論（背景，不要重講）\n" + lead)
    task = []
    if said:
        task.append("# 前面已經念過的台詞（不要重複）\n" + "\n".join(f"- {x}" for x in said))
    task += [
        f"# 這一段：{section}\n" + body,
        f"# 這次的工作\n整場解盤是一段一段接起來念的，你只負責「{section}」這一段。{where}\n"
        f"把這一段整理成 {budget} 句左右的台詞（最多 {budget + 1} 句），每句 20–70 字；"
        "內容只能來自這一段，具體的判斷都要保留。輸出台詞腳本 JSON（只要 lines）。",
    ]
    return "\n\n".join(shared), "\n\n".join(task)


def user_prompt(*, chart: dict[str, Any], profile: dict[str, Any], answers: list[dict[str, Any]],
                codes: list[str], expressions: list[str], followup: str | None = None) -> str:
    parts = [
        "# 客人資料\n" + json.dumps(profile, ensure_ascii=False),
        "# 確認問題與客人的回答\n" + json.dumps(answers, ensure_ascii=False),
        "# 排盤結果\n" + json.dumps(chart, ensure_ascii=False),
        "# 可點亮代號（highlight 只能用這些）\n" + json.dumps(codes, ensure_ascii=False),
        "# 表情（expression 只能用這些）\n" + json.dumps(expressions, ensure_ascii=False),
    ]
    if followup:
        parts.append("# 客人追問\n" + followup
                     + "\n\n這是解盤後的追問：台詞約 4 到 10 句，直接回答這個問題；report_markdown 寫這題的完整回答。")
    else:
        parts.append("請開始解盤，輸出台詞腳本 JSON。")
    return "\n\n".join(parts)
