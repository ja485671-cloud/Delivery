"""用 fal FLUX.2 [pro] edit 修改既有圖片（只改提示詞描述的地方）。

用法：
    python fortune-hall/art/edit_image.py <來源圖> <輸出前綴> "<修改說明>" --seeds 1 2

輸出：<輸出前綴>_seed<數字>.png，參數記在同資料夾的 edits.json。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate import load_key, long_path  # noqa: E402

EDIT = "fal-ai/flux-2-pro/edit"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out_prefix")
    ap.add_argument("prompt")
    ap.add_argument("--seeds", nargs="+", type=int, default=[1])
    args = ap.parse_args()

    os.environ["FAL_KEY"] = load_key()
    import fal_client

    src = Path(args.src).resolve()
    url = fal_client.upload_file(str(long_path(src)))
    out_prefix = Path(args.out_prefix).resolve()
    long_path(out_prefix.parent).mkdir(parents=True, exist_ok=True)
    log = out_prefix.parent / "edits.json"
    records = json.loads(long_path(log).read_text(encoding="utf-8")) if long_path(log).exists() else []

    for seed in args.seeds:
        r = fal_client.subscribe(EDIT, arguments={
            "image_urls": [url], "prompt": args.prompt, "seed": seed,
            "image_size": "auto", "output_format": "png",
        })
        out = Path(f"{out_prefix}_seed{seed}.png")
        long_path(out).write_bytes(requests.get(r["images"][0]["url"], timeout=120).content)
        records.append({"model": EDIT, "src": src.name, "out": out.name, "seed": seed, "prompt": args.prompt,
                        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        print("OK", out.name)
    long_path(log).write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
