"""命理館固定影片生成腳本（fal.ai）。清單見 docs/animation-plan.md。

用法：
    python fortune-hall/art/make_videos.py --list                 # 列出所有片段與預估費用
    python fortune-hall/art/make_videos.py ziwei.T3 ziwei.T4      # 只做指定片段
    python fortune-hall/art/make_videos.py --teacher ziwei        # 做某位老師全部片段（已存在會跳過）
    python fortune-hall/art/make_videos.py ziwei.T3 --force       # 重做（存成新版本 _v2、_v3…）
    python fortune-hall/art/make_videos.py --dry-run ziwei.T2     # 只印出參數，不花錢

輸出：art/video_candidates/<代號>/<片段>_v<版本>.mp4（不進 git），參數記在同資料夾的 manifest.json。
選定後再複製到 content/...（見 animation-plan.md）。

模型（2026-11 依 fal 官方模型頁）：
  - 轉場／循環：fal-ai/kling-video/v2.5-turbo/pro/image-to-video
      5 秒 US$0.35，之後每秒 US$0.07；支援 tail_image_url（結束畫面）與 negative_prompt
      循環影片 = 起始與結束都用同一張圖
  - 開場白對口型：fal-ai/kling-video/ai-avatar/v2/standard，每秒 US$0.0562（長度＝語音長度）
  - 語音：edge-tts（免費），與之後解盤用同一個聲音
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate import load_key, long_path  # noqa: E402

ART_DIR = Path(__file__).resolve().parent
CONTENT = ART_DIR.parent / "content"
OUT_DIR = ART_DIR / "video_candidates"

I2V = "fal-ai/kling-video/v2.5-turbo/pro/image-to-video"
AVATAR = "fal-ai/kling-video/ai-avatar/v2/standard"
# Kling 3.0 Pro：每秒 US$0.112（不生成聲音）；參數名稱是 start_image_url / end_image_url
I2V_V3 = "fal-ai/kling-video/v3/pro/image-to-video"

NEGATIVE = ("blur, distort, low quality, morphing face, changing identity, extra fingers, deformed hands, "
            "text, subtitles, watermark, logo, camera shake")

# 每位老師的語音（edge-tts）。rate／pitch 讓聲音貼近角色年紀
VOICES = {
    "ziwei": {"voice": "zh-TW-YunJheNeural", "rate": "-12%", "pitch": "-12Hz"},
    "bazi": {"voice": "zh-TW-HsiaoChenNeural", "rate": "-5%", "pitch": "-4Hz"},
    "qimen": {"voice": "zh-TW-YunJheNeural", "rate": "+0%", "pitch": "+0Hz"},
    "tarot": {"voice": "zh-TW-HsiaoYuNeural", "rate": "-8%", "pitch": "+0Hz"},
    "yinyuan": {"voice": "zh-TW-HsiaoChenNeural", "rate": "-8%", "pitch": "-10Hz"},
}


@dataclass
class Clip:
    key: str                 # 例如 ziwei.T3
    kind: str                # i2v | avatar
    prompt: str
    start: Path              # 起始畫面（avatar 用的照片）
    end: Path | None = None  # 結束畫面（循環＝同一張）
    duration: int = 5
    say: list[str] = field(default_factory=list)  # avatar 的台詞
    note: str = ""
    negative: str = ""       # 空白＝用預設 NEGATIVE
    model: str = ""          # 空白＝預設（i2v 用 I2V、avatar 用 AVATAR）

    @property
    def code(self) -> str:
        return self.key.split(".")[0]

    @property
    def name(self) -> str:
        return self.key.split(".")[1]

    def estimate(self) -> float:
        if self.kind == "avatar":
            chars = sum(len(s) for s in self.say)
            return 0.0562 * max(4, chars / 4.5 + 1)  # 粗估：每秒約 4.5 字
        if self.model == I2V_V3:
            return 0.112 * self.duration
        return 0.35 + 0.07 * max(0, self.duration - 5)


def scene(code: str) -> Path:
    return CONTENT / "teachers" / code / "images" / "scene.png"


def greeting(code: str) -> list[str]:
    import yaml  # PyYAML

    data = yaml.safe_load((CONTENT / "teachers" / code / "persona.yaml").read_text(encoding="utf-8"))
    return [g["text"] for g in data["script"]["greeting"]]


STATIC = "static locked-off camera, no camera movement, photorealistic, natural subtle motion, seamless loop"

# ---------------------------------------------------------------- 片段清單（目前：紫微）

CLIPS: dict[str, Clip] = {}


def add(c: Clip) -> None:
    CLIPS[c.key] = c


add(Clip(
    "ziwei.T2", "avatar",
    "A kind elderly Taoist master speaks warmly and slowly to the camera, gentle small head movements, "
    "natural blinking, hands resting on the table, candle flames flicker softly",
    scene("ziwei"), say=[], note="開場白（對口型）",
))
add(Clip(
    "ziwei.T3", "i2v",
    "The kind elderly master listens attentively to the viewer, nods gently once, blinks slowly, breathes "
    "calmly with a soft smile, mouth closed and still. Candle flames flicker and thin incense smoke drifts. "
    + STATIC,
    scene("ziwei"), scene("ziwei"), note="聆聽（循環）",
))
add(Clip(
    "ziwei.T4", "i2v",
    # v1 動作太小（起訖同圖＋static 讓模型幾乎不動）→ v2 把動作寫成明確的時間順序
    "The elderly master is deep in thought. He closes his eyes and tilts his head slightly. He raises his "
    "right hand from the table to his long white beard and slowly strokes it downward twice, murmuring "
    "silently with lips closed. Then he lowers his hand back onto the table exactly where it was, and opens "
    "his eyes, returning to the original pose. The stars in the skylight twinkle and incense smoke drifts. "
    "Static camera, photorealistic, clearly visible hand and eye movement",

    scene("ziwei"), scene("ziwei"), note="思考（循環）",
))
add(Clip(
    "ziwei.T5", "i2v",
    "The camera slowly tilts up from the old master toward the large round skylight. The stars of the night "
    "sky begin to swirl and rotate, glowing threads of starlight connect the stars into a luminous circular "
    "ring divided into twelve segments, magical golden and violet light, cinematic, photorealistic",
    scene("ziwei"), None, note="擺盤開場（星空旋轉 → 十二宮圓環）",
))


# ---------------------------------------------------------------- 共用場景與走進房間

SCENE_DIR = CONTENT / "scenes"

G1_PROMPT = (
    "First-person point of view of a visitor walking slowly at a calm, natural walking pace at night, with a "
    "very gentle walking sway. In front of the visitor are the two closed wooden doors of an old fortune-telling "
    "house, with a thin line of golden light glowing through the center seam. The visitor slowly walks up the "
    "misty stone steps toward the doors. Then the two doors slowly open by themselves, swinging INWARD, away "
    "from the viewer, into the building: the left door rotates on its left-side hinge and swings back into the "
    "interior, the right door rotates on its right-side hinge and swings back into the interior, so the door "
    "leaves move away from the camera and end up pressed against the inside walls of the entrance hall. The "
    "doors never move toward the camera. Warm golden light floods out through the mist. The visitor then walks "
    "slowly through the open doorway into a grand circular hall with a domed wooden ceiling, a round skylight "
    "with a beam of moonlight, and five glowing colored doorways, and stops in the center of the hall. "
    "No hands, no arms, no people visible at any time. Slow, calm, cinematic, photorealistic"
)
G1_NEGATIVE = (
    "doors opening outward, doors swinging toward the camera, door leaves coming toward the viewer, hands, arms, "
    "fingers, people, person, figure, blur, distort, low quality, text, watermark, camera shake"
)

add(Clip(
    "scenes.G1", "i2v",
    # v2：從「門關著」開始（使用者要求），靠近時門才打開
    # v4：使用者覺得太快 → 10 秒、走路速度
    # v5：v3/v4 門都往外開（朝鏡頭）、v4 還出現奇怪的手 → 用物理描述鎖定「往內開」，完全不出現手
    G1_PROMPT,
    SCENE_DIR / "entrance_closed.png", SCENE_DIR / "lobby_portrait.png", duration=10,
    negative=G1_NEGATIVE,
    note="走進命理館（關門 → 門往內開 → 走進大廳，10 秒，不出現手）",
))
add(Clip(
    "scenes.G1k3", "i2v", G1_PROMPT,
    SCENE_DIR / "entrance_closed.png", SCENE_DIR / "lobby_portrait.png", duration=10,
    negative=G1_NEGATIVE, model=I2V_V3,
    note="走進命理館（Kling 3.0 Pro 版本，對照用）",
))
add(Clip(
    "scenes.G2", "i2v",
    "A grand circular hall at night, completely still camera. The beam of moonlight from the skylight shimmers "
    "softly, thin incense smoke drifts slowly across the floor, stars twinkle inside the purple doorway, the "
    "crescent moon glows in the blue doorway, the red lanterns in the red doorway sway gently, tiny golden "
    "dust particles float in the light. No people, no camera movement, photorealistic, seamless loop",
    SCENE_DIR / "lobby_portrait.png", SCENE_DIR / "lobby_portrait.png", note="大廳待機（循環）",
))
add(Clip(
    "ziwei.T1", "i2v",
    "First-person point of view: from the center of the circular hall the camera turns toward the purple "
    "starry doorway on the far left and walks forward through it, the starlight swirling around the camera, "
    "and arrives in an octagonal observatory room at night with a round skylight, where a kind elderly Taoist "
    "master in a purple robe sits behind a dark wooden table, smiling at the camera. Smooth continuous camera "
    "movement, cinematic, photorealistic",
    SCENE_DIR / "lobby_portrait.png", scene("ziwei"), note="走進房間（大廳 → 紫微）",
))


# ---------------------------------------------------------------- 工具

def manifest_path(code: str) -> Path:
    return OUT_DIR / code / "manifest.json"


def load_manifest(code: str) -> dict:
    p = long_path(manifest_path(code))
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save_manifest(code: str, m: dict) -> None:
    p = long_path(manifest_path(code))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


def existing_versions(c: Clip) -> list[Path]:
    d = long_path(OUT_DIR / c.code)
    return sorted(d.glob(f"{c.name}_v*.mp4")) if d.exists() else []


def tts_config(code: str) -> dict | None:
    """persona.yaml 的 tts 設定（有設定就用付費語音，和解盤用同一個聲音）。"""
    import yaml

    data = yaml.safe_load((CONTENT / "teachers" / code / "persona.yaml").read_text(encoding="utf-8"))
    return data.get("tts")


def tts(fal_client, code: str, lines: list[str], out: Path) -> Path:
    long_path(out.parent).mkdir(parents=True, exist_ok=True)
    cfg = tts_config(code)
    if cfg and cfg.get("provider") == "minimax":
        text = "<#0.6#>".join(lines)  # MiniMax 的停頓語法：句與句之間停 0.6 秒
        r = fal_client.subscribe(cfg["model"], arguments={
            "prompt": text,
            "voice_setting": {"voice_id": cfg["voice_id"], "speed": cfg.get("speed", 1),
                              "pitch": cfg.get("pitch", 0), "emotion": "neutral"},
            "language_boost": cfg.get("language_boost", "Chinese"),
            "output_format": "url",
        })
        long_path(out).write_bytes(requests.get(r["audio"]["url"], timeout=120).content)
        return out

    # 沒有 tts 設定：退回免費的 edge-tts
    import edge_tts

    v = VOICES[code]
    text = "……".join(lines)

    async def run() -> None:
        await edge_tts.Communicate(text, v["voice"], rate=v["rate"], pitch=v["pitch"]).save(str(long_path(out)))

    asyncio.run(run())
    return out


def upload(fal_client, path: Path) -> str:
    return fal_client.upload_file(str(long_path(path)))


def run_clip(fal_client, c: Clip, dry: bool) -> None:
    print(f"\n== {c.key}（{c.note}）預估 US${c.estimate():.2f}")
    if c.kind == "avatar":
        lines = c.say or greeting(c.code)
        print("   台詞：", " / ".join(lines))
        if dry:
            print("   模型：", AVATAR, "| 語音：", tts_config(c.code) or VOICES[c.code])
            return
        audio = tts(fal_client, c.code, lines, OUT_DIR / c.code / f"{c.name}_voice.mp3")
        args = {"image_url": upload(fal_client, c.start), "audio_url": upload(fal_client, audio), "prompt": c.prompt}
        model = AVATAR
    else:
        model = c.model or I2V
        args = {"prompt": c.prompt, "duration": str(c.duration), "negative_prompt": c.negative or NEGATIVE,
                "cfg_scale": 0.5}
        if dry:
            print("   模型：", model, "| 起始：", c.start.name, "| 結束：", c.end.name if c.end else "（無）")
            print("   提示詞：", c.prompt)
            return
        start_url = upload(fal_client, c.start)
        end_url = (start_url if c.end == c.start else upload(fal_client, c.end)) if c.end else None
        if model == I2V_V3:
            args.update({"start_image_url": start_url, "generate_audio": False})
            if end_url:
                args["end_image_url"] = end_url
        else:
            args["image_url"] = start_url
            if end_url:
                args["tail_image_url"] = end_url

    t0 = time.time()
    result = fal_client.subscribe(model, arguments=args, with_logs=False)
    url = result["video"]["url"]
    ver = len(existing_versions(c)) + 1
    out = OUT_DIR / c.code / f"{c.name}_v{ver}.mp4"
    long_path(out.parent).mkdir(parents=True, exist_ok=True)
    r = requests.get(url, timeout=300)
    r.raise_for_status()
    long_path(out).write_bytes(r.content)

    m = load_manifest(c.code)
    m[out.name] = {
        "clip": c.key, "note": c.note, "model": model, "prompt": c.prompt,
        "start": str(c.start.relative_to(ART_DIR.parent)).replace("\\", "/"),
        "end": str(c.end.relative_to(ART_DIR.parent)).replace("\\", "/") if c.end else None,
        "duration": c.duration if c.kind == "i2v" else None,
        "say": (c.say or greeting(c.code)) if c.kind == "avatar" else None,
        "voice": (tts_config(c.code) or VOICES[c.code]) if c.kind == "avatar" else None,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    save_manifest(c.code, m)
    print(f"   OK（{time.time() - t0:.0f}s）→ {out.relative_to(ART_DIR)}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clips", nargs="*", help="片段代號，例如 ziwei.T3")
    ap.add_argument("--teacher", help="做某位老師的全部片段")
    ap.add_argument("--force", action="store_true", help="已有版本也再做一版")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    if args.list:
        for c in CLIPS.values():
            print(f"{c.key:10} {c.kind:6} US${c.estimate():.2f}  {c.note}")
        print(f"合計約 US${sum(c.estimate() for c in CLIPS.values()):.2f}")
        return

    keys = list(args.clips)
    if args.teacher:
        keys += [k for k in CLIPS if k.startswith(args.teacher + ".")]
    unknown = [k for k in keys if k not in CLIPS]
    if unknown or not keys:
        sys.exit(f"找不到片段：{unknown or '（未指定）'}；可用：{', '.join(CLIPS)}")

    fal_client = None
    if not args.dry_run:
        os.environ["FAL_KEY"] = load_key()
        import fal_client as _fc

        fal_client = _fc

    failures = []
    for k in keys:
        c = CLIPS[k]
        if existing_versions(c) and not args.force and not args.dry_run:
            print(f"略過（已有 {len(existing_versions(c))} 版）：{k}，要再做一版請加 --force")
            continue
        try:
            run_clip(fal_client, c, args.dry_run)
        except Exception as e:  # noqa: BLE001
            print(f"   失敗：{str(e)[:300]}")
            failures.append(k)
    if failures:
        print("\n失敗的片段：", ", ".join(failures))


if __name__ == "__main__":
    main()
