#!/usr/bin/env python3
"""从 site/bg.webp 生成「色场底染」数据 → 写入 tools/scene/scene.src.js 的 SC_FIELD_* 常量。

R9 版流程：
  1. 全分辨率 4096×1462 RGB → 轻高斯预模糊（压掉 256 色量化在 1:1 下的台阶噪声，把高频比拉回 1.0 附近）
  2. median-cut 初值（中段 y .25–.75 加权，最弱带多分色）→ k-means 细化调色板
  3. 逐像素最近色 → 1 字节索引平面
  4. 压缩：BWT → MTF → raw deflate(Huffman-only)；浏览器里用 scInflate + 逆 MTF + 逆 BWT 还原

用法：python3 tools/scene/paintloop/gen_colorfield.py [--colors 256] [--preblur .7] [--mw 3] [--sat 1.0]
"""
import argparse, base64, pathlib, re, sys, time, zlib

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
from scipy.spatial import cKDTree

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fieldcodec as fc

ROOT = pathlib.Path(__file__).resolve().parents[3]
SRC = ROOT / "tools/scene/scene.src.js"

ap = argparse.ArgumentParser()
ap.add_argument("--colors", type=int, default=256)
ap.add_argument("--preblur", type=float, default=0.7)
ap.add_argument("--mw", type=int, default=3, help="中段加权遍数")
ap.add_argument("--sat", type=float, default=1.0)
ap.add_argument("--iters", type=int, default=12)
ap.add_argument("--sample", type=int, default=600000)
ap.add_argument("--no-kmeans", action="store_true")
ap.add_argument("--blocks", type=int, default=4, help="分块 BWT 的块数（解码缓存友好）")
a = ap.parse_args()
NC, PB, MW, SAT, NB = a.colors, a.preblur, a.mw, a.sat, a.blocks

o = Image.open(ROOT / "site/bg.webp").convert("RGB")
im = o.filter(ImageFilter.GaussianBlur(PB)) if PB > 0 else o
if SAT != 1.0:
    A = np.asarray(im, dtype=np.float32)
    E = np.asarray(ImageEnhance.Color(im).enhance(SAT), dtype=np.float32)
    mx, mn = A.max(2), A.min(2)
    w = np.clip(((mx - mn) / np.maximum(mx, 1) - 0.18) / 0.18, 0, 1)[:, :, None]
    im = Image.fromarray(np.clip(A * (1 - w) + E * w, 0, 255).astype(np.uint8))

A8 = np.asarray(im)
H, W, _ = A8.shape
t0 = time.time()
qsrc = Image.fromarray(np.concatenate([A8] + [A8[int(H * .25):int(H * .75)]] * MW, 0)) if MW else im
q = qsrc.quantize(colors=NC, method=Image.MEDIANCUT)
pal = np.array(q.getpalette()[: NC * 3], dtype=np.float32).reshape(-1, 3)

X = A8.reshape(-1, 3).astype(np.float32)
if not a.no_kmeans:
    rng = np.random.default_rng(0)
    S = X[rng.choice(len(X), min(a.sample, len(X)), replace=False)]
    for _ in range(a.iters):
        _, asg = cKDTree(pal).query(S, workers=-1)
        for k in range(NC):
            m = asg == k
            if m.any():
                pal[k] = S[m].mean(0)
_, ix = cKDTree(pal).query(X, workers=-1)
idx = ix.astype(np.uint8).reshape(H, W)
pal_u8 = np.clip(np.round(pal), 0, 255).astype(np.uint8)
print("quantize %.0fs  colors=%d preblur=%.2f" % (time.time() - t0, NC, PB), flush=True)

t0 = time.time()
z = fc.encode_blocks(idx, NB)
b64 = base64.b64encode(z).decode()
print("bwt+mtf+deflate %.0fs  payload=%d  base64=%d  blocks=%d" % (time.time() - t0, len(z), len(b64), NB), flush=True)

palhex = "".join("%02x%02x%02x" % tuple(pal_u8[i]) for i in range(NC))
line = ('var SC_FIELD_W=%d, SC_FIELD_H=%d, SC_FIELD_Z=1, SC_FIELD_NB=%d, SC_FIELD_PAL="%s", SC_FIELD_B64="%s";'
        % (W, H, NB, palhex, b64))
s = SRC.read_text()
pat = r'var SC_FIELD_W=\d+, SC_FIELD_H=\d+, SC_FIELD_Z=\d+, (SC_FIELD_NB=\d+, )?(SC_FIELD_P=\d+, )?SC_FIELD_PAL="[^"]*", SC_FIELD_B64="[^"]*";'
assert re.search(pat, s), "SC_FIELD_* 常量行没找到"
s = re.sub(pat, lambda _m: line, s, count=1)
SRC.write_text(s)
print("wrote %s  (%.2f MB source)" % (SRC.name, len(s) / 1e6))
