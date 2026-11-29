"""命理館的聲音：環境音、音效、背景音樂，以及替影片配上同步音效（fal.ai）。

用法：
    python fortune-hall/art/make_sounds.py --list
    python fortune-hall/art/make_sounds.py amb_lobby sfx_plaque      # 只做指定的
    python fortune-hall/art/make_sounds.py --all                     # 全部（已存在會跳過）
    python fortune-hall/art/make_sounds.py amb_lobby --force         # 重做

輸出：
    content/scenes/audio/*.mp3、content/teachers/<代號>/audio/ambience.mp3（網頁直接使用）
    影片配音：把聲音合進 content/.../videos/*.mp4（原本沒聲音的版本備份在 art/video_masters/silent/）

模型（2026-11 依 fal 官方 API 說明）：
    - 環境音、音效：fal-ai/elevenlabs/sound-effects/v2（0.5–22 秒，可設 loop 無縫循環）
    - 背景音樂：fal-ai/stable-audio-25/text-to-audio（之後用 ffmpeg 頭尾交叉淡化成無縫循環）
    - 影片同步音效：fal-ai/mmaudio-v2（讀影片畫面產生對應的聲音，例如推門、腳步）
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate import load_key, long_path  # noqa: E402

ART = Path(__file__).resolve().parent
CONTENT = ART.parent / "content"
SCENES = CONTENT / "scenes"
SFX = "fal-ai/elevenlabs/sound-effects/v2"
MUSIC = "fal-ai/stable-audio-25/text-to-audio"
V2A = "fal-ai/mmaudio-v2"
NO_VOICE = "speech, talking, voices, singing, music lyrics, people talking"


@dataclass
class Sound:
    key: str
    kind: str            # sfx | music | video
    prompt: str
    out: Path
    seconds: float = 0
    loop: bool = False
    video: Path | None = None   # kind=video：要配音的影片
    note: str = ""


S: dict[str, Sound] = {}


def add(s: Sound) -> None:
    S[s.key] = s


A = SCENES / "audio"
# ---- 入口與大廳
add(Sound("amb_entrance", "sfx", "Quiet old Asian street at night outside a temple gate, gentle night wind, distant "
          "soft wind chimes, crickets, faint rustling leaves, calm and mysterious, no voices",
          A / "amb_entrance.mp3", 20, True, note="入口環境音（循環）"))
add(Sound("amb_lobby", "sfx", "Inside a large quiet circular temple hall at night, soft airy room tone with gentle "
          "reverb, faint crackle of burning incense, very distant soft bronze bell, calm, mysterious, no voices",
          A / "amb_lobby.mp3", 20, True, note="大廳環境音（循環）"))
add(Sound("music_lobby", "music", "Slow mysterious ambient Chinese guqin with soft bamboo flute and a low warm drone, "
          "sparse gentle plucked notes, meditative temple atmosphere, fortune teller hall at night, no percussion, "
          "calm, 60 BPM", A / "music_lobby.mp3", 47, note="大廳背景音樂（無縫循環）"))
add(Sound("sfx_plaque", "sfx", "Soft magical shimmering chime, a single gentle sparkle of small bells, warm and "
          "airy", A / "sfx_plaque.mp3", 1.5, note="牌匾浮現"))
add(Sound("sfx_select", "sfx", "A soft wooden knock followed by a light clear bell ring, gentle UI sound",
          A / "sfx_select.mp3", 1.2, note="點選牌匾"))
add(Sound("sfx_enter", "sfx", "A deep soft bronze gong strike with a long warm shimmering decay",
          A / "sfx_enter.mp3", 3, note="按下「進入」"))
add(Sound("sfx_card", "sfx", "A single tarot card being flipped over on velvet, soft paper whoosh with a tiny "
          "magical sparkle", A / "sfx_card.mp3", 1, note="翻牌／選牌"))
add(Sound("sfx_brush", "sfx", "Soft magical whoosh with a gentle shimmering rise, like light gathering, calm",
          A / "sfx_reveal.mp3", 2, note="命盤／牌陣出現"))

# ---- 走進命理館（推門）：依影片畫面產生同步的聲音
add(Sound("v_enter_hall", "video", "Slow footsteps on old stone steps at night, light wind, then two heavy old wooden "
          "doors creaking slowly open, then footsteps echoing inside a large quiet hall with reverb, mysterious "
          "atmosphere", SCENES / "videos" / "enter_hall.mp4", video=SCENES / "videos" / "enter_hall.mp4",
          note="推門走進命理館（影片配音）"))

# ---- 各房間的環境音（解盤時小聲墊底）與走進房間、擺盤開場的影片配音
ROOMS = {
    "ziwei": ("Quiet ancient observatory tower at night, soft high wind outside, faint creak of wood, very soft "
              "shimmering ambience, calm, no voices",
              "Footsteps walking through a large hall, a soft magical shimmering whoosh of starlight, then a quiet "
              "observatory room with gentle wind",
              "Magical shimmering starlight, soft swirling cosmic whoosh, gentle celestial chimes rising"),
    "bazi": ("Soft rain falling on bamboo leaves outside an open window of a quiet study, gentle and steady, "
             "occasional faint page rustle, calm, no voices",
             "Footsteps walking through a hall into a quiet study, soft rain on bamboo outside the window",
             "Soft ink drops falling onto paper, gentle watery bloom sounds, light rain, calm magical shimmer"),
    "qimen": ("Dim war room at night, candle flames softly flickering, faint distant wind, a low warm room tone, "
              "calm and tense, no voices",
              "Footsteps walking through a hall past a heavy door into a quiet candle-lit stone room",
              "Stone tiles grinding and sliding into place, a low magical hum rising, mechanical compass clicking"),
    "tarot": ("Inside a cozy bohemian tent at night, very soft wind chimes and dreamcatcher beads, gentle candle "
              "crackle, soft mystical ambience, no voices",
              "Footsteps walking through a hall into a soft fabric tent, gentle wind chimes",
              "Mystical swirling shimmer from a crystal ball, soft airy whoosh and sparkling chimes"),
    "yinyuan": ("Peaceful temple courtyard at night, crickets, gentle breeze rustling a big banyan tree, red "
                "lanterns softly swaying, calm, no voices",
                "Footsteps walking through a hall out into a night courtyard with crickets and a gentle breeze",
                "Soft magical shimmer, gentle silk threads swishing, warm sparkling chimes, crickets"),
}
for code, (amb, walk, intro) in ROOMS.items():
    vids = CONTENT / "teachers" / code / "videos"
    add(Sound(f"{code}_amb", "sfx", amb, CONTENT / "teachers" / code / "audio" / "ambience.mp3", 20, True,
              note=f"{code} 房間環境音（循環）"))
    add(Sound(f"{code}_v_enter", "video", walk, vids / "enter.mp4", video=vids / "enter.mp4",
              note=f"{code} 走進房間（影片配音）"))
    add(Sound(f"{code}_v_intro", "video", intro, vids / "chart_intro.mp4", video=vids / "chart_intro.mp4",
              note=f"{code} 擺盤開場（影片配音）"))


# ---------------------------------------------------------------- 工具

def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def duration(p: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                         check=True, capture_output=True, text=True).stdout
    return float(out.strip())


def has_audio(p: Path) -> bool:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type",
                          "-of", "csv=p=0", str(p)], capture_output=True, text=True).stdout
    return "audio" in out


def seamless_loop(src: Path, out: Path, fade: float = 3.0) -> None:
    """頭尾交叉淡化：結尾 fade 秒疊到開頭，接回去時聽不出接縫。"""
    L = duration(src)
    ffmpeg("-i", str(src), "-filter_complex",
           f"[0]atrim={L - fade}:{L},asetpts=PTS-STARTPTS,afade=t=out:d={fade}[t];"
           f"[0]atrim=0:{fade},asetpts=PTS-STARTPTS,afade=t=in:d={fade}[h];"
           f"[t][h]amix=inputs=2:normalize=0[x];"
           f"[0]atrim={fade}:{L - fade},asetpts=PTS-STARTPTS[m];[x][m]concat=n=2:v=0:a=1",
           "-c:a", "libmp3lame", "-q:a", "3", str(out))


LOUDNESS = {"amb": -32, "music": -27, "sfx": -20, "video": -24}   # 目標響度（LUFS），網頁再依場合調音量


def target(s: Sound) -> int:
    if s.kind == "video":
        return LOUDNESS["video"]
    if s.kind == "music":
        return LOUDNESS["music"]
    return LOUDNESS["amb"] if s.loop else LOUDNESS["sfx"]


def normalize(s: Sound) -> None:
    """統一音量：不同模型產生的聲音大小差很多（實測差到 40 dB）。"""
    out = long_path(s.out)
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp) / ("n" + s.out.suffix)
        norm = f"loudnorm=I={target(s)}:TP=-2:LRA=11"
        if s.kind == "video":
            ffmpeg("-i", str(out), "-c:v", "copy", "-af", norm, "-ar", "44100", "-c:a", "aac", "-b:a", "128k",
                   "-movflags", "+faststart", str(t))
        else:
            ffmpeg("-i", str(out), "-af", norm, "-ar", "44100", "-c:a", "libmp3lame", "-q:a", "3", str(t))
        shutil.copyfile(t, out)


def make(fal, s: Sound) -> None:
    out = long_path(s.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        if s.kind == "sfx":
            r = fal.subscribe(SFX, arguments={"text": s.prompt, "duration_seconds": s.seconds, "loop": s.loop,
                                              "prompt_influence": 0.5, "output_format": "mp3_44100_128"})
            out.write_bytes(requests.get(r["audio"]["url"], timeout=120).content)
        elif s.kind == "music":
            r = fal.subscribe(MUSIC, arguments={"prompt": s.prompt, "seconds_total": int(s.seconds),
                                                "guidance_scale": 7})
            raw = tmp / "raw" / "music.wav"
            raw.parent.mkdir()
            raw.write_bytes(requests.get(r["audio"]["url"], timeout=120).content)
            seamless_loop(raw, out)
        else:  # video：把同步音效合進影片（畫面維持原本壓縮好的版本）
            assert s.video
            # 備份檔名要短：Windows 路徑超過 260 字元會出錯
            rel = s.video.relative_to(CONTENT).parts
            backup = ART / "video_masters" / "silent" / f"{rel[-3] if len(rel) > 2 else 'scene'}_{s.video.name}"
            long_path(backup.parent).mkdir(parents=True, exist_ok=True)
            old = ART / "video_masters" / "silent" / s.video.relative_to(CONTENT).as_posix().replace("/", "_")
            if not long_path(backup).exists() and long_path(old).exists():
                shutil.move(long_path(old), long_path(backup))
            if not long_path(backup).exists():
                if has_audio(s.video):
                    raise RuntimeError(f"{s.video} 已經有聲音，又沒有無聲備份；請先確認")
                shutil.copy2(long_path(s.video), long_path(backup))
            r = fal.subscribe(V2A, arguments={"video_url": fal.upload_file(str(backup)), "prompt": s.prompt,
                                              "negative_prompt": NO_VOICE, "duration": round(duration(backup), 2)})
            dubbed = tmp / "dubbed.mp4"
            dubbed.write_bytes(requests.get(r["video"]["url"], timeout=300).content)
            ffmpeg("-i", str(backup), "-i", str(dubbed), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                   "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(out))
    normalize(s)
    log = ART / "sounds.json"
    m = json.loads(log.read_text(encoding="utf-8")) if log.exists() else {}
    m[s.key] = {"kind": s.kind, "prompt": s.prompt, "out": s.out.relative_to(ART.parent).as_posix(),
                "seconds": s.seconds or None, "loop": s.loop}
    log.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK {s.key} → {s.out.relative_to(ART.parent).as_posix()}", flush=True)


def done(s: Sound) -> bool:
    if s.kind == "video":
        return s.out.exists() and has_audio(s.out)
    return s.out.exists()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("keys", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--normalize", action="store_true", help="只重新統一已有檔案的音量，不重做")
    a = ap.parse_args()
    if a.list:
        for s in S.values():
            print(f"{s.key:18} {s.kind:6} {'有' if done(s) else '－'}  {s.note}")
        return
    if a.normalize:
        for s in S.values():
            if done(s):
                normalize(s)
                print("normalized", s.key, flush=True)
        return
    keys = list(S) if a.all else a.keys
    bad = [k for k in keys if k not in S]
    if bad or not keys:
        sys.exit(f"找不到：{bad or '（未指定）'}")
    os.environ["FAL_KEY"] = load_key()
    import fal_client

    fails = []
    for k in keys:
        s = S[k]
        if s.kind == "video" and not s.video.exists():
            print(f"略過（影片還沒有）：{k}")
            continue
        if done(s) and not a.force:
            print(f"略過（已經有）：{k}")
            continue
        try:
            make(fal_client, s)
        except Exception as e:  # noqa: BLE001
            print(f"失敗 {k}：{str(e)[:300]}", flush=True)
            fails.append(k)
    if fails:
        print("失敗：", ", ".join(fails))


if __name__ == "__main__":
    main()
