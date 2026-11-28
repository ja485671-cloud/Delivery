"""語音合成（模組 ⑦）：把解盤台詞逐句轉成語音。

每位老師的聲音寫在 content/teachers/<id>/persona.yaml 的 `tts`；沒有設定的老師回傳 None（前端只顯示字幕）。
目前支援 provider: minimax（經由 fal.ai，模型見 persona 的 tts.model），金鑰讀環境變數 FAL_KEY。
"""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from . import content


class TTSError(RuntimeError):
    pass


def config(teacher: str) -> dict[str, Any] | None:
    return content.persona(teacher).get("tts")


def _one(cfg: dict[str, Any], text: str) -> str | None:
    """合成一句，回傳音檔網址（fal 的 CDN）。"""
    import fal_client

    r = fal_client.subscribe(cfg["model"], arguments={
        "prompt": text,
        "voice_setting": {"voice_id": cfg["voice_id"], "speed": cfg.get("speed", 1),
                          "pitch": cfg.get("pitch", 0), "emotion": "neutral"},
        "language_boost": cfg.get("language_boost", "Chinese"),
        "output_format": "url",
    })
    return (r.get("audio") or {}).get("url")


def synthesize(teacher: str, texts: list[str]) -> list[str | None]:
    cfg = config(teacher)
    if not cfg or not texts:
        return [None] * len(texts)
    if cfg.get("provider") != "minimax":
        raise TTSError(f"不支援的語音供應商：{cfg.get('provider')}")
    if not os.environ.get("FAL_KEY"):
        raise TTSError("沒有設定 FAL_KEY，無法產生語音")

    def safe(t: str) -> str | None:
        try:
            return _one(cfg, t)
        except Exception:  # noqa: BLE001 — 單句失敗就只顯示字幕，不讓整段解盤失敗
            return None

    with ThreadPoolExecutor(max_workers=8) as pool:   # 同時合成多句，縮短等待
        return list(pool.map(safe, texts))
