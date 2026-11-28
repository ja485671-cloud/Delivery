"""命理館圖片候選生成腳本（fal.ai / FLUX.2 [pro]）。

每個代號有 4 種「變體」A／B／C／D：人物長相、服裝配色、光線氛圍都不同，
讓候選圖彼此有明顯差異（第一輪只換 seed，4 張太像，見 candidates/_round1/）。

用法：
    python fortune-hall/art/generate.py                       # 全部 7 個代號 × 4 變體，已存在的檔案會跳過
    python fortune-hall/art/generate.py --only ziwei          # 只跑指定代號（可多個）
    python fortune-hall/art/generate.py --only ziwei --variants B   # 只跑某代號的某變體
    python fortune-hall/art/generate.py --seeds 7 8           # 每個變體用這些 seed 各畫一張
    python fortune-hall/art/generate.py --force               # 已存在也重畫
    python fortune-hall/art/generate.py --dry-run             # 只印出要送的提示詞，不花錢
    python fortune-hall/art/generate.py --sheet-only          # 只重做 contact_sheet.png

檔名：candidates/<代號>/<代號>_<變體>_seed<數字>.png

金鑰：讀環境變數 FAL_KEY（Windows 上若目前程序沒有，會再讀「使用者環境變數」）。
金鑰不會被印出，也不會寫進任何檔案。

模型：fal-ai/flux-2-pro（https://fal.ai/models/fal-ai/flux-2-pro）
  - 支援 seed、自訂 image_size {width, height}（16 的倍數）
  - 不支援 negative_prompt，所以把「通用負面提示詞」的重點改寫成正面描述（QUALITY_GUARD）
  - 價格：前 1 MP US$0.03，之後每 MP US$0.015（無條件進位）→ 1024×1536 約 US$0.045／張
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

ENDPOINT = "fal-ai/flux-2-pro"
RUN_URL = f"https://fal.run/{ENDPOINT}"

ART_DIR = Path(__file__).resolve().parent
CANDIDATES_DIR = ART_DIR / "candidates"
MANIFEST = CANDIDATES_DIR / "manifest.json"
CONTACT_SHEET = CANDIDATES_DIR / "contact_sheet.png"

DEFAULT_SEEDS = [101]
VARIANT_LETTERS = "ABCD"

PORTRAIT = (1024, 1536)   # 直式 2:3
LANDSCAPE = (1536, 1024)  # 橫式 3:2

# ---------------------------------------------------------------- 共用片段
# 來源：fortune-hall/docs/image-generation-task.md（通用風格、通用負面提示詞）

# 對口型影片需要臉夠大，放在提示詞最前面
FRAMING_PREFIX = (
    "Medium close-up portrait photograph, framed from the mid-chest up, camera at eye level about one meter "
    "away. The face is large in the frame, positioned in the upper-middle of the frame, with the room softly "
    "visible behind."
)

# 文件的「通用風格」，去掉固定的打光描述（打光改由各變體決定）
TEACHER_STYLE = (
    "cinematic photorealistic film still, shot on 50mm lens, shallow depth of field, natural skin texture, "
    "rich fabric detail, authentic costume, looking directly at the camera, face fully visible and well lit, "
    "lips clearly visible and not covered by beard or hands, natural relaxed expression, centered composition, "
    "upper body visible, sitting behind a table, vertical 2:3, no text, no watermark, no logo"
)

# 原「通用負面提示詞」（模型不支援 negative_prompt，保留以供參考／換模型時使用）
NEGATIVE_PROMPT = (
    "cosplay, costume party, plastic skin, waxy, cartoon, anime, 3d render, deformed hands, extra fingers, "
    "beard covering mouth, hand covering face, text, watermark, logo, blurry face, "
    "cropped head"
)

# 負面提示詞改寫成正面描述
QUALITY_GUARD = (
    "embroidery made of simple patterns only with no written characters or letters, a genuine documentary-style "
    "photograph of a real person in real period clothing, realistic matte skin with visible pores, anatomically "
    "correct hands with five fingers, sharp in-focus face, the entire head and hair inside the frame with space "
    "above, lips and the area around the mouth fully visible"
)

SCENE_GUARD = (
    "cinematic photorealistic, a genuine photograph, realistic materials, sharp focus, no people, no text, "
    "no watermark"
)


@dataclass
class Variant:
    look: str      # 人物長相（場景則為構圖／地點變化）
    outfit: str    # 服裝與配色（場景則為細節）
    light: str     # 光線與氛圍


# ---------------------------------------------------------------- 老師
# role：角色與固定道具（不隨變體改變）；變體改的是長相、服裝配色、光線

TEACHERS: dict[str, tuple[str, dict[str, Variant]]] = {
    "ziwei": (
        "an elderly East Asian man around 70 years old, a master of Zi Wei Dou Shu astrology, with a kind, "
        "gentle grandfatherly expression and a soft warm smile, sitting behind a low dark wooden table "
        "inside an octagonal observatory loft, a bronze armillary sphere and antique star charts behind him, "
        "a large round skylight above",
        {
            "A": Variant(
                "round full face with rosy cheeks and smile lines, white hair in a neat topknot with a wooden "
                "hairpin, neatly trimmed white beard down to the chest with a short sparse moustache so his lips "
                "are fully visible",
                "deep purple wide-sleeved Taoist robe embroidered with pale gold stars, wooden prayer beads on "
                "his wrist",
                "warm golden candlelight and thin wisps of incense smoke, a starry night sky in the skylight",
            ),
            "B": Variant(
                "tall and lean with a serene, immortal-like air, long silky white hair flowing over his shoulders "
                "under a small jade crown, a long thin white goatee growing only from the chin, upper lip "
                "clean-shaven",
                "midnight indigo robe with fine silver star embroidery over a crisp white inner collar, a white "
                "horsetail whisk resting on the table",
                "cool silver-blue moonlight pouring through the skylight, a small warm lantern lighting his face",
            ),
            "C": Variant(
                "bald head with thick bushy white eyebrows, a round jolly face with deep laugh lines, a short "
                "white beard trimmed close along the jaw, upper lip clean-shaven",
                "plum-colored robe layered over a white inner robe, a brown cloth sash and a round jade pendant",
                "bright soft early-morning light through the skylight, pale dawn sky, airy and fresh atmosphere",
            ),
            "D": Variant(
                "a lean, weathered scholar's face with high cheekbones and wise twinkling eyes, grey-white hair "
                "in a tall topknot under a black gauze cap, clean-shaven except a short white beard on the chin",
                "black robe with a deep purple collar and sash, a gold embroidered Big Dipper motif on the chest",
                "dramatic low-key lighting from a single warm lamp at the side, deep shadows in the room, his eyes "
                "and lips clearly lit",
            ),
        },
    ),
    "bazi": (
        "an elegant, scholarly East Asian woman around 45 years old, a master of Bazi (Four Pillars) destiny "
        "reading, calm intelligent eyes and a gentle composed smile, sitting behind a large "
        "sandalwood writing desk in a traditional study with a calligraphy brush, an inkstone, rice paper and a "
        "cup of tea, shelves of thread-bound ancient Chinese books and a lattice window with bamboo behind her",
        {
            "A": Variant(
                "hair in a neat low bun held by a wooden hairpin, thin round wire-framed glasses",
                "dark green modern qipao with a sheer long outer robe",
                "soft diffused daylight on a rainy day, rain on the bamboo outside",
            ),
            "B": Variant(
                "a short, sleek chin-length bob haircut, no glasses, small pearl earrings, refined and modern",
                "ink-black qipao with jade-green piping and a jade bangle",
                "warm evening lamplight from a green-shaded desk lamp, dark blue dusk outside the window",
            ),
            "C": Variant(
                "long straight hair in a half-up style with a silver hairpin, tortoiseshell glasses, a soft "
                "friendly face",
                "pale celadon-green linen hanfu-style jacket with a white inner collar",
                "bright morning sunlight streaming through the lattice window, airy, clean and fresh",
            ),
            "D": Variant(
                "silver-streaked black hair in an elegant chignon, rectangular gold-rimmed glasses, a dignified "
                "and sharp presence",
                "deep emerald velvet qipao with a dark charcoal shawl",
                "moody chiaroscuro candlelight, deep shadows across the bookshelves, her face clearly lit",
            ),
        },
    ),
    "qimen": (
        "a handsome East Asian man around 32 years old, a brilliant military strategist and master of Qimen "
        "Dunjia, sharp intelligent eyes and a confident slight smile, clean-shaven, sitting "
        "behind a heavy wooden table with a large carved stone board divided into a three-by-three grid, holding "
        "a white feather fan loosely at chest height (not covering his face), old maps and rolled bamboo scrolls "
        "of military texts behind him",
        {
            "A": Variant(
                "long black hair tied up in a topknot",
                "black robe with gold-trimmed collar and sleeves, an antique bronze compass at his belt",
                "flickering warm candlelight and warm shadows in a dim war room",
            ),
            "B": Variant(
                "half-up long black hair with loose strands framing a slightly rugged, tanned face",
                "deep navy layered robe with a dark leather shoulder guard and bracers, a battle-ready strategist",
                "cold blue dusk light from a window on one side and a warm torch on the other side, lighting his "
                "face",
            ),
            "C": Variant(
                "a refined, gentle scholar's face, neat hair under a black scholar's gauze cap",
                "white and pale gold scholar's robe with a light blue sash",
                "bright daylight inside a sunlit military command tent, canvas walls glowing, airy and clear",
            ),
            "D": Variant(
                "sharp angular features with an intense gaze, long black hair held by a silver hair crown",
                "black and deep crimson robe with silver embroidery",
                "dramatic low-key lighting from a single hanging lantern, strong shadows and faint smoke, his face "
                "clearly lit",
            ),
        },
    ),
    "tarot": (
        "a mysterious, gentle young woman around 28 years old with East Asian features, a tarot reader, with a "
        "soft knowing smile, sitting behind a round table in a bohemian fortune-teller's tent, "
        "on the table a glowing crystal ball and a tarot deck face-down, dried flowers and dreamcatchers hanging "
        "around her",
        {
            "A": Variant(
                "long wavy black hair, deep purple eye makeup, star and crescent moon earrings, layered delicate "
                "necklaces, dark red nails",
                "deep blue velvet hooded cloak with the hood down so her face is fully visible, purple velvet "
                "tablecloth",
                "many lit candles, light incense haze, warm and dreamy atmosphere",
            ),
            "B": Variant(
                "a sleek short black bob with straight blunt bangs, subtle smoky eye makeup, silver ear cuffs",
                "black lace dress with silver crescent-moon embroidery, black velvet tablecloth",
                "cool violet-blue moonlight through the tent opening and the crystal ball's glow on her face",
            ),
            "C": Variant(
                "long hair in a loose side braid woven with tiny dried flowers, natural fresh makeup, light "
                "freckles",
                "cream and dusty-lavender bohemian dress with a crocheted shawl, lavender tablecloth",
                "bright soft daylight through the pale canvas tent, airy, dreamy and light",
            ),
            "D": Variant(
                "voluminous curly black hair with a delicate gold head chain, bold winged eyeliner",
                "deep burgundy velvet cloak with gold trim, dark red tablecloth",
                "dramatic low-key lighting from a single candle and the crystal ball's glow, deep shadows around "
                "her, her face clearly lit",
            ),
        },
    ),
    "yinyuan": (
        "a cheerful, warm-hearted East Asian grandmother around 65 years old, a matchmaker who reads love "
        "destinies, with happy eyes and a big warm smile, sitting at a round stone table in a "
        "temple courtyard, a loop of red string wound around her wrist, a small fluffy white rabbit on the table "
        "beside two cups of hot tea, a large old banyan tree hung with countless red threads and small wooden "
        "wish plaques behind her",
        {
            "A": Variant(
                "round smiling face with rosy cheeks and deep laugh lines, gray-black hair in a bun decorated "
                "with a red flower",
                "red traditional Tang-style jacket",
                "night, many glowing red lanterns and soft moonlight",
            ),
            "B": Variant(
                "a slim, elegant grandmother with short curly silver hair and small gold earrings",
                "rose-pink silk jacket embroidered with peonies",
                "golden-hour sunset light, warm orange sky through the banyan leaves",
            ),
            "C": Variant(
                "a plump, jolly grandmother with white hair braided into a crown and tied with a red ribbon",
                "deep crimson cotton padded jacket with white frog buttons",
                "bright soft morning light in the courtyard, unlit red lanterns, fresh and airy",
            ),
            "D": Variant(
                "a dignified grandmother with sleek silver hair in a bun held by a jade hairpin",
                "dark wine-red velvet jacket with gold embroidery",
                "dramatic night scene lit by a single red lantern close to her face, deep shadows, a red glow",
            ),
        },
    ),
}

# ---------------------------------------------------------------- 場景

SCENES: dict[str, tuple[str, tuple[int, int], dict[str, Variant]]] = {
    "entrance": (
        "A mysterious traditional fortune-telling house on a narrow old street in Taiwan, dark wooden doors "
        "left slightly ajar with warm golden light spilling from inside, red paper lanterns by the door, a blank "
        "wooden signboard with no characters, stone steps, inviting yet mysterious, vertical composition",
        PORTRAIT,
        {
            "A": Variant("eye-level view down the narrow street", "light mist on the ground",
                         "night, warm lantern glow"),
            "B": Variant("slightly low angle, wet cobblestones in the foreground",
                         "puddles reflecting the red lanterns and the golden doorway",
                         "rainy night, cool blue tones contrasted with the warm doorway"),
            "C": Variant("old red-brick arcade street with arched walkways and potted plants",
                         "lanterns just lit", "blue hour at dusk, purple and orange sky"),
            "D": Variant("low dramatic angle, ornate carved temple-style doors with brass knockers",
                         "heavy fog rolling over the steps", "moonlit night, deep shadows, strong contrast"),
        },
    ),
    "lobby": (
        "The interior hall of a grand traditional Chinese fortune-telling house. Along the back wall are five "
        "distinct doorways, each glowing from within with its own atmosphere: a deep purple doorway with starry "
        "light (astrology), a dark green doorway with scrolls and books (Bazi), a black-and-gold doorway with a "
        "bronze compass motif (strategy), a deep blue doorway with a crescent moon glow (tarot), and a red "
        "doorway with lanterns and red threads (love). The center of the hall left open, wide horizontal "
        "composition",
        LANDSCAPE,
        {
            "A": Variant("high wooden ceiling, straight back wall", "polished wooden floor, thin incense smoke",
                         "warm lantern light"),
            "B": Variant("circular hall with the five doorways arranged in an arc, a domed ceiling with a "
                         "round skylight", "stone floor with a carved compass pattern",
                         "beams of moonlight from the skylight, cool and mystical"),
            "C": Variant("bright airy hall with tall lattice windows on the sides", "pale polished stone floor, "
                         "potted plants", "daytime, soft sunlight streaming in, clean and inviting"),
            "D": Variant("grand dark hall with tall pillars", "reflective black floor, low mist",
                         "low-key lighting, the glowing doorways are the main light source, dramatic"),
        },
    ),
    # 手機直式版大廳：沿用已選定的 lobby B（圓頂天窗、五扇門排成弧形）
    "lobby_portrait": (
        "The interior of a grand circular hall in a traditional Chinese fortune-telling house, seen from the "
        "entrance in a tall vertical composition. A domed wooden ceiling with a round skylight at the top of the "
        "frame, a beam of moonlight falling to the center of the floor. In the lower half of the frame, five "
        "distinct doorways stand side by side in a gentle arc, all five fully visible and evenly spaced, each "
        "glowing from within with its own atmosphere, from left to right: a deep purple doorway with starry light "
        "(astrology), a dark green doorway with scrolls and books (Bazi), a black-and-gold doorway with a bronze "
        "compass motif (strategy), a deep blue doorway with a crescent moon glow (tarot), and a red doorway with "
        "lanterns and red threads (love). A stone floor with a carved compass pattern in the foreground, the "
        "center of the hall left open, vertical 2:3 composition",
        PORTRAIT,
        {
            "B": Variant("wide-angle view from the entrance, the whole arc of doorways in frame",
                         "thin incense smoke drifting in the moonbeam",
                         "beams of moonlight from the skylight and the colored glow of the five doorways, "
                         "cool and mystical"),
        },
    ),
}


def build_jobs() -> dict[str, dict[str, tuple[str, tuple[int, int], Variant]]]:
    """回傳 {代號: {變體: (提示詞, 尺寸, 變體)}}"""
    jobs: dict[str, dict[str, tuple[str, tuple[int, int], Variant]]] = {}
    for code, (role, variants) in TEACHERS.items():
        jobs[code] = {}
        for v, var in variants.items():
            prompt = (
                f"{FRAMING_PREFIX} The subject is {role}. Appearance: {var.look}. Clothing: {var.outfit}. "
                f"Lighting and mood: {var.light}. {TEACHER_STYLE}, {QUALITY_GUARD}."
            )
            jobs[code][v] = (prompt, PORTRAIT, var)
    for code, (base, size, variants) in SCENES.items():
        jobs[code] = {}
        for v, var in variants.items():
            prompt = f"{base}. {var.look}, {var.outfit}. Lighting and mood: {var.light}. {SCENE_GUARD}."
            jobs[code][v] = (prompt, size, var)
    return jobs


def long_path(p: Path) -> Path:
    """Windows 路徑超過 260 字元時加上 \\\\?\\ 前綴，避免存檔失敗。"""
    s = str(p.resolve())
    if sys.platform == "win32" and len(s) >= 240 and not s.startswith("\\\\?\\"):
        return Path("\\\\?\\" + s)
    return p


# ---------------------------------------------------------------- fal 呼叫

def load_key() -> str:
    key = os.environ.get("FAL_KEY")
    if not key and sys.platform == "win32":
        # 在 Windows「使用者環境變數」設定後，不必重開程式也讀得到
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                key, _ = winreg.QueryValueEx(k, "FAL_KEY")
        except OSError:
            key = None
    if not key:
        sys.exit("找不到 FAL_KEY 環境變數。請先在 fal.ai 建立 API key 並設定成使用者環境變數 FAL_KEY。")
    return key.strip()


def generate_one(key: str, prompt: str, size: tuple[int, int], seed: int) -> tuple[bytes, dict]:
    payload = {
        "prompt": prompt,
        "image_size": {"width": size[0], "height": size[1]},
        "seed": seed,
        "output_format": "png",
    }
    headers = {"Authorization": f"Key {key}", "Content-Type": "application/json"}
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            r = requests.post(RUN_URL, json=payload, headers=headers, timeout=300)
            if r.status_code >= 400:
                # 不印 headers，避免金鑰外洩
                raise RuntimeError(f"HTTP {r.status_code}: {r.text[:500]}")
            data = r.json()
            img_url = data["images"][0]["url"]
            img = requests.get(img_url, timeout=120)
            img.raise_for_status()
            info = {
                "returned_seed": data.get("seed"),
                "width": data["images"][0].get("width"),
                "height": data["images"][0].get("height"),
            }
            return img.content, info
        except Exception as e:  # noqa: BLE001
            last_err = e
            msg = str(e)
            if "HTTP 401" in msg or "HTTP 403" in msg:
                break  # 金鑰或額度問題，重試沒用
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"生成失敗：{last_err}")


# ---------------------------------------------------------------- 總表

def load_manifest() -> dict:
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {"model": ENDPOINT, "images": {}}


def save_manifest(m: dict) -> None:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


def _font(size: int) -> ImageFont.ImageFont:
    for name in ("arialbd.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def make_contact_sheet(codes: list[str]) -> Path | None:
    cell_w, cell_h = 320, 480       # 縮圖區（直式 2:3）
    label_h, row_label_w, pad = 34, 150, 14
    rows = []
    for code in codes:
        pat = re.compile(rf"^{re.escape(code)}_([A-Z])_seed(\d+)$")
        found = [((m.group(1), int(m.group(2))), p) for p in long_path(CANDIDATES_DIR / code).glob("*.png")
                 if (m := pat.match(p.stem))]
        files = [(k[0], p) for k, p in sorted(found)]
        if files:
            rows.append((code, files))
    if not rows:
        return None
    max_cols = max(len(f) for _, f in rows)
    W = row_label_w + max_cols * (cell_w + pad) + pad
    H = pad + len(rows) * (cell_h + label_h + pad)
    sheet = Image.new("RGB", (W, H), (24, 22, 28))
    d = ImageDraw.Draw(sheet)
    f_row, f_lbl = _font(28), _font(18)
    y = pad
    for code, files in rows:
        d.text((pad, y + cell_h // 2 - 14), code, fill=(240, 210, 140), font=f_row)
        x = row_label_w
        for letter, fp in files:
            im = Image.open(long_path(fp)).convert("RGB")
            im.thumbnail((cell_w, cell_h))
            ox = x + (cell_w - im.width) // 2
            oy = y + (cell_h - im.height) // 2
            d.rectangle([x, y, x + cell_w - 1, y + cell_h - 1], fill=(36, 34, 40))
            sheet.paste(im, (ox, oy))
            d.rectangle([x + 8, y + 8, x + 44, y + 44], fill=(240, 210, 140))
            d.text((x + 16, y + 11), letter, fill=(24, 22, 28), font=f_row)
            d.text((x + 4, y + cell_h + 6), fp.name, fill=(230, 230, 230), font=f_lbl)
            x += cell_w + pad
        y += cell_h + label_h + pad
    sheet.save(CONTACT_SHEET)
    return CONTACT_SHEET


# ---------------------------------------------------------------- 主程式

def main() -> None:
    jobs = build_jobs()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="+", choices=list(jobs), help="只跑這些代號")
    ap.add_argument("--variants", nargs="+", choices=list(VARIANT_LETTERS), help="只跑這些變體")
    ap.add_argument("--seeds", nargs="+", type=int, default=DEFAULT_SEEDS)
    ap.add_argument("--force", action="store_true", help="檔案已存在也重畫")
    ap.add_argument("--dry-run", action="store_true", help="只列出請求，不呼叫 API")
    ap.add_argument("--sheet-only", action="store_true", help="只重做 contact_sheet.png")
    args = ap.parse_args()

    codes = args.only or list(jobs)
    letters = args.variants or list(VARIANT_LETTERS)

    if not args.sheet_only:
        todo = []
        for code in codes:
            for v in letters:
                if v not in jobs[code]:
                    continue
                for seed in args.seeds:
                    out = CANDIDATES_DIR / code / f"{code}_{v}_seed{seed}.png"
                    if long_path(out).exists() and not args.force:
                        print(f"略過（已存在）：{out.relative_to(ART_DIR)}")
                        continue
                    todo.append((code, v, seed, out))

        print(f"模型 {ENDPOINT}，待生成 {len(todo)} 張，預估約 US${0.045 * len(todo):.2f}")

        if args.dry_run:
            for code, v, seed, out in todo:
                prompt, size, _ = jobs[code][v]
                print(f"\n[{code} {v} seed={seed} {size[0]}x{size[1]}] → {out.relative_to(ART_DIR)}\n{prompt}")
            return

        key = load_key() if todo else ""
        manifest = load_manifest()
        failures = []
        for i, (code, v, seed, out) in enumerate(todo, 1):
            prompt, size, var = jobs[code][v]
            print(f"[{i}/{len(todo)}] {code} {v} seed={seed} ...", end=" ", flush=True)
            t0 = time.time()
            try:
                content, info = generate_one(key, prompt, size, seed)
            except Exception as e:  # noqa: BLE001
                print(f"失敗：{e}")
                failures.append((code, v, seed, str(e)))
                if "HTTP 401" in str(e) or "HTTP 403" in str(e):
                    print("金鑰無效或沒有權限／額度，停止。")
                    break
                continue
            long_path(out.parent).mkdir(parents=True, exist_ok=True)
            long_path(out).write_bytes(content)
            manifest["images"][out.name] = {
                "code": code,
                "variant": v,
                "variant_detail": {"look": var.look, "outfit": var.outfit, "light": var.light},
                "seed": seed,
                "file": str(out.relative_to(ART_DIR)).replace("\\", "/"),
                "size": list(size),
                "prompt": prompt,
                "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                **info,
            }
            save_manifest(manifest)
            print(f"OK（{time.time() - t0:.0f}s）")

        if failures:
            print(f"\n{len(failures)} 張失敗：")
            for code, v, seed, err in failures:
                print(f"  {code} {v} seed={seed}: {err[:200]}")

    sheet = make_contact_sheet(list(jobs))
    if sheet:
        print(f"\n預覽總表：{sheet.relative_to(ART_DIR.parent)}")


if __name__ == "__main__":
    main()
