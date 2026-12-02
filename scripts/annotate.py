#!/usr/bin/env python3
"""
在干净原始系统截图上按需动态绘制红框定位（不修改原始底图）。

用法示例：
  python3 scripts/annotate.py \
    --input references/系统截图/境内差旅报销_费用分摊模块.png \
    --output /tmp/annotated_split.png \
    --box 0.72,0.18,0.85,0.26 \
    --box 0.15,0.32,0.45,0.42

坐标说明：
  --box 支持 4 个逗号分隔数值 x1,y1,x2,y2：
    - 全部在 [0, 1] 之间时按图片宽高比例计算（推荐，适配任意分辨率）；
    - 大于 1 时按像素坐标计算。
  可重复传入多个 --box，默认按顺序在框左上角绘制红底白字步骤序号（1, 2, ...）；
  加 --no-index 可关闭序号。

依赖：Pillow (pip install pillow)
"""

import argparse
import os
import sys
from PIL import Image, ImageDraw, ImageFont


def parse_box(raw: str, w: int, h: int):
    parts = [p.strip() for p in raw.split(",")]
    if len(parts) != 4:
        raise ValueError(f"Invalid box '{raw}': expected x1,y1,x2,y2")
    vals = [float(p) for p in parts]
    if all(0.0 <= v <= 1.0 for v in vals):
        x1, y1, x2, y2 = int(vals[0] * w), int(vals[1] * h), int(vals[2] * w), int(vals[3] * h)
    else:
        x1, y1, x2, y2 = [int(round(v)) for v in vals]
    x1, x2 = max(0, min(x1, x2)), min(w - 1, max(x1, x2))
    y1, y2 = max(0, min(y1, y2)), min(h - 1, max(y1, y2))
    return (x1, y1, x2, y2)


def main():
    parser = argparse.ArgumentParser(description="Draw red highlight boxes on a clean screenshot without modifying the original.")
    parser.add_argument("--input", "-i", required=True, help="Path to original screenshot")
    parser.add_argument("--output", "-o", required=True, help="Output path for annotated image (must differ from input)")
    parser.add_argument("--box", "-b", action="append", required=True, help="Bounding box x1,y1,x2,y2 (0..1 ratio or pixels)")
    parser.add_argument("--width", type=int, default=4, help="Red border width in pixels (default: 4)")
    parser.add_argument("--no-index", action="store_true", help="Do not draw step numbers on boxes")
    args = parser.parse_args()

    in_abs = os.path.abspath(args.input)
    out_abs = os.path.abspath(args.output)
    if in_abs == out_abs:
        print("Error: --output must not overwrite --input (keep original screenshots clean).", file=sys.stderr)
        sys.exit(2)
    if not os.path.exists(in_abs):
        print(f"Error: input image not found: {in_abs}", file=sys.stderr)
        sys.exit(1)

    im = Image.open(in_abs).convert("RGB")
    w, h = im.size
    draw = ImageDraw.Draw(im)
    red = (230, 0, 0)

    for idx, raw_box in enumerate(args.box, start=1):
        x1, y1, x2, y2 = parse_box(raw_box, w, h)
        draw.rectangle([x1, y1, x2, y2], outline=red, width=args.width)
        if not args.no_index:
            r = 13
            cx = max(r, x1)
            cy = max(r, y1)
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=red)
            label = str(idx)
            try:
                font = ImageFont.load_default()
            except Exception:
                font = None
            draw.text((cx - 4, cy - 6), label, fill=(255, 255, 255), font=font)

    os.makedirs(os.path.dirname(out_abs) or ".", exist_ok=True)
    im.save(out_abs)
    print(f"Annotated image saved to: {out_abs} (size={w}x{h}, boxes={len(args.box)})")


if __name__ == "__main__":
    main()
