#!/usr/bin/env python3
"""画师循环工具 3/3：指标（原图 vs 代码渲染）。

用法： python3 tools/scene/paintloop/metrics.py [got_full.png]
输出：SSIM（1024 宽 RGB）、平均绝对色差、均值/std、高频能量（Laplacian std）、4×4 网格，
      并把差值图写到 /tmp/paintloop/diff_full.png。
"""
import pathlib, sys

import numpy as np
from PIL import Image
from skimage.metrics import structural_similarity as ssim

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = pathlib.Path("/tmp/paintloop")
GOT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else OUT / "got_full.png"

orig = np.asarray(Image.open(ROOT / "site/bg.webp").convert("RGB"), dtype=np.float32)
got = np.asarray(Image.open(GOT).convert("RGB"), dtype=np.float32)
if got.shape != orig.shape:
    got = np.asarray(
        Image.fromarray(got.astype(np.uint8)).resize((orig.shape[1], orig.shape[0]), Image.LANCZOS),
        dtype=np.float32,
    )
H, W, _ = orig.shape

def small(a, w=1024):
    return np.asarray(Image.fromarray(a.astype(np.uint8)).resize((w, round(H * w / W)), Image.LANCZOS))

os_, gs_ = small(orig), small(got)
s_rgb = ssim(os_.astype(np.uint8), gs_.astype(np.uint8), channel_axis=2, data_range=255)
s_gray = ssim(os_.mean(2), gs_.mean(2), data_range=255)
diff = np.abs(orig - got)
print(f"SSIM(1024,RGB) = {s_rgb:.4f}    SSIM(1024,gray) = {s_gray:.4f}")
print(f"平均绝对色差   = {diff.mean():.1f}")
print(f"均值 A={orig.mean((0,1)).round(1)}  B={got.mean((0,1)).round(1)}")
print(f"std  A={orig.std():.1f}  B={got.std():.1f}")

from scipy.ndimage import laplace  # noqa: E402  (scipy 随 skimage 安装)

def hf(a):
    return laplace(a.mean(2)).std()

print(f"高频 A={hf(orig):.1f}  B={hf(got):.1f}  比={hf(got)/hf(orig):.2f}")

print("4x4 网格（SSIM / 色差）：")
for gy in range(4):
    row = []
    for gx in range(4):
        ys = slice(gy * H // 4, (gy + 1) * H // 4)
        xs = slice(gx * W // 4, (gx + 1) * W // 4)
        a, b = orig[ys, xs], got[ys, xs]
        v = ssim(a.mean(2), b.mean(2), data_range=255)
        row.append(f"{v:.3f}/{np.abs(a - b).mean():.0f}")
    print("  " + " · ".join(row))

d = (255 - np.clip(diff.mean(2) * 2.5, 0, 255)).astype(np.uint8)
Image.fromarray(d).resize((1200, round(H * 1200 / W))).save(OUT / "diff_full.png")
print("wrote", OUT / "diff_full.png")
