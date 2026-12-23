#!/usr/bin/env python3
"""画师循环工具 3/3：把本轮对比图存到 docs/assets/paint-loop-rN-*.jpg。

用法： python3 tools/scene/paintloop/deliver.py <round> [got_full.png]
产出：
  paint-loop-rN-full.jpg      上=原图 下=代码（1600 宽）
  paint-loop-rN-portrait.jpg  左=原图 右=代码（4096 图中央 676px 竖屏机位，1:1）
  paint-loop-rN-phone.jpg     上=原图 下=代码（手机视口里的一块 676×400 局部，1:1）
"""
import pathlib, sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = pathlib.Path("/tmp/paintloop")
R = sys.argv[1] if len(sys.argv) > 1 else "x"
GOT = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else OUT / "got_full.png"

orig = Image.open(ROOT / "site/bg.webp").convert("RGB")
got = Image.open(GOT).convert("RGB")
if got.size != orig.size:
    got = got.resize(orig.size, Image.LANCZOS)
W, H = orig.size
A = ROOT / "docs/assets"
A.mkdir(parents=True, exist_ok=True)


def stack(a, b, w, gap=10):
    ah = round(a.height * w / a.width)
    bh = round(b.height * w / b.width)
    o = Image.new("RGB", (w, ah + bh + gap), (20, 20, 20))
    o.paste(a.resize((w, ah), Image.LANCZOS), (0, 0))
    o.paste(b.resize((w, bh), Image.LANCZOS), (0, ah + gap))
    return o


def side(a, b, gap=8):
    o = Image.new("RGB", (a.width * 2 + gap, a.height), (20, 20, 20))
    o.paste(a, (0, 0)); o.paste(b, (a.width + gap, 0))
    return o


stack(orig, got, 1600).save(A / f"paint-loop-r{R}-full.jpg", quality=88)
box = (W // 2 - 338, 0, W // 2 + 338, H)          # 中央 676 px 竖屏机位
side(orig.crop(box), got.crop(box)).save(A / f"paint-loop-r{R}-portrait.jpg", quality=90)
pbox = (1300, 180, 1300 + 676, 180 + 400)          # 手机里能看到的一块（仙鹤/雾/主山）
stack(orig.crop(pbox), got.crop(pbox), 676).save(A / f"paint-loop-r{R}-phone.jpg", quality=90)
print("wrote", A / f"paint-loop-r{R}-full.jpg")
