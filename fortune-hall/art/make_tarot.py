"""塔羅 78 張牌面＋牌背（fal-ai/flux-2-pro）。原創插畫，統一畫風；牌名與金框由網頁另外畫上，所以圖上不要有字。

用法：
    python fortune-hall/art/make_tarot.py --list
    python fortune-hall/art/make_tarot.py --all            # 全部（已存在會跳過），約 US$0.03 × 79
    python fortune-hall/art/make_tarot.py major_00 back    # 只做指定的
    python fortune-hall/art/make_tarot.py major_00 --force # 重做（換新的 seed）

輸出：art/tarot/raw/<代號>.jpg（原圖，不進 git）→ content/tarot/<代號>.jpg（網頁用，600×1000）
代號：major_00–21、wands_01–14、cups_01–14、swords_01–14、pentacles_01–14、back
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate import load_key, long_path  # noqa: E402

ART = Path(__file__).resolve().parent
RAW = ART / "tarot" / "raw"
OUT = ART.parent / "content" / "tarot"
MODEL = "fal-ai/flux-2-pro"
SIZE = (720, 1200)   # 3:5，與網頁牌面比例一致

# v1 試做：模型會自己畫金框，還在上方寫錯的羅馬數字 → 改成「金框＋上下兩個完全空白的名牌框」，牌名由網頁寫上
STYLE = ("An original tarot card illustration in a luxurious mystical art nouveau style: an ornate gold filigree frame "
         "around the whole card, with one small EMPTY plain cartouche at the top center and one EMPTY plain banner at "
         "the bottom center, both completely blank and smooth with nothing written in them. Deep midnight blue, violet "
         "and warm gold palette, glowing gold leaf accents, soft painterly candle-like lighting, rich textures, elegant "
         "and symbolic, highly detailed. No text, no letters, no roman numerals, no numbers, no words anywhere.")

# 大阿爾克那（與排盤腳本的牌名順序相同）
MAJORS = [
    ("愚者", "a carefree young traveler in a flowing cloak stepping toward the edge of a cliff at sunrise, a white rose in hand, a small white dog leaping beside, vast sky"),
    ("魔術師", "a confident magician at a stone altar raising a glowing wand to the sky, a cup, a sword and a golden coin on the altar, an infinity symbol of light above his head, roses and lilies around"),
    ("女祭司", "a serene high priestess seated between a dark pillar and a light pillar, a crescent moon at her feet, a veil of pomegranates behind her, holding a scroll, moonlit"),
    ("女皇", "a gracious empress resting on cushions in a golden wheat field, crown of twelve stars, a flowing river and lush forest, abundance and fertility"),
    ("皇帝", "a stern emperor on a carved stone throne decorated with ram heads, holding an orb and a scepter, red mountains behind, armor under his robe"),
    ("教皇", "a wise hierophant on a throne between two pillars raising a hand in blessing, triple crown, two kneeling acolytes, crossed golden keys at his feet"),
    ("戀人", "two lovers standing beneath a radiant winged angel in the sky, a fruit tree and a flaming tree behind them, a distant mountain, golden sunlight"),
    ("戰車", "a determined warrior in a starry canopied chariot pulled by a black sphinx and a white sphinx, a walled city behind, holding a glowing wand"),
    ("力量", "a gentle woman calmly closing the jaws of a golden lion with her bare hands, a garland of flowers, an infinity symbol of light above her head"),
    ("隱士", "an old hermit in a grey hooded cloak standing on a snowy mountain peak at night, holding a lantern with a glowing six-pointed star, leaning on a staff"),
    ("命運之輪", "a great glowing wheel of fortune turning in the clouds, a sphinx on top, a serpent and a jackal figure around it, four winged creatures reading books in the corners"),
    ("正義", "a just figure seated between two pillars holding a raised double-edged sword and golden balanced scales, crimson robe, calm gaze"),
    ("倒吊人", "a serene man hanging upside down by one foot from a living wooden cross, hands behind his back, a golden halo glowing around his head, calm face"),
    ("死神", "a skeletal knight in black armor riding a white horse carrying a black banner with a white rose, a sun rising between two towers, people bowing, symbolic of transformation"),
    ("節制", "a winged angel with one foot on land and one in a pool, pouring water between two golden cups, a path leading to a glowing crown on distant mountains, irises"),
    # 原本的描述被 fal 內容審查擋下 → 改成象徵性的畫面
    ("惡魔", "a mythical horned satyr king seated on a dark stone pedestal under a night sky, two small figures below tied with loose golden ribbons they could easily slip off, a smoky torch, symbolic of temptation and attachment"),
    ("高塔", "a tall stone tower struck by lightning on a rocky peak at night, its crown blown off, flames from the windows, two figures falling, golden sparks"),
    ("星星", "a kneeling woman pouring water from two jugs into a pool and onto the land under a night sky with one large radiant star and seven small stars, an ibis in a tree"),
    ("月亮", "a full moon with a calm face between two towers, a winding path, a dog and a wolf howling, a crayfish emerging from a pool, dew drops falling"),
    ("太陽", "a joyful child riding a white horse under a huge radiant smiling sun, a red banner, tall sunflowers over a garden wall"),
    ("審判", "a great angel blowing a golden trumpet with a banner from the clouds, people rising from stone coffins with arms open, snowy mountains"),
    ("世界", "a dancing figure wrapped in a violet sash inside a large laurel wreath, holding two wands, four creatures in the corners: an angel, an eagle, a lion and a bull"),
]

RANKS = ["Ace", "二", "三", "四", "五", "六", "七", "八", "九", "十", "侍從", "騎士", "皇后", "國王"]
SUITS = {
    "權杖": ("wands", "wooden staffs sprouting fresh green leaves", "fire, passion and action, warm desert and sunset tones within the palette", [
        "a single hand emerging from a glowing cloud holding one budding wooden staff, a castle on a hill",
        "a nobleman on a castle rampart holding a small globe, looking over the sea, two staffs",
        "a figure on a cliff watching ships sail toward the horizon, three staffs planted beside him",
        "a joyful celebration under a garland canopy held up by four staffs, a castle behind, people dancing",
        "five young men sparring playfully with five staffs, chaotic but not violent",
        "a victorious rider on a white horse wearing a laurel wreath, a crowd carrying six staffs",
        "a man on a hilltop defending himself with one staff against six staffs rising from below",
        "eight staffs flying swiftly through a clear sky over a green valley and river",
        "a wounded but alert guard leaning on a staff before a row of eight staffs, bandaged head",
        "a man carrying a heavy bundle of ten staffs toward a distant town, bent under the weight",
        "a young page in a desert holding a tall budding staff and gazing at it with curiosity, salamander motifs",
        "a knight on a rearing horse charging forward with a staff, salamander patterns on his tunic, pyramids",
        "a confident queen on a lion throne holding a staff and a sunflower, a black cat at her feet",
        "a visionary king on a throne carved with lions and salamanders holding a blossoming staff",
    ]),
    "聖杯": ("cups", "ornate golden chalices", "water, emotion and love, sea blue and pearl tones within the palette", [
        "a single hand from a cloud holding an overflowing golden chalice, a dove above, five streams of water falling into a lotus pond",
        "two young lovers exchanging golden cups, a caduceus with a winged lion head above them",
        "three women dancing in a circle raising golden cups in celebration, fruits and flowers",
        "a young man sitting under a tree with crossed arms, three cups before him and a hand from a cloud offering a fourth",
        "a cloaked figure mourning three spilled cups, two cups still standing behind him, a bridge to a castle",
        "two children in a garden, one giving the other a cup filled with white flowers, six cups",
        "a figure gazing at seven cups floating in clouds, each filled with a different dream: jewels, a castle, a wreath, a dragon, a veiled glowing figure",
        "a cloaked traveler walking away at night toward mountains, leaving eight stacked cups behind under an eclipsed moon",
        "a contented man seated with folded arms before a curved shelf of nine golden cups",
        "a happy family under a rainbow of ten cups, two children dancing, a cottage by a river",
        "a young page by the sea holding a cup from which a small fish peeks out",
        "a graceful knight on a calm white horse holding out a golden cup, a gentle river",
        "a gentle queen on a throne at the water's edge contemplating an ornate covered chalice",
        "a calm king on a throne floating on a rough sea holding a cup and a scepter, a ship and a leaping fish",
    ]),
    "寶劍": ("swords", "silver swords with gold hilts", "air, intellect and conflict, cool silver and storm grey tones within the palette", [
        "a single hand from a cloud gripping an upright silver sword crowned with a golden crown and olive branches, mountains",
        "a blindfolded woman sitting by the sea at night holding two crossed swords over her chest, crescent moon",
        "a red heart pierced by three swords under storm clouds and rain",
        "a knight effigy lying in prayer on a tomb in a quiet chapel, three swords on the wall and one beneath, stained glass",
        "a smug man collecting swords on a windy shore while two defeated figures walk away, five swords",
        "a boatman ferrying a woman and child across calm water toward a far shore, six swords standing in the boat",
        "a man sneaking away from a camp carrying five swords, two swords left planted in the ground",
        "a blindfolded woman loosely bound standing among eight swords stuck in the ground, a castle on a cliff",
        "a person sitting up in bed at night with face in hands, nine swords lined on the dark wall",
        "ten silver swords standing planted in the sand of a calm shore at dawn beside an empty fallen cloak, no people, a calm golden sunrise breaking on the horizon, symbolic of an ending and a new day",
        "a vigilant young page on a windy hill holding a sword upright, birds and clouds",
        "a knight charging at full speed into the wind on a white horse with sword raised, storm clouds",
        "a stern queen on a throne in the clouds holding an upright sword, one hand extended, butterflies",
        "a just king seated in the clouds holding an upright sword, butterflies and crescent moons on his throne",
    ]),
    "星幣": ("pentacles", "golden coins engraved with a five-pointed star", "earth, wealth and work, warm green and ochre tones within the palette", [
        "a single hand from a cloud holding a large golden star coin over a blooming garden with an archway",
        "a young juggler dancing while balancing two golden coins within an infinity ribbon, ships on rolling waves",
        "a stonemason working in a cathedral discussing plans with a monk and a noble, three coins carved into the arch",
        "a man seated on a stool clutching one coin, one on his head and two under his feet, a city behind",
        "two poor travelers in the snow passing a lit stained glass window showing five coins",
        "a merchant weighing coins on golden scales and giving alms to two kneeling people, six coins",
        "a farmer leaning on his hoe looking at seven golden coins growing on a lush green bush",
        "a craftsman at a workbench carefully engraving coins, eight finished coins displayed",
        "an elegant woman in a lush vineyard with a falcon on her gloved hand, nine golden coins among the vines",
        "an old patriarch with his family and dogs under a grand archway, ten coins arranged in a pattern",
        "a studious young page in a green field holding up a single golden coin and studying it",
        "a steady knight on a still black horse holding a golden coin, a plowed field",
        "a nurturing queen on a throne in a flowering garden cradling a golden coin, a rabbit nearby",
        "a prosperous king on a throne decorated with bulls and grapevines holding a golden coin, a castle",
    ]),
}

CARDS: list[tuple[str, str, str]] = []   # (代號, 牌名, 畫面)
for i, (name, scene) in enumerate(MAJORS):
    CARDS.append((f"major_{i:02d}", name, scene + ", a major arcana card with a sense of grandeur and destiny"))
for suit, (key, emblem, mood, scenes) in SUITS.items():
    for r, (rank, scene) in enumerate(zip(RANKS, scenes), 1):
        CARDS.append((f"{key}_{r:02d}", f"{suit}{rank}", f"{scene}. The suit emblem is {emblem}; mood of {mood}"))
CARDS.append(("back", "牌背", "the back design of a tarot card: a symmetrical mandala of a crescent moon and sun with "
              "stars, intricate gold filigree on deep midnight blue, perfectly symmetrical, decorative pattern only"))
assert len(CARDS) == 79


def make(fal, key: str, scene: str, seed: int) -> None:
    r = fal.subscribe(MODEL, arguments={"prompt": f"{STYLE} Scene: {scene}.", "seed": seed, "output_format": "jpeg",
                                        "image_size": {"width": SIZE[0], "height": SIZE[1]}, "safety_tolerance": "2"})
    raw = long_path(RAW / f"{key}.jpg")
    raw.write_bytes(requests.get(r["images"][0]["url"], timeout=120).content)
    im = Image.open(raw).convert("RGB").resize((600, 1000), Image.LANCZOS)
    im.save(long_path(OUT / f"{key}.jpg"), quality=82, optimize=True, progressive=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("keys", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        for k, name, _ in CARDS:
            print(k, name, "有" if (OUT / f"{k}.jpg").exists() else "－")
        return
    want = [c for c in CARDS if a.all or c[0] in a.keys]
    long_path(RAW).mkdir(parents=True, exist_ok=True)
    long_path(OUT).mkdir(parents=True, exist_ok=True)
    log = ART / "tarot" / "manifest.json"
    m = json.loads(log.read_text(encoding="utf-8")) if log.exists() else {}
    todo = [c for c in want if a.force or not (OUT / f"{c[0]}.jpg").exists()]
    os.environ["FAL_KEY"] = load_key()
    import fal_client

    def job(c):
        k, name, scene = c
        seed = random.randint(1, 2**31 - 1)
        try:
            make(fal_client, k, scene, seed)
            m[k] = {"name": name, "seed": seed, "scene": scene}
            print("OK", k, name, flush=True)
        except Exception as e:  # noqa: BLE001
            print("失敗", k, str(e)[:200], flush=True)

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(job, todo))
    m["_style"] = STYLE
    log.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    # 網頁用的對照表：牌名 → 圖檔
    (OUT / "index.json").write_text(json.dumps({name: f"{k}.jpg" for k, name, _ in CARDS}, ensure_ascii=False, indent=1),
                                    encoding="utf-8")


if __name__ == "__main__":
    main()
