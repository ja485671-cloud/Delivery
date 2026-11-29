"""塔羅老師的候選聲音試聽（MiniMax，經 fal.ai）。輸出到 art/voice_samples/，聽完把喜歡的 voice_id 寫進 persona.yaml。

內建聲音直接合成；「聲音設計」會依描述產生一個新的 voice_id（記在 voice_samples/voices.json）。
"""
import json
import os
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate import load_key  # noqa: E402

OUT = Path(__file__).resolve().parent / "voice_samples"
TEXT = "歡迎來到月影帳篷，親愛的。<#0.6#>你不需要告訴我你的生辰……只要帶著你的問題，和一顆誠實的心。"
PREVIEW = TEXT.replace("<#0.6#>", "")
BUILTIN = ["Lovely_Girl", "Inspirational_girl", "Lively_Girl"]
DESIGNS = {
    "design_mystic": "A young Taiwanese woman in her late twenties, a tarot reader in a candle-lit tent. Soft, warm and "
                     "slightly breathy voice, intimate and mysterious, gentle smile in her tone, unhurried, "
                     "speaks Mandarin Chinese with a natural Taiwanese accent.",
    "design_velvet": "A calm, low and velvety young female voice, elegant and mystical like a fortune teller sharing a "
                     "secret, soft-spoken and soothing, slow pace, Mandarin Chinese with a Taiwanese accent.",
}


def speak(fal, voice_id: str, path: Path) -> None:
    r = fal.subscribe("fal-ai/minimax/speech-2.8-hd", arguments={
        "prompt": TEXT, "voice_setting": {"voice_id": voice_id, "speed": 0.95, "pitch": 0, "emotion": "neutral"},
        "language_boost": "Chinese", "output_format": "url"})
    path.write_bytes(requests.get(r["audio"]["url"], timeout=120).content)
    print("OK", path.name, flush=True)


def main() -> None:
    os.environ["FAL_KEY"] = load_key()
    import fal_client

    OUT.mkdir(exist_ok=True)
    ids = {}
    for v in BUILTIN:
        speak(fal_client, v, OUT / f"tarot_{v}.mp3")
        ids[v] = v
    for name, prompt in DESIGNS.items():
        try:
            r = fal_client.subscribe("fal-ai/minimax/voice-design", arguments={"prompt": prompt, "preview_text": PREVIEW})
            ids[name] = r["custom_voice_id"]
            speak(fal_client, r["custom_voice_id"], OUT / f"tarot_{name}.mp3")
        except Exception as e:  # noqa: BLE001
            print("失敗", name, str(e)[:200], flush=True)
    (OUT / "voices.json").write_text(json.dumps(ids, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
