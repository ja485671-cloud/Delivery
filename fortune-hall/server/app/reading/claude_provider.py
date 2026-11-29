"""Claude（Anthropic）供應商。AI_PROVIDER=claude 時使用。

- 模型：環境變數 CLAUDE_MODEL（預設 claude-opus-5-5），思考深度 CLAUDE_EFFORT（預設 medium）
- 金鑰：ANTHROPIC_API_KEY（Windows 上可放在「使用者環境變數」，main.py 會讀）
- 長輸出用串流（避免逾時），開啟伺服器端 fallback：遇到安全分類器拒答時自動改由備用模型接手
"""
from __future__ import annotations

import json
import os
from typing import Any, Iterator

from .providers import ProviderError


class ClaudeProvider:
    name = "claude"

    def __init__(self, client: Any = None, model: str | None = None, effort: str | None = None) -> None:
        self.model = model or os.environ.get("CLAUDE_MODEL") or "claude-opus-5-5"
        self.effort = effort or os.environ.get("CLAUDE_EFFORT") or "medium"
        if client is None:
            if not os.environ.get("ANTHROPIC_API_KEY"):
                raise ProviderError("請設定 ANTHROPIC_API_KEY（Windows 使用者環境變數或 server/.env）")
            import anthropic
            client = anthropic.Anthropic()
        self.client = client
        self.calls: list[dict[str, Any]] = []   # 每次呼叫的用量，用來估算費用

    def _stream(self, *, system: str, user: str, output_format: dict[str, Any] | None = None,
                cache_prefix: str | None = None):
        output_config: dict[str, Any] = {"effort": self.effort}
        if output_format:
            output_config["format"] = output_format
        # 提示詞快取：系統提示詞（人設、規則、知識）每次都一樣；逐段整理時使用者訊息的前段也一樣
        cached = {"type": "ephemeral"}
        content: list[dict[str, Any]] = []
        if cache_prefix:
            content.append({"type": "text", "text": cache_prefix, "cache_control": cached})
        content.append({"type": "text", "text": user})
        return self.client.beta.messages.stream(
            model=self.model,
            max_tokens=64000,
            thinking={"type": "adaptive"},
            output_config=output_config,
            system=[{"type": "text", "text": system, "cache_control": cached}],
            messages=[{"role": "user", "content": content}],
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )

    def _run(self, *, system: str, user: str, output_format: dict[str, Any] | None = None,
             cache_prefix: str | None = None) -> str:
        try:
            with self._stream(system=system, user=user, output_format=output_format, cache_prefix=cache_prefix) as stream:
                msg = stream.get_final_message()
        except ProviderError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise friendly(exc) from exc
        return self._finish(msg)

    def write_stream(self, *, system: str, user: str, cancelled=lambda: False) -> Iterator[str]:
        """自由寫作，邊寫邊回傳文字片段（逐段解盤用：寫完一段就能先整理成台詞）。"""
        try:
            with self._stream(system=system, user=user) as stream:
                for text in stream.text_stream:
                    if cancelled():
                        return
                    yield text
                msg = stream.get_final_message()
        except ProviderError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise friendly(exc) from exc
        self._finish(msg)

    def _finish(self, msg: Any) -> str:
        u = msg.usage
        self.calls.append({"model": msg.model, "input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
                           "cache_read": getattr(u, "cache_read_input_tokens", None) or 0,
                           "cache_write": getattr(u, "cache_creation_input_tokens", None) or 0})
        if msg.stop_reason == "refusal":
            raise ProviderError("AI 拒絕回答這次的請求")
        if msg.stop_reason == "max_tokens":
            raise ProviderError("AI 的回答太長被截斷了")
        return "".join(b.text for b in msg.content if b.type == "text").strip()

    def write(self, *, system: str, user: str) -> str:
        """自由寫作（第一步：完整命盤分析，Markdown）。"""
        return self._run(system=system, user=user)

    def generate(self, *, system: str, user: str, schema: dict[str, Any],
                 cache_prefix: str | None = None) -> dict[str, Any]:
        """依 JSON Schema 輸出（第二步：台詞腳本）。cache_prefix：使用者訊息裡每次都一樣的前段（會快取）。"""
        text = self._run(system=system, user=user, cache_prefix=cache_prefix,
                         output_format={"type": "json_schema", "schema": schema})
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise ProviderError("AI 回傳的格式不正確") from exc


def friendly(exc: Exception) -> ProviderError:
    """把 Anthropic 的英文錯誤轉成給人看的中文；原始錯誤寫進伺服器紀錄，不顯示給客人。"""
    import logging

    logging.getLogger("fortune-hall").error("Claude API 錯誤：%r", exc)
    text = str(exc)
    status = getattr(exc, "status_code", None)
    if "credit balance" in text:
        return ProviderError("AI 服務的額度用完了，暫時無法解盤（管理者請到 Claude Console 的 Plans & Billing 儲值）")
    if status in (401, 403):
        return ProviderError("AI 服務的金鑰無效，暫時無法解盤（管理者請檢查 ANTHROPIC_API_KEY）")
    if status == 429:
        return ProviderError("現在解盤的人太多了，請過幾分鐘再試")
    if status and status >= 500 or "overloaded" in text.lower():
        return ProviderError("AI 服務暫時忙線，請稍後再試")
    if "timeout" in type(exc).__name__.lower() or "connection" in type(exc).__name__.lower():
        return ProviderError("連不上 AI 服務，請檢查網路後再試")
    return ProviderError("AI 服務暫時出了點問題，請稍後再試")
