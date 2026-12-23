#!/usr/bin/env python3
"""画师循环工具 2/3：对比图（原图 site/bg.webp vs 代码渲染）。

用法： python3 tools/scene/paintloop/cmp.py [got_full.png]
产出（默认 /tmp/paintloop/）：
  cmp_full.png      上=原图 下=代码（1600 宽）
  cmp_portrait.png  左=原图 右=代码，取 4096 图中央 676px 竖屏机位
  cmp_q1.png        1:1 局部（左上 900x560）左原右码
  cmp_q2.png        1:1 局部（右下 900x560）左原右码
"""
import pathlib, sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = pathlib.Path("/tmp/paintloop")
GOT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else OUT / "got_full.png"

orig = Image.open(ROOT / "site/bg.webp").convert("RGB")
got = Image.open(GOT).convert("RGB")
if got.size != orig.size:
    got = got.resize(orig.size, Image.LANCZOS)
W, H = orig.size

def stack(a, b, w, gap=10):
    ah = round(a.height * w / a.width)
    bh = round(b.height * w / b.width)
    out = Image.new("RGB", (w, ah + bh + gap), (20, 20, 20))
    out.paste(a.resize((w, ah), Image.LANCZOS), (0, 0))
    out.paste(b.resize((w, bh), Image.LANCZOS), (0, ah + gap))
    return out

def side(a, b, gap=8):
    out = Image.new("RGB", (a.width * 2 + gap, max(a.height, b.height)), (20, 20, 20))
    out.paste(a, (0, 0))
    out.paste(b, (a.width + gap, 0))
    return out

stack(orig, got, 1600).save(OUT / "cmp_full.png")

# 竖屏机位：中央 676px 宽（=4096 图中央约 1/6）
x0 = (W - 676) // 2
po = orig.crop((x0, 0, x0 + 676, H))
pg = got.crop((x0, 0, x0 + 676, H))
side(po, pg).save(OUT / "cmp_portrait.png")

for name, box in (("cmp_q1.png", (0, 0, 900, 560)), ("cmp_q2.png", (W - 900, H - 560, W, H))):
    side(orig.crop(box), got.crop(box)).save(OUT / name)

print("wrote", *(str(OUT / n) for n in ("cmp_full.png", "cmp_portrait.png", "cmp_q1.png", "cmp_q2.png")))
