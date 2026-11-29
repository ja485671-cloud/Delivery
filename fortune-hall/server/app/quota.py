"""用量上限：部署到網路上後，避免有人一直按、把 AI 與語音的費用刷爆。

環境變數（沒設定 = 不限制，本機開發用）：
  READING_DAILY_LIMIT   每個 IP 每天可以解盤幾次（例如 3）
  TTS_DAILY_LIMIT       每個 IP 每天可以合成幾句語音（預設為解盤上限 × 60）
計數放在記憶體裡（服務重啟就歸零），第一版夠用；之後有會員再改成依帳號計算。
"""
from __future__ import annotations

import os
import threading
from datetime import date

from fastapi import HTTPException, Request

_lock = threading.Lock()
_day = date.today()
_used: dict[tuple[str, str], int] = {}


def _limit(kind: str) -> int:
    reading = int(os.environ.get("READING_DAILY_LIMIT") or 0)
    if kind == "reading":
        return reading
    return int(os.environ.get("TTS_DAILY_LIMIT") or reading * 60)


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")   # 雲端平台的反向代理會帶這個
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "?"


def check(request: Request, kind: str, amount: int = 1) -> None:
    global _day
    limit = _limit(kind)
    if limit <= 0:
        return
    key = (client_ip(request), kind)
    with _lock:
        if date.today() != _day:
            _day = date.today()
            _used.clear()
        if _used.get(key, 0) + amount > limit:
            raise HTTPException(429, "今天的解盤次數已經用完了，明天再來吧。")
        _used[key] = _used.get(key, 0) + amount
