"""AI 供應商。用環境變數 AI_PROVIDER 切換：mock（預設，不花錢）、openai、claude。

每家實作 write()（自由寫作，兩步驟的第一步「批命」）與 generate()（依 JSON Schema 輸出台詞），
並把每次呼叫的用量記在 self.calls。Claude 的實作在 claude_provider.py。
"""
from __future__ import annotations

import json
import os
from typing import Any, Protocol


class Provider(Protocol):
    name: str

    def generate(self, *, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]: ...


class ProviderError(RuntimeError):
    pass


class OpenAIProvider:
    name = "openai"

    def __init__(self, client: Any = None, model: str | None = None) -> None:
        self.model = model or os.environ.get("OPENAI_MODEL")
        if not self.model:
            raise ProviderError("請在 server/.env 設定 OPENAI_MODEL（要用的模型名稱）")
        if client is None:
            if not os.environ.get("OPENAI_API_KEY"):
                raise ProviderError("請在 server/.env 設定 OPENAI_API_KEY")
            from openai import OpenAI
            client = OpenAI()
        self.client = client
        self.calls: list[dict[str, Any]] = []   # 每次呼叫的用量，用來估算費用

    def _record(self, resp: Any) -> None:
        usage = getattr(resp, "usage", None)
        if usage:
            self.calls.append({"model": self.model, "input_tokens": getattr(usage, "prompt_tokens", None),
                               "output_tokens": getattr(usage, "completion_tokens", None)})

    def write(self, *, system: str, user: str) -> str:
        """自由寫作（兩步驟的第一步：完整命盤分析）。"""
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        self._record(resp)
        return (resp.choices[0].message.content or "").strip()

    def generate(self, *, system: str, user: str, schema: dict[str, Any],
                 cache_prefix: str | None = None) -> dict[str, Any]:
        if cache_prefix:                       # OpenAI 會自動快取相同的前段，直接接在前面即可
            user = cache_prefix + "\n\n" + user
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            response_format={"type": "json_schema",
                             "json_schema": {"name": "reading_script", "strict": True, "schema": schema}},
        )
        self._record(resp)
        msg = resp.choices[0].message
        if getattr(msg, "refusal", None):
            raise ProviderError(f"AI 拒絕回答：{msg.refusal}")
        try:
            return json.loads(msg.content)
        except (TypeError, json.JSONDecodeError) as exc:
            raise ProviderError("AI 回傳的格式不正確") from exc


def current() -> str:
    return (os.environ.get("AI_PROVIDER") or "mock").strip().lower()


def get(name: str | None = None) -> Provider | None:
    """回傳 None 代表 mock 模式（由 mock.py 依盤面產生假台詞）。"""
    name = name or current()
    if name == "mock":
        return None
    if name == "openai":
        return OpenAIProvider()
    if name in ("claude", "anthropic"):
        from .claude_provider import ClaudeProvider
        return ClaudeProvider()
    raise ProviderError(f"不認得的 AI_PROVIDER：{name}（可用：mock、openai、claude）")
